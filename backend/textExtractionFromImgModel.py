import re
import string
import unicodedata
from functools import lru_cache

import pytesseract
from PIL import Image
from transformers import BlipForConditionalGeneration, BlipProcessor

import config
from districtNames import correct_districts
from errors import NotConfiguredError
from photoCleanup import clean_photo
from vehicleNumbers import choose_code, find_code

if config.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD

BLIP_MODEL = "Salesforce/blip-image-captioning-large"
_LATIN_WORD = re.compile(r"^[A-Za-z]+$")
_ONLY_DIGITS = re.compile(r"^[0-9०-९/-]+$")
_SHORT_NUMBER = re.compile(r"^[0-9०-९]+([.,][0-9०-९]+)*$")
_AMOUNT = re.compile(r"^[0-9०-९]{1,3}([.,][0-9०-९]{2,3})*[.,][0-9०-९]{3}[.,][0-9०-९]{2}$")
_DATE = re.compile(r"^[0-9०-९]{4}[|/][0-9०-९]{1,2}[|/][0-9०-९]{1,2}$")
_LIKE_A_DIGIT = "SsOoIlZzBg"  # letters that Tesseract writes instead of 5, 0, 1, 2, 8 and 9
_MARKS = ".,:;|।()"  # often stand right before or after a number
MIN_DIGITS = 6  # a number with fewer digits is a short number
SURE_CONFIDENCE = 75  # below this the user is asked to check a long number
SURE_TO_REPLACE = 90  # needed before a new reading replaces a short English number
VERY_SURE = 95  # Tesseract almost never gives more than 96
MAX_NUMBERS = 20  # long and short each, per page, so a bank statement does not take minutes


@lru_cache(maxsize=1)
def _load_blip():
    processor = BlipProcessor.from_pretrained(BLIP_MODEL)
    model = BlipForConditionalGeneration.from_pretrained(BLIP_MODEL)
    model.eval()
    return processor, model


@lru_cache(maxsize=1)
def _spellchecker():
    from spellchecker import SpellChecker

    return SpellChecker()


def describe_image(image_path, num_captions=3):
    """Generate multiple captions for an image."""
    processor, model = _load_blip()
    raw_image = Image.open(image_path).convert("RGB")
    inputs = processor(raw_image, return_tensors="pt")
    outputs = model.generate(
        **inputs,
        max_length=100,
        num_return_sequences=num_captions,
        num_beams=num_captions * 2,
    )
    return [processor.decode(output, skip_special_tokens=True) for output in outputs]


def postprocess_text(text):
    """Optional English spell correction.

    Only plain Latin words are touched: Devanagari, numbers, IDs and dates are kept as-is.
    """
    if not config.OCR_SPELLCHECK:
        return text
    spell = _spellchecker()
    out = []
    for word in text.split():
        if _LATIN_WORD.match(word) and not word[0].isupper():  # leave proper nouns alone
            out.append(spell.correction(word) or word)
        else:
            out.append(word)
    return " ".join(out)


def read_words(photo, languages, page_mode, only=""):
    """Run Tesseract. Returns every word with its confidence (0-100), line and box."""
    options = f"--oem 3 --psm {page_mode} -l {languages}"
    if only:
        options += f" -c tessedit_char_whitelist={only}"
    try:
        found = pytesseract.image_to_data(photo, config=options, output_type=pytesseract.Output.DICT)
    except pytesseract.TesseractNotFoundError as e:
        raise NotConfiguredError("Tesseract is not installed, or TESSERACT_CMD is wrong.") from e
    return [
        {
            "text": text.strip(),
            "confidence": float(found["conf"][i]),
            "line": (found["block_num"][i], found["par_num"][i], found["line_num"][i]),
            "box": (found["left"][i], found["top"][i], found["width"][i], found["height"][i]),
        }
        for i, text in enumerate(found["text"])
        if text.strip(" |॥")  # lone bars are the edges of a card or table, not text
    ]


def join_words(words):
    lines = {}
    for word in words:
        if word["text"]:
            lines.setdefault(word["line"], []).append(word["text"])
    return "\n".join(" ".join(line) for line in lines.values())


def read_page(image):
    """Read the whole page. Returns (the cleaned photo that was used, its words)."""

    def count_clear(words):
        return sum(w["confidence"] >= 60 and len(w["text"]) > 1 for w in words)

    photo, without_stamp = clean_photo(image)
    words = read_words(photo, config.OCR_LANGS, page_mode=6)
    if without_stamp is not None:
        # Text written with a blue pen disappears together with the stamp, so removing the stamp
        # is only used when at least as many words can be read afterwards.
        second = read_words(without_stamp, config.OCR_LANGS, page_mode=6)
        if count_clear(second) >= count_clear(words):
            return without_stamp, second
    return photo, words


# ---- numbers: a wrong digit is easy to miss, so these are read again --------------------------


def count_digits(text):
    return len(re.findall(r"[0-9०-९]", text))


def only_digits(text):
    """The digits as 0-9 without any marks, so १,५०० and 1500 are the same."""
    return "".join(str(unicodedata.digit(c)) for c in text if c.isdigit())


def is_long_number(text):
    return count_digits(text) >= MIN_DIGITS


def is_short_number(text):
    """A ward, day, year or small amount. Words such as A4 and 2nd are not numbers."""
    return bool(_SHORT_NUMBER.match(text.strip(_MARKS))) and not is_long_number(text)


def is_plain_number(text):
    """True when only digits, - and / belong in it, as in a card number or a date.

    One wrong character is allowed, as in 00-08-77-S1531 or २०५२|०५/२४. It is False for 1,500.00,
    +977-9800000000 and PA1234567, where the other characters belong to the number.
    """
    text = text.strip(_MARKS)
    others = re.sub("[0-9०-९/-]", "", text)
    if not others:
        return True
    is_mistake = others in _LIKE_A_DIGIT or not (others.isalnum() or others in "+,")
    return len(others) == 1 and is_mistake and bool(re.search("[0-9०-९][/-][0-9०-९]", text))


def is_nepali(text):
    return len(re.findall("[०-९]", text)) > len(re.findall("[0-9]", text))


def fix_marks(text):
    """२३,५००,०० -> २३,५००.०० and २०७०|०८|०६ -> २०७०/०८/०६. The digits are never changed.

    The last group before the point always has three digits, so a last group of two is paisa.
    """
    if _AMOUNT.match(text) and "," in text:
        return text[:-3].replace(".", ",") + "." + text[-2:]
    if _DATE.match(text):
        return text.replace("|", "/")
    return text


def cut_out(photo, box, side, above):
    left, top, width, height = box
    return photo.crop((max(0, left - side), max(0, top - above),
                       min(photo.width, left + width + side), min(photo.height, top + height + above)))


def box_around(words):
    left, top = (min(w["box"][i] for w in words) for i in (0, 1))
    right, bottom = (max(w["box"][i] + w["box"][i + 2] for w in words) for i in (0, 1))
    return left, top, right - left, bottom - top


def read_number_again(photo, word, space):
    """Cut out one number, with some space around it. In a plain number only digits, - and / are allowed."""
    size = min(word["box"][3], 60)
    cut = cut_out(photo, word["box"], int(size * 0.5), int(size * space))
    languages, digits = ("nep", "०१२३४५६७८९") if is_nepali(word["text"]) else ("eng", "0123456789")
    only = digits + "-/" if is_plain_number(word["text"]) else ""
    parts = read_words(cut, languages, page_mode=7, only=only)
    return {
        "text": "".join(p["text"] for p in parts).strip("-/"),
        "confidence": min((p["confidence"] for p in parts), default=0),
    }


def check_marked_number(photo, word):
    """Compare the digits of 1,500.00 or PA1234567 with a second reading. The text is never changed,
    because losing a point would turn 1,500.00 into 150000. Returns True if it needs a check."""
    again = [read_number_again(photo, word, space) for space in (0.25, 0.6)]
    same = [r["confidence"] for r in again if only_digits(r["text"]) == only_digits(word["text"])]
    return not same or max(word["confidence"], *same) < SURE_CONFIDENCE


def check_number(photo, word):
    """Read a long number three times. Returns (the best reading, True if it needs a check)."""
    if not is_plain_number(word["text"]):
        return word["text"], check_marked_number(photo, word)
    text = word["text"].rstrip(_MARKS)
    readings = [{**word, "text": text}] if _ONLY_DIGITS.match(text) else []
    readings += [read_number_again(photo, word, space) for space in (0.25, 0.6)]
    readings = [r for r in readings if is_long_number(r["text"])]
    if not readings:
        return word["text"], True
    best = max(readings, key=lambda r: r["confidence"])
    same = sum(r["text"] == best["text"] for r in readings)
    return word["text"].replace(text, best["text"]), same < 2 or best["confidence"] < SURE_CONFIDENCE


def read_line_again(photo, line):
    """Read one line in Nepali only. Returns its words, with boxes on the whole photo."""
    left, top, _, height = box = box_around(line)
    above = min(height, 60) // 4
    words = read_words(cut_out(photo, box, 20, above), "nep", page_mode=7)
    for word in words:
        x, y, width, height = word["box"]
        word["box"] = (x + max(0, left - 20), y + max(0, top - above), width, height)
    return words


def find_same_place(word, words):
    """The text in words that stands where word stands."""
    left, _, width, _ = word["box"]
    found = []
    for other in words:
        x, _, other_width, _ = other["box"]
        shared = min(left + width, x + other_width) - max(left, x)
        if shared > 0.5 * min(width, other_width):
            found.append(other["text"])
    return " ".join(found)


def check_short_number(photo, word, line_again):
    """Check a ward, day, month or year. Returns (the best reading, True if it needs a check).

    line_again() gives the line read in Nepali only. Nepali and English digits go wrong in
    different ways, see "Short numbers" in research/README.md:
      English  the page reading takes 1 for 4, and reading only the number is better
      Nepali   the page reading is better, because a short number alone loses its १
    """
    if not is_plain_number(word["text"]):
        return word["text"], check_marked_number(photo, word)
    text = word["text"].strip(_MARKS)
    alone = read_number_again(photo, word, 0.6)
    differs = only_digits(alone["text"]) != only_digits(text)
    if is_nepali(text):
        line_differs = only_digits(find_same_place(word, line_again())) != only_digits(text)
        return word["text"], line_differs or (differs and alone["confidence"] >= VERY_SURE)
    if differs and len(text) > 1 and len(alone["text"]) == len(text) and alone["confidence"] >= SURE_TO_REPLACE:
        return word["text"].replace(text, alone["text"]), False
    return word["text"], differs


def read_code_again(photo, box):
    """Read an engine or chassis number three times, with only English capitals and digits."""
    size, readings = min(box[3], 60), []
    for space, page_mode, zoom in ((0.25, 7, 2), (0.25, 8, 1), (0.6, 8, 1)):
        cut = cut_out(photo, box, int(size * 0.5), int(size * space))
        cut = cut.resize((cut.width * zoom, cut.height * zoom), Image.Resampling.BICUBIC)
        parts = read_words(cut, "eng", page_mode, only=string.ascii_uppercase + string.digits)
        readings.append({"text": "".join(p["text"] for p in parts), "confidence": min((p["confidence"] for p in parts), default=0)})
    return readings


def check_codes(photo, lines):
    """Read the engine and chassis numbers again. Returns (the words that were checked, unsure numbers)."""
    checked, unsure = [], []
    for line in lines:
        code = find_code([w["text"] for w in line])
        if not code:
            continue
        kind, start, end = code
        parts = line[start:end]
        choice = choose_code(kind, read_code_again(photo, box_around(parts)))
        if not choice:
            continue
        parts[0]["text"], is_unsure = choice
        for part in parts[1:]:
            part["text"] = ""  # now part of the first word
        checked += parts
        if is_unsure:
            unsure.append(parts[0]["text"])
    return checked, unsure


def check_all_numbers(photo, words):
    """Correct the numbers in words. Returns the ones the user should compare with the photo."""
    lines, lines_again = {}, {}
    for word in words:
        lines.setdefault(word["line"], []).append(word)

    def line_again(line):
        if line not in lines_again:  # one line often has several numbers
            lines_again[line] = read_line_again(photo, lines[line])
        return lines_again[line]

    checked, unsure = check_codes(photo, lines.values())
    words = [w for w in words if not any(w is c for c in checked)]
    for word in words:
        word["text"] = fix_marks(word["text"])
    for word in [w for w in words if is_long_number(w["text"])][:MAX_NUMBERS]:
        word["text"], is_unsure = check_number(photo, word)
        if is_unsure:
            unsure.append(word["text"].strip(_MARKS))
    for word in [w for w in words if is_short_number(w["text"])][:MAX_NUMBERS]:
        word["text"], is_unsure = check_short_number(photo, word, lambda: line_again(word["line"]))
        if is_unsure:
            unsure.append(word["text"].strip(_MARKS))
    return unsure


def read_image(image):
    """Read a photo, given as a path or a PIL image.

    Returns {"text": ..., "unsure_numbers": [...]}. The unsure numbers are part of the text, and the
    app asks the user to compare them with the photo.
    """
    if not isinstance(image, Image.Image):
        image = Image.open(image)
    photo, words = read_page(image)
    unsure = check_all_numbers(photo, words)
    text = correct_districts(postprocess_text(join_words(words)))
    return {"text": text.strip(), "unsure_numbers": unsure}
