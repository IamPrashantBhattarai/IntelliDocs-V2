"""Does training Tesseract on real printed words (Mozhi Hindi + Marathi) help?

Data: https://ilocr.iiit.ac.in/dataset/7/ and /10/ (CC BY 4.0), unpacked in data/mozhi/<language>/<part>/<part>/.
The training tools are not part of the normal Tesseract install; TOOLS below says where they are.

    python ocr/mozhi.py split      # which book goes into train, val or test
    python ocr/mozhi.py pages      # word images -> files Tesseract can train on
    python ocr/mozhi.py score --part val --model nep=<folder with nep.traineddata>
    python ocr/mozhi.py train --minutes 60

Why our own split: in the official one nearly every test page is also a training page (Hindi 723 of 740,
Marathi 874 of 903), so its test score says little about new documents. Here a book is in one part only.

Rules, fixed before the first training: choose the model with val; score test once, at the end; report
the result also when training does not help. Hindi and Marathi have letters that Nepali does not use
(OTHER_LETTERS). Words with them are left out of the training, and the scores are given with and without them.
"""
import argparse
import json
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).parent))
from evaluate_ocr import edit_distance, normalize

RESEARCH = Path(__file__).resolve().parents[1]
DATA = RESEARCH / "data" / "mozhi"
RUNS = RESEARCH / "runs" / "ocr" / "mozhi"
TOOLS = Path.home() / "miniforge3" / "envs" / "tesstrain"
LANGUAGES = ("hindi", "marathi")
SEED = 13
WORDS_PER_FILE = 500
BORDER = 8  # white pixels around a word; the images are cut very close to the letters
OTHER_LETTERS = re.compile("[\u093c\u0929\u0931\u0934\u0933\u0945\u0949\u090d\u0911]")  # nukta, ळ, ऱ, ऍ, ऑ and their signs
SCORE_WORDS = 3000  # per language and part, the same words for every model


# ---- split ------------------------------------------------------------------------------------


def read_words():
    """All words of the three official parts: [{language, book, page, image, text}]"""
    words = []
    for language in LANGUAGES:
        for part in ("train", "val", "test"):
            folder = DATA / language / part / part
            for row in (folder / f"{part}_gt.txt").read_text(encoding="utf-8-sig").splitlines():
                image, text = row.split("\t")
                book, page = re.match(r"images/(\d+)-(\d+)_", image).groups()
                words.append({"language": language, "book": book, "page": f"{book}-{page}",
                              "image": str((folder / image).relative_to(DATA)), "text": normalize(text)})
    return words


def split_books(words):
    """Shuffle the books; the first ones with 10% of the words are test, the next 10% val, the rest train.
    A book with more than 15% of a language stays in train, or little would be left to learn from."""
    part_of = {}
    for language in LANGUAGES:
        size = Counter(w["book"] for w in words if w["language"] == language)
        total = sum(size.values())
        small = sorted(b for b in size if size[b] <= 0.15 * total)
        random.Random(SEED).shuffle(small)
        for part in ("test", "val"):
            count = 0
            while count < 0.10 * total:
                book = small.pop()
                part_of[f"{language}/{book}"] = part
                count += size[book]
    return part_of


def command_split(args):
    words = read_words()
    part_of = split_books(words)
    parts = defaultdict(list)
    for word in words:
        parts[part_of.get(f"{word['language']}/{word['book']}", "train")].append(word)
    for part, chosen in parts.items():
        random.Random(SEED).shuffle(chosen)
        (DATA / f"{part}.jsonl").write_text("".join(json.dumps(w, ensure_ascii=False) + "\n" for w in chosen))
        for language in LANGUAGES:
            mine = [w for w in chosen if w["language"] == language]
            print(part, language, len(mine), "words, books:", sorted({w["book"] for w in mine}))


def load(part):
    return [json.loads(line) for line in (DATA / f"{part}.jsonl").read_text().splitlines()]


# ---- files for Tesseract ----------------------------------------------------------------------


def word_image(word):
    image = ImageOps.autocontrast(Image.open(DATA / word["image"]).convert("L"))
    return ImageOps.expand(image, BORDER, fill=255)


def save_pages(words, path):
    """One TIFF with one word on each page."""
    images = [word_image(w) for w in words]
    images[0].save(path, save_all=True, append_images=images[1:], dpi=(300, 300))
    return images


def make_training_file(job):
    words, base = job
    if base.with_suffix(".lstmf").exists():
        return
    tiff = base.with_suffix(".tif")
    lines = []
    for number, (word, image) in enumerate(zip(words, save_pages(words, tiff))):
        box = f"0 0 {image.width} {image.height} {number}"
        lines += [f"WordStr {box} #{word['text']}", f"\t {box}"]
    base.with_suffix(".box").write_text("\n".join(lines) + "\n")
    run([TOOLS / "bin/tesseract", tiff, base, "--psm", "13", "--tessdata-dir", TOOLS / "share/tessdata_best",
         "-l", "nep", TOOLS / "share/tessdata/configs/lstm.train"])
    tiff.unlink()
    base.with_suffix(".box").unlink()


def run(command):
    result = subprocess.run([str(c) for c in command], capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"{command[0]} failed:\n{result.stderr[-2000:]}")
    return result


def command_pages(args):
    for part in ("train",):  # val and test are only read by `score`
        words = [w for w in load(part) if not OTHER_LETTERS.search(w["text"])][:args.limit]
        folder = DATA / "lstmf" / part
        folder.mkdir(parents=True, exist_ok=True)
        jobs = [(words[i:i + WORDS_PER_FILE], folder / f"{i:06d}") for i in range(0, len(words), WORDS_PER_FILE)]
        with ThreadPoolExecutor(7) as pool:
            list(pool.map(make_training_file, jobs))
        files = [str(base.with_suffix(".lstmf")) for _, base in jobs]
        (DATA / f"{part}_files.txt").write_text("\n".join(files) + "\n")
        print(part, len(words), "words in", len(files), "files")


# ---- score ------------------------------------------------------------------------------------


def read_with(words, folder, language, name):
    """Text of every word. The words are read in parts, several at the same time."""
    def read(start):
        tiff = RUNS / f"_{name}_{start}.tif"
        save_pages(words[start:start + 250], tiff)
        text = run([TOOLS / "bin/tesseract", tiff, "-", "--psm", "7", "--tessdata-dir", folder, "-l", language]).stdout
        tiff.unlink()
        pages = text.split("\f")
        assert len(pages) == len(words[start:start + 250]), "one text for each word expected"
        return [normalize(p) for p in pages]

    with ThreadPoolExecutor(7) as pool:
        return [text for part in pool.map(read, range(0, len(words), 250)) for text in part]


def scores(words, found):
    """CER, and the share of words read exactly, with a 95% range that treats a page as one unit."""
    by_page = defaultdict(lambda: [0, 0, 0, 0])
    for word, text in zip(words, found):
        page = by_page[word["page"]]
        page[0] += edit_distance(word["text"], text)
        page[1] += len(word["text"])
        page[2] += word["text"] == text
        page[3] += 1

    def total(pages):
        wrong, letters, right, count = map(sum, zip(*pages))
        return 100 * wrong / letters, 100 * right / count

    pages, rng = list(by_page.values()), random.Random(SEED)
    samples = [total(rng.choices(pages, k=len(pages))) for _ in range(1000)]
    ranges = [[round(sorted(s[i] for s in samples)[k], 1) for k in (24, 974)] for i in (0, 1)]
    cer, exact = total(pages)
    return {"words": len(words), "cer": round(cer, 2), "cer_range": ranges[0],
            "exact": round(exact, 1), "exact_range": ranges[1]}


def command_score(args):
    RUNS.mkdir(parents=True, exist_ok=True)
    language, folder = args.model.split("=")
    all_words, result = load(args.part), {}
    for data_language in LANGUAGES:
        words = [w for w in all_words if w["language"] == data_language][:args.words]
        found = read_with(words, Path(folder).expanduser(), language, args.name)
        nepali = [(w, f) for w, f in zip(words, found) if not OTHER_LETTERS.search(w["text"])]
        result[data_language] = {"all": scores(words, found), "nepali_letters": scores(*zip(*nepali))}
        for group, values in result[data_language].items():
            print(f"{args.name:14} {args.part} {data_language:8} {group:15} {values}", flush=True)
        with open(RUNS / f"{args.name}_{args.part}_{data_language}.jsonl", "w") as out:
            for word, text in zip(words, found):
                out.write(json.dumps({"truth": word["text"], "found": text, "image": word["image"]},
                                     ensure_ascii=False) + "\n")
    (RUNS / f"{args.name}_{args.part}.json").write_text(json.dumps(result, indent=2))


# ---- train ------------------------------------------------------------------------------------


def command_train(args):
    """Continue the training of Google's Nepali model (the exact "best" version, not the small one)."""
    folder = RUNS / args.name
    folder.mkdir(parents=True, exist_ok=True)
    start = TOOLS / "share/tessdata_best/nep.traineddata"
    run([TOOLS / "bin/combine_tessdata", "-e", start, folder / "start.lstm"])
    command = [TOOLS / "bin/lstmtraining", "--continue_from", folder / "start.lstm", "--traineddata", start,
               "--model_output", folder / "model", "--train_listfile", DATA / "train_files.txt",
               # without reset, the rate stored in Google's model is used and --learning_rate is ignored
               "--reset_learning_rate", "--learning_rate", args.rate, "--max_iterations", args.steps, "--max_image_MB", 2000]
    with open(folder / "training.log", "w") as log:
        process = subprocess.Popen([str(c) for c in command], stdout=log, stderr=subprocess.STDOUT)
        try:
            process.wait(args.minutes * 60)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait()
    print("".join(open(folder / "training.log").readlines()[-3:]))


def command_export(args):
    """Turn a saved training state into a folder that `score --model nep=<folder>` can read."""
    folder = args.checkpoint.with_suffix("")
    folder.mkdir(exist_ok=True)
    run([TOOLS / "bin/lstmtraining", "--stop_training", "--continue_from", args.checkpoint,
         "--traineddata", TOOLS / "share/tessdata_best/nep.traineddata", "--model_output", folder / "nep.traineddata"])
    print(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("split")
    p.set_defaults(run=command_split)
    p = commands.add_parser("pages")
    p.add_argument("--limit", type=int, help="only the first words of each part")
    p.set_defaults(run=command_pages)
    p = commands.add_parser("score")
    p.add_argument("--part", choices=["val", "test"], default="val")
    p.add_argument("--model", required=True, help="language=folder, for example nep=/path/to/tessdata")
    p.add_argument("--name", required=True, help="name of the result files")
    p.add_argument("--words", type=int, default=SCORE_WORDS)
    p.set_defaults(run=command_score)
    p = commands.add_parser("train")
    p.add_argument("--name", required=True)
    p.add_argument("--minutes", type=float, default=60)
    p.add_argument("--steps", type=int, default=200_000, help="one step is one word")
    p.add_argument("--rate", type=float, default=0.0001)
    p.set_defaults(run=command_train)
    p = commands.add_parser("export")
    p.add_argument("checkpoint", type=Path)
    p.set_defaults(run=command_export)
    args = parser.parse_args()
    args.run(args)
