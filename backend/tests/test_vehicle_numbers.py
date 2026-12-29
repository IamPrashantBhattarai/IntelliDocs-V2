import pytest
from PIL import Image

import textExtractionFromImgModel as ocr
from vehicleNumbers import choose_code, find_code


def readings(*texts):
    return [{"text": t, "confidence": 90 - i} for i, t in enumerate(texts)]


@pytest.mark.parametrize(
    "line, expected",
    [
        ("इन्जिन नं.: 45VB8H262386", ("engine", ["45VB8H262386"])),
        ("च्यासिस नं.. OOOXP16H2WN487605", ("chassis", ["OOOXP16H2WN487605"])),
        ("Engine No.: D29 SW05984", ("engine", ["D29", "SW05984"])),
        ("इन्जिन नं.: 45VB8H262386 च्यासिस नं.: 000XP", ("engine", ["45VB8H262386"])),
        ("निर्माण वर्ष: 2014 इन्जिन क्षमता (CC): 102", None),
        ("इन्जिन नं.:", None),
        ("वडा नं.: ५ इन्धन: पेट्रोल", None),
    ],
)
def test_find_code(line, expected):
    words = line.split()
    found = find_code(words)
    assert (found and (found[0], words[found[1]:found[2]])) == expected


@pytest.mark.parametrize(
    "kind, texts, expected",
    [
        ("engine", ["D29W05984", "D29W05984", "029W05984"], ("D29W05984", False)),
        ("engine", ["D29W05984", "029W05984", "D29W0598"], ("D29W05984", True)),  # all different
        ("engine", ["V08NY72922", "VO8NY72922", "VO8NY72922"], ("VO8NY72922", True)),  # O may be 0
        ("chassis", ["OOOXP16H2WN487605", "QOOXPI6H2WN487605", ""], ("000XP16H2WN487605", False)),
        ("chassis", ["OOOXP16H2W", "OOOXP16H2W", ""], ("OOOXP16H2W", True)),  # too short for the rule
        ("engine", ["", "AB", "WXYZABC"], None),
    ],
)
def test_choose_code(kind, texts, expected):
    assert choose_code(kind, readings(*texts)) == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        ("२३,५००,००", "२३,५००.००"),
        ("12,34,567,50", "12,34,567.50"),
        ("1,500.00", "1,500.00"),
        ("12,34,567", "12,34,567"),
        ("1,500", "1,500"),
        ("123.456.78", "123.456.78"),  # no comma, so perhaps not an amount
        ("२०७०|०८|०६", "२०७०/०८/०६"),
        ("2026-12-28", "2026-12-28"),
    ],
)
def test_fix_marks(text, expected):
    assert ocr.fix_marks(text) == expected


def test_code_that_was_cut_into_words_becomes_one_word(monkeypatch):
    words = [{"text": t, "confidence": 80, "line": (1, 1, 1), "box": (i * 100, 50, 80, 30)}
             for i, t in enumerate(["इन्जिन", "नं.:", "0295//", "05984"])]
    monkeypatch.setattr(ocr, "read_words", lambda photo, languages, page_mode, only="": [
        {"text": "D29W05984", "confidence": 90, "line": (1, 1, 1), "box": (0, 0, 80, 30)}])
    assert ocr.check_all_numbers(Image.new("L", (900, 200), 255), words) == []
    assert ocr.join_words(words) == "इन्जिन नं.: D29W05984"
