"""Make fake Nepali citizenship cards with known text, to measure OCR.

    python ocr/make_cards.py                 # 50 people -> data/ocr_cards/

Every card is invented and cannot pass as real: it says नमुना / SPECIMEN, has no emblem, no
government name and no photo, and its number starts with district code 00, which does not exist.

How it works:
  1. make_person()  invents one person
  2. front_rows(), back_rows()  decide the text on each side, row by row
  3. draw_cards()   Chrome draws the cards, because it joins Nepali letters correctly
  4. PHOTO_EFFECTS  turn each clean card into a "phone photo": tilt, blur, glare, dark, stamp, mixed

Output: images/<card>_<effect>.jpg and cards.jsonl, one line per image with the exact text and
the four corners of every field. People are split into dev (for improving the OCR) and test (only
for final numbers), so no person is in both.
"""
import argparse
import html
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
from districtNames import DISTRICTS  # noqa: E402

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DEFAULT_OUT = Path(__file__).resolve().parents[1] / "data" / "ocr_cards"
WIDTH, HEIGHT, SCALE = 1280, 800, 1.5  # card size in CSS pixels, and image pixels per CSS pixel
CARDS_PER_PAGE = 5  # Chrome cannot take very tall screenshots
FONTS = ["Devanagari Sangam MN", "ITF Devanagari", "Kohinoor Devanagari", "Devanagari MT"]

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


# ---- 3. drawing with Chrome ------------------------------------------------------------------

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
# Writes the position of every field into the page, so Python can read it with --dump-dom.
SCRIPT = """
document.fonts.ready.then(() => {
  const boxes = [...document.querySelectorAll('.card')].map(card => {
    const c = card.getBoundingClientRect();
    return [...card.querySelectorAll('[data-field]')].map(e => {
      const r = e.getBoundingClientRect();
      return [e.dataset.field, r.left - c.left, r.top - c.top, r.right - c.left, r.bottom - c.top];
    });
  });
  const out = document.createElement('pre'); out.id = 'boxes'; out.hidden = true;
  out.textContent = JSON.stringify(boxes); document.body.append(out);
});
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


def run_chrome(chrome, page, *options):
    with tempfile.TemporaryDirectory() as profile:
        command = [chrome, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run", f"--user-data-dir={profile}",
                   f"--window-size={WIDTH},{HEIGHT * CARDS_PER_PAGE}", f"--force-device-scale-factor={SCALE}",
                   *options, page.as_uri()]
        return subprocess.run(command, check=True, capture_output=True, text=True, timeout=90).stdout


def draw_cards(chrome, cards):
    """Yield (card, clean image, field corners) for every card."""
    with tempfile.TemporaryDirectory() as folder:
        for start in range(0, len(cards), CARDS_PER_PAGE):
            batch = cards[start:start + CARDS_PER_PAGE]
            page, picture = Path(folder) / "page.html", Path(folder) / "page.png"
            body = "".join(card_html(c["side"], c["rows"], c["look"]) for c in batch)
            page.write_text(f"<!DOCTYPE html><meta charset=utf-8><style>{STYLE}</style><body>{body}<script>{SCRIPT}</script>", encoding="utf-8")
            run_chrome(chrome, page, f"--screenshot={picture}")
            dom = run_chrome(chrome, page, "--dump-dom", "--virtual-time-budget=2000")
            all_boxes = json.loads(html.unescape(re.search(r'<pre id="boxes"[^>]*>(.*?)</pre>', dom, re.S).group(1)))
            sheet = Image.open(picture).convert("RGB")
            w, h = round(WIDTH * SCALE), round(HEIGHT * SCALE)
            for i, (card, boxes) in enumerate(zip(batch, all_boxes, strict=True)):
                corners = {}
                for field, left, top, right, bottom in boxes:
                    if right > WIDTH or bottom > HEIGHT:
                        raise ValueError(f"{card['id']}: {field} does not fit on the card")
                    corners[field] = [[x * SCALE, y * SCALE] for x, y in ((left, top), (right, top), (right, bottom), (left, bottom))]
                yield card, sheet.crop((0, i * h, w, (i + 1) * h)), corners


# ---- 4. phone photo effects ---------------------------------------------------------------------
# Each effect takes (image, corners, random) and returns (image, corners). Only tilt moves the text.


def clean(image, corners, rng):
    return image, corners


def tilt(image, corners, rng):
    """The card lies crooked on a desk and is photographed at an angle."""
    w, h = image.size
    margin = 0.09
    out_w, out_h = round(w * (1 + 2 * margin)), round(h * (1 + 2 * margin))
    angle = np.radians(rng.choice([-1, 1]) * rng.uniform(2, 6))
    source = np.array([[0, 0], [w, 0], [w, h], [0, h]], float)
    turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
    target = (source - [w / 2, h / 2]) @ turn.T * 0.97 + [out_w / 2, out_h / 2]
    target += np.array([[rng.uniform(-0.025, 0.025) * w, rng.uniform(-0.025, 0.025) * h] for _ in range(4)])
    # PIL needs the transform from the new image back to the old one.
    back, forward = _perspective(target, source), _perspective(source, target)
    desk = Image.new("RGB", (out_w, out_h), rng.choice(["#6d5a46", "#4d5358", "#8c8479"]))
    moved = image.transform((out_w, out_h), Image.Transform.PERSPECTIVE, back, Image.Resampling.BICUBIC)
    mask = Image.new("L", image.size, 255).transform((out_w, out_h), Image.Transform.PERSPECTIVE, back)
    desk.paste(moved, mask=mask)
    a, b, c, d, e, f, g, k = forward
    corners = {field: [[(a * x + b * y + c) / (g * x + k * y + 1), (d * x + e * y + f) / (g * x + k * y + 1)] for x, y in quad]
               for field, quad in corners.items()}
    return desk, corners


def _perspective(source, target):
    """The 8 numbers that move the 4 source points to the 4 target points."""
    rows, values = [], []
    for (x, y), (u, v) in zip(source, target):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
        values += [u, v]
    return np.linalg.solve(np.array(rows, float), np.array(values, float))


def blur(image, corners, rng):
    return image.filter(ImageFilter.GaussianBlur(rng.uniform(1.6, 2.8))), corners


def glare(image, corners, rng):
    """Light reflecting on the plastic cover."""
    w, h = image.size
    light = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(light)
    for _ in range(rng.randint(1, 2)):
        x, y, rx, ry = rng.uniform(0.3, 0.9) * w, rng.uniform(0.25, 0.85) * h, rng.uniform(0.10, 0.2) * w, rng.uniform(0.05, 0.12) * h
        draw.ellipse((x - rx, y - ry, x + rx, y + ry), fill=rng.randint(215, 245))
    light = light.filter(ImageFilter.GaussianBlur(45))
    return Image.composite(Image.new("RGB", image.size, "white"), image, light), corners


def dark(image, corners, rng):
    """Poor light with a shadow from one side, and camera noise."""
    w, h = image.size
    x, y = np.meshgrid(np.linspace(-1, 1, w), np.linspace(-1, 1, h))
    angle = rng.uniform(0, 2 * np.pi)
    light = 0.5 + rng.uniform(0.2, 0.3) * (x * np.cos(angle) + y * np.sin(angle))
    noise = np.random.default_rng(rng.getrandbits(32)).normal(0, 7, (h, w, 1))
    pixels = np.asarray(image, float) * light[..., None] + noise
    return Image.fromarray(pixels.clip(0, 255).astype("uint8")), corners


def stamp(image, corners, rng):
    """A round office stamp printed over a field."""
    size = 330
    ink = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(ink)
    draw.ellipse((8, 8, size - 8, size - 8), outline=200, width=8)
    draw.ellipse((62, 62, size - 62, size - 62), outline=200, width=5)
    font = ImageFont.load_default(38)
    draw.text((size / 2, size / 2), "SPECIMEN", fill=200, font=font, anchor="mm")
    for i in range(24):  # marks around the edge, in place of the office name
        a = i * np.pi / 12
        cx, cy = size / 2 + 128 * np.cos(a), size / 2 + 128 * np.sin(a)
        draw.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), fill=200)
    ink = ink.rotate(rng.uniform(-40, 40), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(0.8))
    quad = corners[rng.choice(["number", "name"])]
    x, y = np.mean(quad, axis=0)
    left, top = round(x - size / 2 + rng.uniform(-60, 60)), round(y - size / 2 + rng.uniform(-40, 40))
    full = Image.new("L", image.size, 0)
    full.paste(ink, (left, top))
    # Stamp ink is see-through: it colours the paper, and dark printed text stays dark under it.
    colour = Image.new("RGB", image.size, rng.choice(["#4b3a9b", "#2f4fa3", "#8b2f6f"]))
    inked = ImageChops.multiply(image, colour)
    return Image.composite(inked, image, full), corners


def mixed(image, corners, rng):
    """A bad photo: stamp, tilt, uneven light and a little blur together."""
    for effect in (stamp, tilt, dark):
        image, corners = effect(image, corners, rng)
    return image.filter(ImageFilter.GaussianBlur(1.2)), corners


PHOTO_EFFECTS = {f.__name__: f for f in (clean, tilt, blur, glare, dark, stamp, mixed)}


# ---- everything together ---------------------------------------------------------------------------


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--people", type=int, default=50)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--chrome", default=CHROME)
    args = ap.parse_args()

    cards = []
    for n in range(args.people):
        rng = random.Random(f"{args.seed}-{n}")
        person = make_person(rng)
        # People take turns between dev and test, so change the font every 2nd person: both get all fonts.
        look = {"font": FONTS[n // 2 % len(FONTS)], "shift": rng.choice([0, 0, -6, 5, 8])}
        for side, rows in (("front", front_rows(person)), ("back", back_rows(person))):
            card_id = f"p{n:03d}_{side}"
            cards.append({"id": card_id, "side": side, "rows": rows, "look": {**look, "id": card_id},
                          "split": "dev" if n % 2 == 0 else "test"})

    (args.out / "images").mkdir(parents=True, exist_ok=True)
    with open(args.out / "cards.jsonl", "w", encoding="utf-8") as f:
        for card, picture, corners in draw_cards(args.chrome, cards):
            rows = card["rows"]["head"] + card["rows"]["body"]
            for name, effect in PHOTO_EFFECTS.items():
                rng = random.Random(f"{args.seed}-{card['id']}-{name}")
                photo, moved = effect(picture, corners, rng)
                file = f"images/{card['id']}_{name}.jpg"
                photo.save(args.out / file, quality=88)
                f.write(json.dumps({
                    "file": file, "card": card["id"], "side": card["side"], "effect": name, "split": card["split"],
                    "font": card["look"]["font"], "shift": card["look"]["shift"],
                    "text": "\n".join(" ".join(text for text, _ in row) for row in rows),
                    "fields": {field: text for row in rows for text, field in row if field},
                    "corners": {field: [[round(x, 1), round(y, 1)] for x, y in quad] for field, quad in moved.items()},
                }, ensure_ascii=False) + "\n")
    print(f"{len(cards)} cards x {len(PHOTO_EFFECTS)} photos -> {args.out}")


if __name__ == "__main__":
    main()
