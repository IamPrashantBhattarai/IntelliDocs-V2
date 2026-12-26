"""Real Tesseract, MiniLM, router and CLIP. Only Groq, Cloudinary and BLIP are left out."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

import config
import main
from helpers import ask, text_pdf, upload

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not config.TESSERACT_CMD, reason="Tesseract is not installed"),
    pytest.mark.skipif(not config.ROUTER_MODEL_PATH.exists(), reason="router model is not trained"),
]


@pytest.fixture
def real(isolated):
    with TestClient(main.app) as c:
        yield c


def card(lines, exif_rotated=False) -> bytes:
    image = Image.new("RGB", (1100, 90 * len(lines) + 80), "white")
    draw, font = ImageDraw.Draw(image), ImageFont.load_default(size=44)
    for i, line in enumerate(lines):
        draw.text((50, 50 + 90 * i), line, fill="black", font=font)
    buffer, exif = io.BytesIO(), Image.Exif()
    if exif_rotated:
        image = image.rotate(90, expand=True)
        exif[0x0112] = 6  # "turn 90 degrees clockwise to view"
    image.save(buffer, "JPEG", quality=92, exif=exif)
    return buffer.getvalue()


@pytest.mark.parametrize("exif_rotated", [False, True])
def test_photo_of_a_card_can_be_searched(real, exif_rotated):
    lines = ["Government of Nepal", "Permanent Account Number", "PAN 301456789", "Name: Sita Sharma"]
    assert upload(real, "pan.jpg", card(lines, exif_rotated)).json()["warnings"] == []
    assert "301456789" in ask(real, "What is the PAN number?").json()["response"]


def test_right_page_is_found_first(real):
    upload(real, "recipe.txt", b"Boil the lentils with turmeric and salt for twenty minutes.")
    upload(real, "bank.pdf", text_pdf("Terms and conditions of the savings product", "Account holder Hari Karki, balance NPR 45200"))
    top = ask(real, "How much money is in the bank account?").json()["sources"][0]
    assert (top["filename"], top["page"]) == ("bank.pdf", 2)


def test_router(real):
    from classificationModel import predict_category

    assert predict_category("hello, how are you today?") == "freewill"
    assert predict_category("show me my citizenship photo") == "image_retrieval"
    assert predict_category("what is the issue date on my citizenship?") == "text_retrieval"


def test_clip_finds_the_right_picture_and_forgets_deleted_ones(real):
    urls = {}
    for color in ("red", "blue", "green"):
        buffer = io.BytesIO()
        Image.new("RGB", (224, 224), color).save(buffer, "PNG")
        urls[color] = upload(real, f"{color}.png", buffer.getvalue()).json()
    assert ask(real, "a plain blue picture", key=2).json()["response"][0] == urls["blue"]["url"]
    real.delete(f"/api/files/{urls['blue']['public_id']}")
    assert urls["blue"]["url"] not in ask(real, "a plain blue picture", key=2).json()["response"]
