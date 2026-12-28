"""Build the IntelliDocs query-router dataset (v2).

The v1 router's training labels were not released, so this script regenerates a
labelled dataset from documented templates + slot fillers.

Labelling guideline
-------------------
image_retrieval : the user wants an image / file / scan returned to them
                  ("show my citizenship card", "photos from Pokhara").
text_retrieval  : the user wants a *fact or summary from their own documents*
                  ("what is my citizenship number?", "when does my license expire?").
freewill        : general knowledge, chit-chat or tasks that do not depend on the
                  user's documents ("what is a PAN number?", "hi", "write a poem").

Leakage control: every template is assigned to exactly one split (train/val/test) by a
stable hash, so test sentences come from templates the model never saw.
Separate hand-written challenge sets (challenge.jsonl, challenge_ne.jsonl) are not
template-generated, and no challenge sentence is allowed into the generated data.

Round 3 adds Nepali in Devanagari ("ne") and romanized Nepali ("rom") from templates_ne.py.
The round-2 rows (lang "en") are generated first with the same seed, so they are unchanged.

Usage: python make_dataset.py --out ../data/router
"""
import argparse
import hashlib
import json
import random
import re
from pathlib import Path

from templates_ne import SLOTS_NE, SLOTS_ROM, TEMPLATES_NE, TEMPLATES_ROM

LABELS = ["freewill", "image_retrieval", "text_retrieval"]  # ids 0,1,2 (matches classificationModel.ID2LABEL)

# ---------------------------------------------------------------------------
# Slot fillers
# ---------------------------------------------------------------------------
DOCS = [
    "citizenship", "citizenship card", "citizenship certificate", "nagarikta", "passport",
    "driving license", "driving licence", "license", "national id card", "voter id",
    "pan card", "PAN certificate", "SEE marksheet", "SLC certificate", "+2 transcript",
    "bachelor's transcript", "degree certificate", "character certificate", "migration certificate",
    "birth certificate", "marriage certificate", "insurance policy", "bank statement",
    "electricity bill", "water bill", "internet bill", "rent agreement", "lalpurja",
    "land ownership certificate", "vehicle bluebook", "bluebook", "salary slip", "offer letter",
    "experience letter", "tax clearance certificate", "vaccination card", "medical report",
    "prescription", "lab report", "admit card", "student id card", "employee id card",
    "visa", "work permit", "NOC letter", "resume", "CV", "receipt", "invoice", "warranty card",
]
OWNERS = [
    "my", "my", "my", "my mom's", "my father's", "my sister's", "my brother's", "my wife's",
    "my husband's", "my son's", "my daughter's", "our", "grandpa's", "Bhagwati's", "Ram's",
    "Sita's", "the family's",
]
FIELDS = [
    "date of birth", "DOB", "citizenship number", "passport number", "expiry date", "issue date",
    "issued district", "permanent address", "father's name", "mother's name", "grandfather's name",
    "license number", "blood group", "GPA", "total marks", "grade in maths", "symbol number",
    "registration number", "policy number", "premium amount", "account number", "balance",
    "due amount", "due date", "billing month", "customer id", "plot number", "area of the land",
    "vehicle number", "engine number", "renewal date", "salary", "joining date", "employer name",
    "visa type", "validity", "doctor's name", "diagnosis", "hemoglobin level", "exam center",
    "roll number", "invoice number", "total amount", "warranty period", "PAN number", "ward number",
]
PLACES = [
    "Pokhara", "Kathmandu", "Lumbini", "Chitwan", "Biratnagar", "Dharan", "Ilam", "Mustang",
    "Everest base camp", "Nagarkot", "Bhaktapur Durbar Square", "Rara lake", "the beach",
    "the mountains", "college", "the office", "the wedding", "Dashain", "Tihar", "the picnic",
]
SCENES = [
    "a temple", "mountains", "a lake", "snow", "a sunset", "my dog", "a cat", "people dancing",
    "a group photo", "a birthday cake", "a red car", "a bike", "children playing", "a river",
    "a stone", "a bridge", "a crowd", "a stage", "food", "a stupa", "trees", "a waterfall",
]
YEARS = ["2019", "2020", "2021", "2022", "2023", "2024", "2025", "2078 BS", "2080 BS", "last year", "this year"]
TOPICS = [
    "photosynthesis", "black holes", "the French revolution", "machine learning", "inflation",
    "the Nepali constitution", "climate change", "the stock market", "quantum computing", "yoga",
    "the Himalayas", "cricket", "Python decorators", "the water cycle", "democracy", "the internet",
    "a PAN number", "a passport", "a citizenship certificate", "a driving license", "GPA",
    "retrieval-augmented generation", "OCR", "a vector database", "Dashain", "momo",
]
TASKS = [
    "write a poem about rain", "tell me a joke", "translate 'thank you' to Nepali",
    "give me a recipe for momo", "suggest a name for my cafe", "help me plan a trip to Pokhara",
    "write an email asking for leave", "summarize the plot of Muna Madan",
    "explain recursion with an example", "give me tips for an interview", "motivate me to study",
    "solve 23 times 17", "what should I eat for dinner", "recommend a good book",
    "write a birthday wish for my friend", "how do I apply for a passport in Nepal",
    "what documents are needed for a driving license in Nepal", "how to renew a citizenship card",
]
GREETINGS = ["hi", "hello", "hey there", "namaste", "good morning", "how are you", "thanks", "thank you so much",
             "who are you", "what can you do", "bye", "you are awesome", "k cha", "sanchai hunuhunchha"]

SLOTS = {"doc": DOCS, "owner": OWNERS, "field": FIELDS, "place": PLACES, "scene": SCENES,
         "year": YEARS, "topic": TOPICS, "task": TASKS, "greet": GREETINGS}

# ---------------------------------------------------------------------------
# Templates (label, template)
# ---------------------------------------------------------------------------
TEMPLATES = {
    "image_retrieval": [
        "show me {owner} {doc}", "show {owner} {doc}", "find {owner} {doc}", "open {owner} {doc}",
        "display {owner} {doc}", "can you show me {owner} {doc}?", "i need the photo of {owner} {doc}",
        "give me the scanned copy of {owner} {doc}", "pull up {owner} {doc} image",
        "where is the picture of {owner} {doc}", "fetch {owner} {doc} scan",
        "send me {owner} {doc}", "get me the image of {owner} {doc}", "i want to see {owner} {doc}",
        "show the front side of {owner} {doc}", "show the back side of {owner} {doc}",
        "find the file for {owner} {doc}", "retrieve {owner} {doc} document",
        "show me photos from {place}", "find pictures of {place}", "show images taken in {place}",
        "give me pictures with {scene}", "find a photo with {scene}", "show me an image of {scene}",
        "any pics of {scene}?", "show photos of {scene} from {place}", "show my {year} photos from {place}",
        "find the image where there is {scene}", "display all pictures from {place} trip",
        "i'm looking for the photo of {scene}", "search my gallery for {scene}",
        "show me the image with {scene} in it", "find my {year} {doc}", "show {owner} {doc} from {year}",
        "mero {doc} ko photo dekhau", "{doc} ko photo dekhaunu", "{place} ko photo haru dekhau",
        "{owner} {doc} pic", "{doc} image please", "pictures of {scene} please",
        "can i get the copy of {owner} {doc} to print", "show me all scanned documents",
        "show me all my id cards", "open the latest uploaded photo", "show my recent screenshots",
        # round 2: "give me <the document itself>" contrasts with "give me a summary of ..."
        "give me {owner} {doc}", "give me a copy of {owner} {doc}", "give me the original {owner} {doc}",
        "give me the photo of {owner} {doc}", "give me {owner} {doc} file", "give me the pdf of {owner} {doc}",
        "hand me the scan of {owner} {doc}", "i need a copy of {owner} {doc} to submit",
        "give me {owner} {doc}, i need to print it", "attach {owner} {doc}",
    ],
    "text_retrieval": [
        "what is the {field} on {owner} {doc}?", "what's {owner} {field}?", "what is {owner} {field}",
        "tell me the {field} from {owner} {doc}", "find the {field} in {owner} {doc}",
        "according to {owner} {doc}, what is the {field}?", "when does {owner} {doc} expire?",
        "when was {owner} {doc} issued?", "which district issued {owner} {doc}?",
        "read the {field} from {owner} {doc}", "what does {owner} {doc} say about the {field}?",
        "summarize {owner} {doc}", "give me a summary of {owner} {doc}",
        "what are the key details in {owner} {doc}?", "extract the {field} from {owner} {doc}",
        "how much is the {field} in {owner} {doc}?", "is {owner} {doc} still valid?",
        "what name is written on {owner} {doc}?", "list all details of {owner} {doc}",
        "what was the {field} in {year}?", "what is the {field} mentioned in {owner} {year} {doc}?",
        "do i have any document that mentions {field}?", "which of my documents has the {field}?",
        "compare the {field} on {owner} {doc} and passport", "copy the {field} from {owner} {doc}",
        "how many {doc} do i have uploaded?", "who is the issuing authority of {owner} {doc}?",
        "mero {doc} ma {field} k cha?", "{owner} {field} k ho?", "{doc} ma lekheko {field} bhana",
        "{field} of {owner} {doc}", "{owner} {doc} {field}?", "{field}?? from {doc}",
        "i forgot {owner} {field}, check my documents", "remind me what {owner} {field} is",
        "what does the {doc} say?", "explain what is written in {owner} {doc}",
        "who is our deputy head of department according to the notice?",
        "what is the deadline mentioned in the notice i uploaded?",
        "what did the {doc} say about payment?", "how much did i pay in {owner} {doc}?",
        # round 2: summary / overview phrasings (round-1 router confused these with image requests)
        "summarize {owner} {doc} for me", "can you summarise {owner} {doc}", "give me an overview of {owner} {doc}",
        "what is {owner} {doc} about?", "brief me on {owner} {doc}", "key points of {owner} {doc}",
        "tl;dr of {owner} {doc}", "give me the gist of {owner} {doc}", "explain {owner} {doc} in short",
        "what are the important points in {owner} {doc}?", "give me the main details from {owner} {doc}",
        "{owner} {doc} ko summary deu", "{doc} ma k k lekheko cha?", "short summary of {owner} {doc} please",
        "give me the highlights of {owner} {doc}", "describe the contents of {owner} {doc}",
        "what information does {owner} {doc} contain?", "break down {owner} {doc} for me",
        "give me a quick rundown of {owner} {doc}", "in one line, what does {owner} {doc} say?",
    ],
    "freewill": [
        "what is {topic}?", "explain {topic}", "explain {topic} in simple words", "tell me about {topic}",
        "how does {topic} work?", "why is {topic} important?", "teach me {topic}",
        "give me a short note on {topic}", "{task}", "can you {task}?", "please {task}",
        "{greet}", "{greet}!", "{greet}, {task}", "what is the full form of PAN?",
        "what does DOB stand for?", "what is the capital of Nepal?", "who wrote Muna Madan?",
        "how tall is Mount Everest?", "what is the weather like today?", "what's the news today?",
        "what is the difference between a passport and a visa?",
        "what is the use of a citizenship certificate in general?",
        "how long is a passport usually valid in Nepal?", "what is a good GPA?",
        "write a cover letter for a software job", "convert 2080 BS to AD",
        "what's 15 percent of 2400?", "define {topic}", "{topic} bare bhana", "{topic} k ho?",
        "malai {topic} bujhau", "how can i improve my {field_generic}?", "is {topic} useful?",
        "give me 5 facts about {topic}", "write a story about {scene}", "describe {place} for a tourist",
    ],
}
FIELD_GENERIC = ["handwriting", "english", "credit score", "health", "memory", "typing speed", "sleep"]
SLOTS["field_generic"] = FIELD_GENERIC


def _fill(template: str, rng: random.Random, slots=SLOTS) -> str:
    out = template
    for name, values in slots.items():
        token = "{" + name + "}"
        while token in out:
            out = out.replace(token, rng.choice(values), 1)
    return out


def _noise(text: str, rng: random.Random) -> str:
    """Light realistic noise: casing, punctuation, a typo."""
    r = rng.random()
    if r < 0.25:
        text = text.lower()
    elif r < 0.35:
        text = text.capitalize()
    if rng.random() < 0.2:
        text = text.rstrip("?!.")
    if rng.random() < 0.08 and len(text) > 6:
        i = rng.randrange(1, len(text) - 1)
        text = text[:i] + text[i + 1] + text[i] + text[i + 2:]  # swap two letters
    return " ".join(text.split())


# Common spelling confusions; Devanagari letters are never reordered, which would break them.
NE_SPELLING = [("ी", "ि"), ("ि", "ी"), ("ू", "ु"), ("ु", "ू"), ("श", "स"), ("ँ", "ं"), ("व", "ब")]
ROM_SPELLING = [("cha", "chha"), ("cha", "xa"), ("k ho", "ke ho"), ("k k", "ke ke"), ("kati", "kti"), ("mero", "mro"),
                ("dekhau", "dekhauna"), ("bhana", "vana"), ("deu", "dinus"), ("ph", "f"), ("aa", "a"), ("sh", "s")]


def _noise_ne(text: str, rng: random.Random) -> str:
    if rng.random() < 0.3:
        text = text.rstrip("?")
    elif rng.random() < 0.1:
        text = text.rstrip("?") + "।"
    return _respell(text, NE_SPELLING, 0.2, rng)


def _noise_rom(text: str, rng: random.Random) -> str:
    return _noise(_respell(text, ROM_SPELLING, 0.4, rng), rng)


def _respell(text: str, pairs, chance: float, rng: random.Random) -> str:
    options = [(a, b) for a, b in pairs if a in text]
    if options and rng.random() < chance:
        a, b = rng.choice(options)
        at = rng.choice([m.start() for m in re.finditer(re.escape(a), text)])
        text = text[:at] + b + text[at + len(a):]
    return text


def _split_of(template: str) -> str:
    h = int(hashlib.md5(template.encode()).hexdigest(), 16) % 100
    return "train" if h < 70 else ("val" if h < 80 else "test")


LANGUAGES = {  # name: (templates, slots, noise function)
    "en": (TEMPLATES, SLOTS, _noise),
    "ne": (TEMPLATES_NE, SLOTS_NE, _noise_ne),
    "rom": (TEMPLATES_ROM, SLOTS_ROM, _noise_rom),
}


def _normal(text: str) -> str:
    return " ".join(re.sub(r"[?!.।,]", " ", text.lower()).split())


def challenge_texts():
    here = Path(__file__).parent
    return {
        _normal(json.loads(line)["text"])
        for name in ("challenge.jsonl", "challenge_ne.jsonl")
        for line in open(here / name, encoding="utf-8")
    }


def build(lang: str, per_template: int, seed: int, banned=frozenset()):
    all_templates, slots, noise = LANGUAGES[lang]
    rng = random.Random(seed)
    splits = {"train": [], "val": [], "test": []}
    seen = set()
    for label, templates in all_templates.items():
        for t in templates:
            split = _split_of(t)
            n_unique = 1 if "{" not in t else per_template
            made = 0
            for _ in range(n_unique * 3):
                if made >= n_unique:
                    break
                text = noise(_fill(t, rng, slots), rng)
                if text.lower() in seen or _normal(text) in banned:
                    continue
                seen.add(text.lower())
                splits[split].append({"text": text, "label": label, "lang": lang, "template": t})
                made += 1
    for s in splits.values():
        rng.shuffle(s)
    return splits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(Path(__file__).resolve().parents[1] / "data" / "router"))
    ap.add_argument("--per-template", type=int, default=40)
    ap.add_argument("--per-template-ne", type=int, default=25, help="for each Nepali template")
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    banned = challenge_texts()
    # Round-2 English rows stay exactly as published, so the ban only applies to new rows.
    parts = [build("en", args.per_template, args.seed)] + [
        build(lang, args.per_template_ne, args.seed, banned) for lang in ("ne", "rom")
    ]
    for name in ("train", "val", "test"):
        rows = [r for part in parts for r in part[name]]
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        for lang in LANGUAGES:
            mine = [r for r in rows if r["lang"] == lang]
            counts = {l: sum(r["label"] == l for r in mine) for l in LABELS}
            print(f"{name}/{lang}: {len(mine)} examples, {len({r['template'] for r in mine})} templates, {counts}")


if __name__ == "__main__":
    main()
