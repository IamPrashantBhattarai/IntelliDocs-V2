"""Make fake Nepali citizenship cards with known text, to measure OCR.

    python ocr/make_cards.py                 # 50 people -> data/ocr_cards/

Every card is invented and cannot pass as real: it says नमुना / SPECIMEN, has no emblem, no
government name and no photo, and its number starts with district code 00, which does not exist.

How it works:
  1. make_person()  invents one person
  2. front_rows(), back_rows()  decide the text on each side, row by row
  3. card_html()    puts the text on a card
  4. draw.py        draws the cards and turns each one into "phone photos": tilt, blur, glare, dark, stamp, mixed

Output: images/<card>_<effect>.jpg and cards.jsonl, one line per image with the exact text and
the four corners of every field. People are split into dev (for improving the OCR) and test (only
for final numbers), so no person is in both.
"""
import html
import random
import sys
from pathlib import Path

from draw import HEIGHT, WIDTH, choose_look, read_arguments, save_photos

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from districtNames import DISTRICTS  # noqa: E402

# ---- 1. invented people ------------------------------------------------------------------

MALE = {"Ram": "राम", "Hari": "हरि", "Bikash": "विकास", "Suresh": "सुरेश", "Dipak": "दीपक", "Ganesh": "गणेश",
        "Krishna": "कृष्ण", "Prakash": "प्रकाश", "Rajendra": "राजेन्द्र", "Santosh": "सन्तोष",
        "Mahesh": "महेश", "Narayan": "नारायण", "Kiran": "किरण", "Arjun": "अर्जुन"}
FEMALE = {"Sita": "सीता", "Gita": "गीता", "Laxmi": "लक्ष्मी", "Sarita": "सरिता", "Sunita": "सुनिता", "Maya": "माया",
          "Radha": "राधा", "Kamala": "कमला", "Anita": "अनिता", "Parbati": "पार्वती", "Bimala": "विमला",
          "Durga": "दुर्गा", "Saraswati": "सरस्वती", "Mina": "मीना"}
MIDDLE = {"male": {"Bahadur": "बहादुर", "Prasad": "प्रसाद", "Kumar": "कुमार", "": ""},
          "female": {"Kumari": "कुमारी", "Devi": "देवी", "": ""}}
SURNAMES = {"Thapa": "थापा", "Shrestha": "श्रेष्ठ", "Gurung": "गुरुङ", "Tamang": "तामाङ", "Rai": "राई", "Magar": "मगर",
            "Karki": "कार्की", "Adhikari": "अधिकारी", "Poudel": "पौडेल", "Yadav": "यादव", "Chaudhary": "चौधरी",
            "Khadka": "खड्का", "Bishwakarma": "विश्वकर्मा", "Joshi": "जोशी", "Limbu": "लिम्बू", "Sherpa": "शेर्पा"}
TOWNS = {"Shanti": "शान्ति", "Suryodaya": "सूर्योदय", "Himal": "हिमाल", "Janajyoti": "जनज्योति", "Sagarmatha": "सगरमाथा",
         "Phulbari": "फूलबारी", "Milan": "मिलन", "Triveni": "त्रिवेणी"}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def nepali_digits(text):
    return str(text).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def make_name(rng, sex, surname=None):
    """Return (English name, Nepali name)."""
    first = rng.choice(list((MALE if sex == "male" else FEMALE).items()))
    middle = rng.choice(list(MIDDLE[sex].items()))
    last = surname or rng.choice(list(SURNAMES.items()))
    return tuple(" ".join(part[i] for part in (first, middle, last) if part[i]) for i in (0, 1))


def make_address(rng):
    return {"district": rng.choice(list(DISTRICTS.items())), "town": rng.choice(list(TOWNS.items())), "ward": rng.randint(1, 19)}


def make_person(rng):
    sex = rng.choice(["male", "female"])
    surname = rng.choice(list(SURNAMES.items()))
    ad_year, ad_month, ad_day = rng.randint(1955, 2005), rng.randint(1, 12), rng.randint(1, 28)
    # The Nepali calendar is about 56 years, 8 months and 17 days ahead. Close enough for fake
    # cards, but do not use these pairs to test date conversion.
    bs_day = ad_day + 17
    bs_month = ad_month + 8 + (bs_day > 30)
    bs_year = ad_year + 56 + (bs_month > 12)
    bs = (bs_year, (bs_month - 1) % 12 + 1, (bs_day - 1) % 30 + 1)
    issue_year = bs_year + rng.randint(16, 20)
    return {
        "sex": sex,
        "name": make_name(rng, sex, surname),
        "father": make_name(rng, "male", surname),
        "mother": make_name(rng, "female", surname),
        "spouse": make_name(rng, "female" if sex == "male" else "male") if rng.random() < 0.4 else None,
        "officer": make_name(rng, rng.choice(["male", "female"])),
        "birth": make_address(rng),
        "home": make_address(rng),
        "born_ad": (ad_year, ad_month, ad_day),
        "born_bs": bs,
        "issued_bs": (issue_year, rng.randint(1, 12), rng.randint(1, 30)),
        "kind": rng.choice(["वंशज", "जन्म", "अंगीकृत"]),
        "number": f"00-{rng.randint(1, 99):02d}-{issue_year % 100:02d}-{rng.randint(0, 99999):05d}",
    }


# ---- 2. the text on each side -------------------------------------------------------------
# A row is a list of (text, field). field is None for printed labels.


def front_rows(p):
    def address(label, place, key):
        return [(label, None), ("जिल्ला:", None), (place["district"][1], f"{key}_district"), ("न.पा.:", None),
                (place["town"][1], f"{key}_town"), ("वडा नं.:", None), (nepali_digits(place["ward"]), f"{key}_ward")]

    year, month, day = p["born_bs"]
    kind = [("ना.कि.:", None), ("वंशज", None)]
    return {
        "head": [
            [("नमुना कार्ड - परीक्षणका लागि मात्र - SPECIMEN", None)],
            [("जिल्ला प्रशासन कार्यालय,", None), (p["home"]["district"][1], "office")],
            [("नागरिकताको प्रमाणपत्र (नमुना)", None)],
        ],
        "body": [
            [("ना.प्र.नं.:", None), (nepali_digits(p["number"]), "number")],
            [("नाम थर:", None), (p["name"][1], "name"), ("लिङ्ग:", None), ("पुरुष" if p["sex"] == "male" else "महिला", "sex")],
            address("जन्म स्थान:", p["birth"], "birth"),
            address("स्थायी बासस्थान:", p["home"], "home"),
            [("जन्म मिति: साल:", None), (nepali_digits(year), "birth_year"), ("महिना:", None),
             (nepali_digits(f"{month:02d}"), "birth_month"), ("गते:", None), (nepali_digits(f"{day:02d}"), "birth_day")],
            [("बाबुको नाम थर:", None), (p["father"][1], "father"), *kind],
            [("आमाको नाम थर:", None), (p["mother"][1], "mother"), *kind],
            [("पति/पत्नीको नाम थर:", None)] + ([(p["spouse"][1], "spouse")] if p["spouse"] else []),
        ],
    }


def back_rows(p):
    def address(label, place, key):
        return [(label, None), ("District:", None), (place["district"][0], f"{key}_district"), ("Municipality:", None),
                (place["town"][0], f"{key}_town"), ("Ward No.:", None), (str(place["ward"]), f"{key}_ward")]

    year, month, day = p["born_ad"]
    return {
        "head": [[("SPECIMEN CARD - FOR TESTING ONLY - नमुना", None)]],
        "body": [
            [("Citizenship Certificate No.:", None), (p["number"], "number"), ("Sex:", None), (p["sex"].title(), "sex")],
            [("Full Name:", None), (p["name"][0].upper(), "name")],
            [("Date of Birth (AD): Year:", None), (str(year), "birth_year"), ("Month:", None), (MONTHS[month - 1], "birth_month"),
             ("Day:", None), (f"{day:02d}", "birth_day")],
            address("Birth Place:", p["birth"], "birth"),
            address("Permanent Address:", p["home"], "home"),
            [("नागरिकताको किसिम:", None), (p["kind"], "kind")],
            [("प्रमाणपत्र दिने अधिकारीको नाम थर:", None), (p["officer"][1], "officer")],
            [("दर्जा:", None), ("प्रशासकीय अधिकृत", None), ("मिति:", None),
             (nepali_digits("{}/{:02d}/{:02d}".format(*p["issued_bs"])), "issue_date")],
        ],
    }


# ---- 3. the look of a card -------------------------------------------------------------------

STYLE = f"""
* {{ box-sizing: border-box; margin: 0 }}
.card {{ position: relative; width: {WIDTH}px; height: {HEIGHT}px; padding: 34px 44px; overflow: hidden; color: #26231d }}
.front {{ background: repeating-linear-gradient(35deg, #efe9d6 0 9px, #ece5cf 9px 18px) }}
.back {{ background: repeating-linear-gradient(-35deg, #e9ecdf 0 9px, #e4e8d8 9px 18px) }}
.mark {{ position: absolute; left: 190px; top: 330px; font: 700 170px Arial; color: #8a2b2b; opacity: .07; transform: rotate(-18deg) }}
.head {{ text-align: center; color: #8a2b2b; font-size: 29px; font-weight: 600; margin-bottom: 14px }}
.row {{ display: flex; flex-wrap: nowrap; white-space: nowrap; gap: 12px; align-items: baseline; min-height: 62px; font-size: 25px }}
.head .row {{ justify-content: center; min-height: 48px; font-size: inherit }}
.value {{ color: #1c2340; font-size: 27px }}
.front .body {{ margin-left: 210px }}
.front .body .row:first-child {{ margin-left: -210px }}
.photo {{ position: absolute; left: 44px; top: 270px; width: 180px; height: 220px; border: 2px solid #8b8573; background: #d5d2c4 }}
.photo:before {{ content: ""; position: absolute; left: 58px; top: 38px; width: 60px; height: 66px; border-radius: 50%; background: #a9a594 }}
.photo:after {{ content: ""; position: absolute; left: 28px; top: 118px; width: 120px; height: 98px; border-radius: 60px 60px 0 0; background: #a9a594 }}
"""


def card_html(side, rows, look):
    def build_row(row):
        cells = []
        for text, field in row:
            data = f' class="value" data-field="{field}"' if field else ""
            cells.append(f"<span{data}>{html.escape(text)}</span>")
        return f'<div class="row">{"".join(cells)}</div>'

    # Real cards are printed in two steps, so the values often sit a little too high or low.
    shift = f'<style>.{look["id"]} .value {{ position: relative; top: {look["shift"]}px }}</style>'
    head, body = ("".join(map(build_row, rows[part])) for part in ("head", "body"))
    photo = '<div class="photo"></div>' if side == "front" else ""
    return (f'{shift}<div class="card {side} {look["id"]}" style="font-family: \'{look["font"]}\'"><div class="mark">SPECIMEN</div>'
            f'<div class="head">{head}</div><div class="body">{body}</div>{photo}</div>')


def main():
    args = read_arguments(__doc__.splitlines()[0], "ocr_cards", count=50)
    cards = []
    for n in range(args.count):
        rng = random.Random(f"{args.seed}-{n}")
        person = make_person(rng)
        look = choose_look(n, rng)
        for side, rows in (("front", front_rows(person)), ("back", back_rows(person))):
            card_id = f"p{n:03d}_{side}"
            look = {**look, "id": card_id}
            cards.append({"id": card_id, "side": side, "rows": rows, "look": look, "html": card_html(side, rows, look),
                          "split": "dev" if n % 2 == 0 else "test"})
    save_photos(args, cards, STYLE)


if __name__ == "__main__":
    main()
