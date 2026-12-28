import pytest

from districtNames import ALSO_CORRECT, NAMES, correct_districts


@pytest.mark.parametrize(
    "read, expected",
    [
        ("Birth Place: District: Rojpa Municipality: Milan", "Birth Place: District: Rolpa Municipality: Milan"),
        ("District: palpa Ward No.: 6", "District: Palpa Ward No.: 6"),
        ("DISTRICT: RUPANDEH1, WARD 3", "DISTRICT: RUPANDEHI, WARD 3"),
        ("District: Rukum Eas Municipality: Milan", "District: Rukum East Municipality: Milan"),
        ("जन्म स्थान: जिल्ला: डडेल्घुरा न.पा.: सूर्योदय", "जन्म स्थान: जिल्ला: डडेल्धुरा न.पा.: सूर्योदय"),
        ("जिल्लाः स्याङजा\nनाम थर: राम", "जिल्लाः स्याङ्जा\nनाम थर: राम"),
        ("जिल्ला प्रशासन कार्यालय, घनुषा", "जिल्ला प्रशासन कार्यालय, धनुषा"),
    ],
)
def test_small_mistakes_are_fixed(read, expected):
    assert correct_districts(read) == expected


@pytest.mark.parametrize(
    "text",
    [
        "जिल्ला प्रशासन कार्यालय, सोल्पा",  # one letter from both रोल्पा and डोल्पा
        "District: ३0194 Municipality: Milan",  # nothing like any name
        "Full Name: Dan Rojpa",  # not after a label
        "District: Municipality: Milan",
        "",
    ],
)
def test_unclear_text_is_left_alone(text):
    assert correct_districts(text) == text


@pytest.mark.parametrize("name", [*NAMES, *sorted(ALSO_CORRECT)])
def test_correct_names_never_change(name):
    for text in (f"District: {name} Ward No.: 5", f"जिल्ला: {name}, वडा नं.: ५", f"DISTRICT: {name.upper()}"):
        assert correct_districts(text) == text
