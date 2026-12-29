"""Rules for the engine and chassis number of a vehicle, which mix English letters and digits.

This file only works with text. textExtractionFromImgModel.py reads the photo.
Every rule was measured on fake bluebooks, see "Fake vehicle bluebooks" in research/README.md.
"""
import re
from collections import Counter

ENGINE = re.compile(r"^(इ.?न्?जिन|engine)", re.IGNORECASE)
CHASSIS = re.compile(r"^(च्या.?सिस|chassis)", re.IGNORECASE)
NUMBER_LABEL = re.compile(r"^(नं|न|नम्बर|no|number)[.:;]*$", re.IGNORECASE)
CHASSIS_LENGTH = 17
MIN_LENGTH = 6
LOOK_LIKE_DIGITS = "OS"  # often a misread 0 or 5


def find_code(line):
    """Find "इन्जिन नं.: 45VB8H262386" in the words of one line.

    Returns (kind, start, end), where line[start:end] is the number, or None. The number can be cut
    into several words. It ends at the next label, which is the next word with a colon.
    """
    for i in range(len(line) - 2):
        kind = "engine" if ENGINE.match(line[i]) else "chassis" if CHASSIS.match(line[i]) else None
        if kind and NUMBER_LABEL.match(line[i + 1]):  # not "इन्जिन क्षमता (CC): 149"
            start = end = i + 2
            while end < len(line) and not line[end].endswith(":"):
                end += 1
            if end < len(line):
                end = max(start, end - 1)  # a label such as "दर्ता मिति:" has two words
            return (kind, start, end) if end > start else None
    return None


def choose_code(kind, readings):
    """Choose between readings of the same number, given as [{"text", "confidence"}].

    Returns (text, True if the user should check it), or None if nothing looks like such a number.
    """
    readings = [{**r, "text": use_chassis_rule(kind, r["text"])} for r in readings]
    readings = [r for r in readings if len(r["text"]) >= MIN_LENGTH and re.search(r"\d", r["text"])]
    if not readings:
        return None
    votes = Counter(r["text"] for r in readings)
    best = max(readings, key=lambda r: (votes[r["text"]], r["confidence"]))["text"]
    return best, votes[best] < 2 or any(letter in best for letter in LOOK_LIKE_DIGITS)


def use_chassis_rule(kind, text):
    """Chassis numbers with 17 characters never have I, O and Q (ISO 3779), so these are 1 and 0."""
    if kind == "chassis" and len(text) == CHASSIS_LENGTH:
        return text.translate(str.maketrans("IOQ", "100"))
    return text
