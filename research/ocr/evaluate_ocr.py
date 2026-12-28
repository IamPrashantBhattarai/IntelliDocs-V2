"""Measure how correctly the OCR reads the fake documents (see make_cards.py and make_bluebooks.py).

    python ocr/evaluate_ocr.py                       # the OCR the backend uses now
    python ocr/evaluate_ocr.py --method v1_cleanup   # what the backend did before
    python ocr/evaluate_ocr.py --method no_cleanup   # Tesseract on the untouched photo
    python ocr/evaluate_ocr.py --cards data/ocr_bluebooks --out runs/ocr/bluebooks

Scores:
  CER     wrong, missing and extra characters / characters on the card (0 is perfect, can pass 100%)
  WER     the same, counted in words
  fields  share of important fields (names, numbers, dates, districts) that are in the OCR text
          exactly as printed. One wrong letter makes the field wrong.
  short   numbers with less than 6 digits, such as wards, days and years: how many are right, and how many wrong ones the app warns about

Characters are Unicode code points, so a Nepali letter and its vowel sign count as two.
Writes runs/ocr/<method>.jsonl (the text read from every image) and <method>_scores.json.
"""
import argparse
import json
import random
import re
import sys
import unicodedata
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

RESEARCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RESEARCH.parent / "backend"))

# Short fields (ward, day, month, sex) are left out: "५" is easily found somewhere by accident.
FIELDS = ["number", "name", "father", "mother", "spouse", "officer", "birth_year", "issue_date",
          "birth_district", "home_district", "office",
          # bluebook: vehicle page, then the columns of the renewal table (paid_1, paid_2, ...)
          "registered", "company", "model", "engine", "chassis", "made",
          "tax_year", "paid", "expiry", "receipt", "amount"]
LATIN_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


# ---- reading ----------------------------------------------------------------------------------


def read_current(path):
    from textExtractionFromImgModel import read_image

    return read_image(str(path))


def tesseract(image):
    import config
    import pytesseract

    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD
    text = pytesseract.image_to_string(image, config=f"--oem 3 --psm 6 -l {config.OCR_LANGS}")
    return {"text": text, "unsure_numbers": []}


def read_with_v1_cleanup(path):
    """What the backend did until December 2026: more contrast, then one fixed limit for black."""
    from PIL import Image, ImageEnhance, ImageFilter

    image = ImageEnhance.Contrast(Image.open(path).convert("L")).enhance(2.0)
    return tesseract(image.filter(ImageFilter.SMOOTH).point(lambda x: 0 if x < 128 else 255, "1"))


def read_without_cleanup(path):
    from PIL import Image

    return tesseract(Image.open(path))


METHODS = {"current": read_current, "v1_cleanup": read_with_v1_cleanup, "no_cleanup": read_without_cleanup}


# ---- scoring ----------------------------------------------------------------------------------


def normalize(text):
    """One way to write the same text: standard Unicode form, no invisible joiners, single spaces."""
    text = unicodedata.normalize("NFC", text).replace("\u200c", "").replace("\u200d", "")
    return " ".join(text.split())


def edit_distance(truth, found):
    """Smallest number of insertions, deletions and replacements that turn found into truth."""
    previous = list(range(len(found) + 1))
    for i, a in enumerate(truth, start=1):
        current = [i]
        for j, b in enumerate(found, start=1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (a != b)))
        previous = current
    return previous[-1]


def _part_of_word(char):
    return char != "" and (char.isalnum() or unicodedata.category(char).startswith("M"))


def count_whole(value, text):
    """How often value is in text as whole words, so "राम" is not found inside "रामेछाप"."""
    count, start = 0, text.find(value)
    while start != -1:
        end = start + len(value)
        if not _part_of_word(text[start - 1:start]) and not _part_of_word(text[end:end + 1]):
            count += 1
        start = text.find(value, start + 1)
    return count


def kind_of(field):
    """paid_3 -> paid"""
    return re.sub(r"_\d+$", "", field)


def check_fields(fields, text):
    """{field: True/False}. A value printed twice must also be found twice to count twice."""
    result, used = {}, defaultdict(int)
    for field in sorted(fields, key=lambda f: FIELDS.index(kind_of(f)) if kind_of(f) in FIELDS else -1):
        if kind_of(field) in FIELDS:
            value = normalize(fields[field])
            used[value] += 1
            result[field] = count_whole(value, text) >= used[value]
    return result


def find_short_numbers(fields, words):
    """[(field, position)] of the short numbers (ward, day, month, year...) among the words of a card."""
    found, position = [], 0
    for field, value in fields.items():  # in the order in which they stand on the card
        parts = normalize(value).split()
        while words[position:position + len(parts)] != parts:
            position += 1
        if value.isdigit() and len(value) < 6:
            found.append((field, position))
        position += len(parts)
    return found


def match_words(truth, found):
    """{position in truth: position in found}, so that the matched words are as similar as possible."""
    def difference(a, b):
        return 1.6 * edit_distance(a, b) / max(len(a), len(b))  # above 1.0 two gaps can be cheaper

    cost = [[float(j) for j in range(len(found) + 1)]]
    for i, a in enumerate(truth, start=1):
        row = [float(i)]
        for j, b in enumerate(found, start=1):
            row.append(min(cost[i - 1][j - 1] + difference(a, b), cost[i - 1][j] + 1, row[j - 1] + 1))
        cost.append(row)
    i, j, pairs = len(truth), len(found), {}
    while i and j:
        if abs(cost[i][j] - cost[i - 1][j - 1] - difference(truth[i - 1], found[j - 1])) < 1e-9:
            i, j = i - 1, j - 1
            pairs[i] = j
        elif abs(cost[i][j] - cost[i - 1][j] - 1) < 1e-9:
            i -= 1
        else:
            j -= 1
    return pairs


def check_short_numbers(fields, truth, found, unsure):
    """{field: [read right, app warns]}. ५ and 5 count as the same digit."""
    def simple(word):
        return word.strip(".,:;|।()").translate(LATIN_DIGITS)

    truth, found = truth.split(), found.split()
    pairs, unsure = match_words(truth, found), {simple(u) for u in unsure}
    result = {}
    for field, i in find_short_numbers(fields, truth):
        word = simple(found[pairs[i]]) if i in pairs else ""
        result[field] = [word == simple(truth[i]), word in unsure]
    return result


def score_image(job):
    card, folder, method = job
    reading = METHODS[method](Path(folder) / card["file"])
    truth, found = normalize(card["text"]), normalize(reading["text"])
    return {
        "file": card["file"], "card": card["card"], "side": card["side"], "effect": card["effect"],
        "split": card["split"], "font": card["font"], "text": reading["text"], "unsure_numbers": reading["unsure_numbers"],
        "print": "off the line" if card["shift"] else "on the line",
        "char_errors": edit_distance(truth, found), "chars": len(truth),
        "word_errors": edit_distance(truth.split(), found.split()), "words": len(truth.split()),
        "fields": check_fields(card["fields"], found),
        "short_numbers": check_short_numbers(card["fields"], truth, found, reading["unsure_numbers"]),
        # Tesseract sometimes writes ५ as 5. For a number that is a smaller mistake than a wrong digit.
        "number_any_script": count_whole(card["fields"]["number"].translate(LATIN_DIGITS), found.translate(LATIN_DIGITS)) > 0,
    }


def summarize(results):
    checks = [ok for r in results for ok in r["fields"].values()]
    return {
        "images": len(results),
        "cer": 100 * sum(r["char_errors"] for r in results) / sum(r["chars"] for r in results),
        "wer": 100 * sum(r["word_errors"] for r in results) / sum(r["words"] for r in results),
        "fields": 100 * sum(checks) / len(checks),
        "number_any_script": 100 * sum(r["number_any_script"] for r in results) / len(results),
    }


def summarize_short_numbers(results):
    checks = [check for r in results for check in r["short_numbers"].values()]
    return {"total": len(checks), "wrong": sum(not right for right, _ in checks),
            "wrong_with_warning": sum(warned and not right for right, warned in checks),
            "right_with_warning": sum(warned and right for right, warned in checks)}


def person_range(results, score, rounds=1000):
    """95% range of a score if we had drawn other people from the same generator (bootstrap)."""
    people = defaultdict(list)
    for r in results:
        people[r["card"].split("_")[0]].append(r)
    groups, rng = list(people.values()), random.Random(0)
    values = sorted(summarize([r for g in rng.choices(groups, k=len(groups)) for r in g])[score] for _ in range(rounds))
    return [values[int(0.025 * rounds)], values[int(0.975 * rounds) - 1]]


def make_report(results):
    report = {}
    for split in ("dev", "test"):
        part = [r for r in results if r["split"] == split]
        if not part:
            continue
        groups = {"all": part}
        for key in ("side", "effect", "print", "font"):
            for value in dict.fromkeys(r[key] for r in part):
                groups[f"{key}={value}"] = [r for r in part if r[key] == value]
        sides = list(dict.fromkeys(r["side"] for r in part))
        for side in sides:
            for effect in dict.fromkeys(r["effect"] for r in part):
                group = [r for r in part if (r["side"], r["effect"]) == (side, effect)]
                if group:
                    groups[f"{side}, {effect}"] = group
        by_field = {}
        for side in sides:
            for field in FIELDS:
                checks = [ok for r in part if r["side"] == side for f, ok in r["fields"].items() if kind_of(f) == field]
                if checks:
                    by_field[f"{side} {field}"] = 100 * sum(checks) / len(checks)
        report[split] = {"scores": {name: summarize(group) for name, group in groups.items()}, "by_field": by_field,
                         "short_numbers": {side: summarize_short_numbers([r for r in part if r["side"] == side]) for side in sides},
                         "range_95": {score: person_range(part, score) for score in ("cer", "fields")}}
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--method", choices=METHODS, default="current")
    ap.add_argument("--cards", type=Path, default=RESEARCH / "data" / "ocr_cards")
    ap.add_argument("--out", type=Path, default=RESEARCH / "runs" / "ocr")
    ap.add_argument("--split", choices=["dev", "test"], help="use dev while improving the OCR, test only at the end")
    ap.add_argument("--limit", type=int, help="only the first N images, for a quick try")
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    cards = [json.loads(line) for line in open(args.cards / "cards.jsonl", encoding="utf-8")]
    cards = [c for c in cards if args.split in (None, c["split"])][:args.limit]
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(score_image, [(c, str(args.cards), args.method) for c in cards]))

    args.out.mkdir(parents=True, exist_ok=True)
    with open(args.out / f"{args.method}.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in results)
    report = make_report(results)
    (args.out / f"{args.method}_scores.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    for split, part in report.items():
        print(f"\n{args.method}, {split} people, 95% range: " + ", ".join(f"{k} {a:.1f}-{b:.1f}" for k, (a, b) in part["range_95"].items()))
        print(f"{'':34}{'images':>7}{'CER':>7}{'WER':>7}{'fields':>8}{'number*':>9}")
        for name, s in part["scores"].items():
            print(f"{name:34}{s['images']:7}{s['cer']:7.1f}{s['wer']:7.1f}{s['fields']:8.1f}{s['number_any_script']:9.1f}")
        for side, s in part["short_numbers"].items():
            print(f"short numbers, {side}: {s['total'] - s['wrong']} of {s['total']} right; warning on {s['wrong_with_warning']} of "
                  f"{s['wrong']} wrong and {s['right_with_warning']} right ones")
        print("fields:", ", ".join(f"{k} {v:.0f}" for k, v in part["by_field"].items()))
    print("\n* the whole citizenship number (bluebook: number plate) is right, whichever digits (५ or 5) it is written in")


if __name__ == "__main__":
    main()
