"""Prepare a photo of a document for OCR: straighten it, even out the light, remove stamps.

Every step was measured on fake citizenship cards, see "OCR" in research/README.md.
"""
import numpy as np
from PIL import Image, ImageFilter, ImageOps

MAX_SIDE = 3600  # pixels; an A4 page scanned at 300 dpi is 3508 high
MAX_ANGLE = 10  # degrees; a photo that is more crooked than this is not straightened
MIN_STAMP_SHARE = 0.005  # part of the photo that must be stamp ink before we try to remove it


def load_photo(image):
    """Turn upright, limit the size, and smooth away camera noise."""
    # Phones store portrait photos sideways plus a rotation flag that OCR ignores.
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    return image.filter(ImageFilter.GaussianBlur(1))


def even_light(channel):
    """Compare every pixel with the paper around it: 1 = as light as the paper, 0 = black.

    Text is darker than the paper next to it even in a shadow, so one shadow or dark corner no
    longer turns the whole photo black.
    """
    width, height = channel.size
    small = channel.resize((max(1, width // 8), max(1, height // 8)), Image.Resampling.BOX)
    # The lightest pixel nearby is paper, not text. Blurring hides the edges of these areas.
    paper = small.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2))
    paper = paper.resize((width, height), Image.Resampling.BICUBIC)
    light = np.asarray(channel, np.float32) / np.maximum(np.asarray(paper, np.float32), 1)
    return np.minimum(light, 1)


def to_image(light):
    return Image.fromarray((light * 255).astype("uint8"))


def find_angle(gray):
    """How many degrees to turn the photo so that the text lines are level.

    Level lines give rows that are full of ink next to rows that are empty, so we try many
    angles on a small copy and keep the one with the biggest differences between rows.
    """
    width, height = gray.size
    small = gray.resize((600, max(20, height * 600 // width)), Image.Resampling.BOX)
    small = small.crop((60, small.height // 10, 540, small.height * 9 // 10))  # skip the table around it
    pixels = np.asarray(small)
    ink = Image.fromarray(np.where(pixels < 170, 255 - pixels, 0).astype("uint8"))

    def difference(angle):
        rows = np.asarray(ink.rotate(angle, Image.Resampling.BILINEAR), np.float32).sum(axis=1)
        return float((np.diff(rows) ** 2).sum())

    # Ordered from 0 outwards, so a photo without lines stays as it is.
    angles = sorted(np.arange(-MAX_ANGLE, MAX_ANGLE + 0.5, 0.5), key=abs)
    return float(max(angles, key=difference))


def straighten(photo):
    angle = find_angle(to_image(even_light(photo.convert("L"))))
    if abs(angle) < 1:
        return photo
    return photo.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor="gray")


def find_stamp_ink(photo):
    """For every pixel: 1 = blue or purple ink, 0 = paper or dark text.

    Blue ink takes away much more green than blue light. Black text takes away both equally, also
    when it lies under the ink. Red and black stamps are not recognised.
    """
    _, green, blue = (even_light(channel) for channel in photo.split())
    ratio = (1 - green) / np.maximum(1 - blue, 0.02)
    return np.clip((ratio - 1.2) / 0.15, 0, 1) * (1 - green > 0.08)


def clean_photo(image):
    """Return (photo for OCR, the same photo without stamps or None if it has no stamp)."""
    photo = straighten(load_photo(image))
    light = even_light(photo.convert("L"))
    ink = find_stamp_ink(photo)
    if (ink > 0.5).mean() < MIN_STAMP_SHARE:
        return to_image(light), None
    return to_image(light), to_image(light + (1 - light) * ink)
