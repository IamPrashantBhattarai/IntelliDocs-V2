"""How numbers are checked after OCR. Tesseract is replaced, so these tests show only the rules."""
import pytest
from PIL import Image

import textExtractionFromImgModel as ocr


def word(text, confidence=90, left=100):
    return {"text": text, "confidence": confidence, "line": (1, 1, 1), "box": (left, 50, 60, 30)}


@pytest.fixture
def tesseract(monkeypatch):
    """tesseract(alone, line) sets what Tesseract reads in a cut-out number and in a whole line."""

    def set_readings(alone, line="", confidence=96):
        def read_words(photo, languages, page_mode, only=""):
            is_line = photo.width > 150
            return [{**word(line if is_line else alone, confidence), "box": (100, 5, 60, 30)}]

        monkeypatch.setattr(ocr, "read_words", read_words)

    return set_readings


def check(*texts):
    words = [word("Label:", left=0), *(word(t, left=100 + 120 * i) for i, t in enumerate(texts))]
    unsure = ocr.check_all_numbers(Image.new("L", (900, 200), 255), words)
    return [w["text"] for w in words[1:]], unsure


@pytest.mark.parametrize(
    "page, alone, confidence, text, unsure",
    [
        ("1986", "1986", 96, "1986", []),
        ("4986", "1986", 96, "1986", []),  # a 1 that was read as 4
        ("4986.", "1986", 96, "1986.", []),
        ("4986", "1986", 60, "4986", ["4986"]),  # not sure enough to replace it
        ("44", "1", 96, "44", ["44"]),  # another length
        ("1", "4", 96, "1", ["1"]),  # one digit alone is never replaced
    ],
)
def test_short_english_number(tesseract, page, alone, confidence, text, unsure):
    tesseract(alone, confidence=confidence)
    assert check(page) == ([text], unsure)


@pytest.mark.parametrize(
    "page, line, alone, confidence, unsure",
    [
        ("३०", "३०", "३०", 96, []),
        ("२०", "३०", "२०", 96, ["२०"]),  # the line says something else
        ("२०", "२०", "३०", 96, ["२०"]),  # the number alone does, and it is very sure
        ("१०", "१०", "२०", 90, []),  # not sure enough
    ],
)
def test_short_nepali_number_is_never_replaced(tesseract, page, line, alone, confidence, unsure):
    tesseract(alone, line, confidence)
    assert check(page) == ([page], unsure)


@pytest.mark.parametrize("text", ["1,500.00", "12,34,567.50", "1,250", "+977-9800000000", "PA1234567", "1500.00/-", "BA-12-CHA-1234"])
def test_marks_and_letters_in_a_number_are_kept(tesseract, text):
    tesseract(text)
    assert check(text) == ([text], [])
    tesseract("999")
    assert check(text) == ([text], [text])


@pytest.mark.parametrize(
    "page, alone",
    [
        ("00-08-77-S1531", "00-08-77-51531"),
        ("२०५२|०५/२४", "२०५२/०५/२४"),
        ("00~41-69-12947", "00-41-69-12947"),
        ("(0-34-71-36443", "00-34-71-36443"),
    ],
)
def test_one_wrong_character_in_a_card_number_is_repaired(tesseract, page, alone):
    tesseract(alone)
    assert check(page) == ([alone], [])


@pytest.mark.parametrize("text", ["A4", "2nd", "MP3"])
def test_words_with_a_digit_are_not_numbers(tesseract, text):
    tesseract("4")
    assert check(text) == ([text], [])
