"""Draw fake documents with Chrome and turn them into "phone photos".

Used by make_cards.py (citizenship cards) and make_bluebooks.py (vehicle bluebooks). They invent
the text; this file only draws it, because Chrome joins Nepali letters correctly.
"""
import argparse
import html
import json
import random
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
DATA = Path(__file__).resolve().parents[1] / "data"
WIDTH, HEIGHT, SCALE = 1280, 800, 1.5  # card size in CSS pixels, and image pixels per CSS pixel
CARDS_PER_PAGE = 5  # Chrome cannot take very tall screenshots
FONTS = ["Devanagari Sangam MN", "ITF Devanagari", "Kohinoor Devanagari", "Devanagari MT"]
STAMPED_FIELDS = ["number", "name", "expiry_3"]  # the stamp is printed over one of these


def choose_look(n, rng):
    """Font and print shift of document n."""
    # Documents take turns between dev and test, so change the font every 2nd one: both get all fonts.
    return {"font": FONTS[n // 2 % len(FONTS)], "shift": rng.choice([0, 0, -6, 5, 8])}


# ---- drawing with Chrome ----------------------------------------------------------------------------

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


def run_chrome(chrome, page, *options):
    with tempfile.TemporaryDirectory() as profile:
        command = [chrome, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run", f"--user-data-dir={profile}",
                   f"--window-size={WIDTH},{HEIGHT * CARDS_PER_PAGE}", f"--force-device-scale-factor={SCALE}",
                   *options, page.as_uri()]
        return subprocess.run(command, check=True, capture_output=True, text=True, timeout=90).stdout


def draw_cards(chrome, cards, style):
    """Yield (card, clean image, field corners) for every card."""
    with tempfile.TemporaryDirectory() as folder:
        for start in range(0, len(cards), CARDS_PER_PAGE):
            batch = cards[start:start + CARDS_PER_PAGE]
            page, picture = Path(folder) / "page.html", Path(folder) / "page.png"
            body = "".join(c["html"] for c in batch)
            page.write_text(f"<!DOCTYPE html><meta charset=utf-8><style>{style}</style><body>{body}<script>{SCRIPT}</script>", encoding="utf-8")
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


# ---- phone photo effects ------------------------------------------------------------------------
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
    quad = corners[rng.choice([field for field in STAMPED_FIELDS if field in corners])]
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


# ---- everything together ----------------------------------------------------------------------------


def read_arguments(description, folder, count):
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--count", type=int, default=count, help="how many invented people")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", type=Path, default=DATA / folder)
    ap.add_argument("--chrome", default=CHROME)
    return ap.parse_args()


def save_photos(args, cards, style):
    """Draw every card, make one photo per effect, and write cards.jsonl."""
    (args.out / "images").mkdir(parents=True, exist_ok=True)
    with open(args.out / "cards.jsonl", "w", encoding="utf-8") as f:
        for card, picture, corners in draw_cards(args.chrome, cards, style):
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

