import re
from functools import lru_cache

import pytesseract
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from transformers import BlipForConditionalGeneration, BlipProcessor

import config
from errors import NotConfiguredError

if config.TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_CMD

BLIP_MODEL = "Salesforce/blip-image-captioning-large"
_LATIN_WORD = re.compile(r"^[A-Za-z]+$")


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


def preprocess_image(image):
    """Preprocess the image to improve OCR accuracy for English, Hindi and Nepali."""
    # Phones store portrait photos sideways plus a rotation flag that OCR ignores.
    image = ImageOps.exif_transpose(image).convert("L")
    image = ImageEnhance.Contrast(image).enhance(2.0)
    image = image.filter(ImageFilter.SMOOTH)
    # Binarize (black and white)
    return image.point(lambda x: 0 if x < 128 else 255, "1")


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


def extract_text_from_image(image):
    """Read text with Tesseract from an image path or a PIL image. Raises on failure."""
    if not isinstance(image, Image.Image):
        image = Image.open(image)
    custom_config = f"--oem 3 --psm 6 -l {config.OCR_LANGS}"
    try:
        text = pytesseract.image_to_string(preprocess_image(image), config=custom_config)
    except pytesseract.TesseractNotFoundError as e:
        raise NotConfiguredError("Tesseract is not installed, or TESSERACT_CMD is wrong.") from e
    return postprocess_text(text).strip()
