"""Make fake Nepali vehicle bluebooks (सवारी दर्ता प्रमाणपत्र) with known text, to measure OCR.

    python ocr/make_bluebooks.py             # 50 vehicles -> data/ocr_bluebooks/

Every bluebook is invented and cannot pass as real: it says नमुना / SPECIMEN, has no emblem and no
government name, its number plate has lot ०० and its chassis number starts with 000, which are not
used, and the companies do not exist. The amounts are invented too, they are not real tax rates.

The fields are the ones that public guides name. We found no official blank form, so the layout is
our own and must still be compared with a real bluebook.

Two pages per vehicle:
  vehicle   owner, number plate, engine and chassis number: Nepali labels, Nepali and English values
  renewal   the table of yearly tax payments: dates, receipt numbers and amounts

The photos and cards.jsonl have the same form as those of make_cards.py.
"""
import random

from draw import choose_look, read_arguments, save_photos
from make_cards import STYLE, card_html, make_address, make_name, nepali_digits

ZONES = ["मे", "को", "स", "ज", "बा", "ना", "ग", "लु", "ध", "रा", "भे", "क", "से", "म"]
# Kind of vehicle: letter on the number plate, engine sizes (cc), seats, first year's tax
KINDS = {
    "मोटरसाइकल": ("प", [109, 124, 149, 199, 249, 349], [2], 3000),
    "स्कुटर": ("प", [102, 109, 124, 149], [2], 3000),
    "कार": ("च", [796, 998, 1197, 1497, 1998], [4, 5], 23500),
    "जिप": ("च", [1493, 1956, 2179, 2776], [5, 7], 31750),
}
COMPANIES = ["HIMAL MOTORS", "EVEREST AUTO", "SAGAR WHEELS", "KOSHI MOTOR CO", "ANNAPURNA AUTO"]
COLOURS = ["कालो", "रातो", "सेतो", "नीलो", "खैरो", "हरियो"]
LETTERS = "ABCDEFGHJKLMNPRSTUVWXYZ"  # chassis numbers have no I, O and Q
YEARS = 5  # rows in the renewal table

# ---- 1. invented vehicles -------------------------------------------------------------------


def make_code(rng, pattern):
    """A = any letter, 0 = any digit: "AA00" -> "KT38"."""
    return "".join(rng.choice(LETTERS if c == "A" else "0123456789") for c in pattern)


def add_days(date, days):
    """Add days to a Nepali (year, month, day). Months count as 30 days, which is close enough here."""
    year, month, day = date
    total = year * 360 + (month - 1) * 30 + day - 1 + days
    return (total // 360, total % 360 // 30 + 1, total % 30 + 1)


def tax_year(date):
    """The tax year (आर्थिक वर्ष) starts with month 4: 2080/03/30 is in 2079/80."""
    start = date[0] if date[1] >= 4 else date[0] - 1
    return f"{start}/{(start + 1) % 100:02d}"


def make_renewals(rng, registered, first_tax):
    """One payment per tax year, a little before or after the day it was due."""
    renewals = []
    for i in range(1, YEARS + 1):
        due = (registered[0] + i, *registered[1:])
        dates = [add_days(due, days) for days in range(-20, 81)]
        paid = rng.choice([date for date in dates if tax_year(date) == tax_year(due)])
        renewals.append({
            "tax_year": tax_year(due),
            "paid": paid,
            "expiry": (due[0] + 1, *due[1:]),
            "receipt": str(rng.randint(100000, 999999)),
            "amount": first_tax + 250 * i * rng.randint(0, 3),
        })
    return renewals


def make_vehicle(rng):
    kind = rng.choice(list(KINDS))
    letter, sizes, seats, tax = KINDS[kind]
    registered = (rng.randint(2066, 2076), rng.randint(1, 12), rng.randint(1, 30))
    return {
        "kind": kind,
        "number": f"{rng.choice(ZONES)} ०० {letter} {nepali_digits(rng.randint(1000, 9999))}",
        "registered": registered,
        "owner": make_name(rng, rng.choice(["male", "female"])),
        "home": make_address(rng),
        "company": rng.choice(COMPANIES),
        "model": make_code(rng, rng.choice(["AA-000", "A00", "AA 00"])),
        "made": registered[0] - 57 - rng.randint(0, 1),
        "engine": make_code(rng, rng.choice(["AA00A0000000", "A00AA00000", "00AA0A000000"])),
        "chassis": "000" + make_code(rng, "AA00A0AA000000"),
        "size": rng.choice(sizes),
        "seats": rng.choice(seats),
        "colour": rng.choice(COLOURS),
        "renewals": make_renewals(rng, registered, tax),
    }


# ---- 2. the text on each page ---------------------------------------------------------------
# A row is a list of (text, field), as in make_cards.py.


def nepali_date(date):
    return nepali_digits("{}/{:02d}/{:02d}".format(*date))


def vehicle_rows(v):
    home = v["home"]
    return {
        "head": [
            [("नमुना - परीक्षणका लागि मात्र - SPECIMEN", None)],
            [("सवारी दर्ता प्रमाणपत्र (नमुना)", None)],
        ],
        "body": [
            [("दर्ता नं.:", None), (v["number"], "number"), ("दर्ता मिति:", None), (nepali_date(v["registered"]), "registered")],
            [("सवारी धनीको नाम:", None), (v["owner"][1], "name")],
            [("ठेगाना:", None), ("जिल्ला:", None), (home["district"][1], "home_district"), ("न.पा.:", None),
             (home["town"][1], "home_town"), ("वडा नं.:", None), (nepali_digits(home["ward"]), "home_ward")],
            [("सवारीको किसिम:", None), (v["kind"], "kind"), ("रङ:", None), (v["colour"], "colour")],
            [("बनाउने कम्पनी:", None), (v["company"], "company"), ("मोडेल:", None), (v["model"], "model")],
            [("इन्जिन नं.:", None), (v["engine"], "engine")],
            [("च्यासिस नं.:", None), (v["chassis"], "chassis")],
            [("निर्माण वर्ष:", None), (str(v["made"]), "made"), ("इन्जिन क्षमता (CC):", None), (str(v["size"]), "size"),
             ("सिट:", None), (str(v["seats"]), "seats"), ("इन्धन:", None), ("पेट्रोल", None)],
        ],
    }


def renewal_rows(v):
    table = [[(title, None) for title in ("आर्थिक वर्ष", "कर तिरेको मिति", "म्याद सकिने मिति", "रसिद नं.", "रकम (रु.)")]]
    for i, r in enumerate(v["renewals"], start=1):
        table.append([
            (nepali_digits(r["tax_year"]), f"tax_year_{i}"), (nepali_date(r["paid"]), f"paid_{i}"),
            (nepali_date(r["expiry"]), f"expiry_{i}"), (nepali_digits(r["receipt"]), f"receipt_{i}"),
            (nepali_digits(f"{r['amount']:,}.00"), f"amount_{i}"),
        ])
    return {
        "head": [[("नमुना - परीक्षणका लागि मात्र - SPECIMEN", None)], [("सवारी कर तथा नवीकरण विवरण (नमुना)", None)]],
        "body": [[("दर्ता नं.:", None), (v["number"], "number")], *table],
    }


# ---- 3. the look of a page ------------------------------------------------------------------

BLUEBOOK_STYLE = STYLE + """
.vehicle, .renewal { background: repeating-linear-gradient(35deg, #dfe8ef 0 9px, #d8e2eb 9px 18px) }
.vehicle .head, .renewal .head { color: #1f3b63 }
.renewal .row:nth-child(n+2) { display: grid; grid-template-columns: 170px 240px 250px 190px 220px; min-height: 76px; align-items: center }
.renewal .body .row:nth-child(n+2) { border-bottom: 2px solid #7d8ea3 }
.renewal .head .row { display: flex; min-height: 48px }
"""


def main():
    args = read_arguments(__doc__.splitlines()[0], "ocr_bluebooks", count=50)
    pages = []
    for n in range(args.count):
        rng = random.Random(f"bluebook-{args.seed}-{n}")
        vehicle = make_vehicle(rng)
        look = choose_look(n, rng)
        for side, rows in (("vehicle", vehicle_rows(vehicle)), ("renewal", renewal_rows(vehicle))):
            page_id = f"b{n:03d}_{side}"
            look = {**look, "id": page_id}
            pages.append({"id": page_id, "side": side, "rows": rows, "look": look, "html": card_html(side, rows, look),
                          "split": "dev" if n % 2 == 0 else "test"})
    save_photos(args, pages, BLUEBOOK_STYLE)


if __name__ == "__main__":
    main()
