"""Central configuration for the IntelliDocs backend.

Every path, key and model name is read from environment variables (or backend/.env)
so the same code runs on macOS, Linux and Windows without edits.
"""
import os
import shutil
from pathlib import Path

import torch
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")


def _path(env_name: str, default: Path) -> Path:
    value = os.getenv(env_name)
    return Path(value).expanduser() if value else default


# --- API keys -----------------------------------------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
CLOUDINARY_CLOUD_NAME = os.getenv("CLOUDINARY_CLOUD_NAME")
CLOUDINARY_API_KEY = os.getenv("CLOUDINARY_API_KEY")
CLOUDINARY_API_SECRET = os.getenv("CLOUDINARY_API_SECRET")

# --- LLM ----------------------------------------------------------------------
# Groq retires models regularly (mixtral-8x7b-32768, then llama-3.3-70b-versatile on
# 2026-08-16); check https://console.groq.com/docs/deprecations if chat stops working.
GROQ_MODEL = os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b"

# --- Fine-tuned models (not in git; rebuild with research/router and research/clip) ---
MODELS_DIR = _path("MODELS_DIR", BACKEND_DIR / "models")
ROUTER_MODEL_PATH = _path("ROUTER_MODEL_PATH", MODELS_DIR / "fine_tuned_model")
CLIP_FINETUNED_PATH = _path("CLIP_FINETUNED_PATH", MODELS_DIR / "clip_finetuned" / "clip_finetuned.pth")

# --- Embeddings ---------------------------------------------------------------
TEXT_EMBEDDING_MODEL = os.getenv("TEXT_EMBEDDING_MODEL") or "sentence-transformers/all-MiniLM-L6-v2"
# MiniLM only reads the first 256 tokens of a chunk, so v1's 2000-character chunks were
# partly invisible to search. Keep chunks short enough to be embedded whole.
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE") or 700)
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP") or 100)
RETRIEVAL_K = int(os.getenv("RETRIEVAL_K") or 4)

# --- OCR ----------------------------------------------------------------------
_CONDA_TESSERACT = Path.home() / "miniforge3" / "envs" / "tesseract" / "bin" / "tesseract"
TESSERACT_CMD = (
    os.getenv("TESSERACT_CMD")
    or shutil.which("tesseract")
    or (str(_CONDA_TESSERACT) if _CONDA_TESSERACT.exists() else None)
)
OCR_LANGS = os.getenv("OCR_LANGS") or "eng+hin+nep"
# The v1 English spellchecker corrupted names and Devanagari text; off by default.
OCR_SPELLCHECK = os.getenv("OCR_SPELLCHECK", "false").lower() == "true"

# BLIP image captions (about 2 GB download on first use).
ENABLE_CAPTIONS = os.getenv("ENABLE_CAPTIONS", "true").lower() == "true"

# --- Storage ------------------------------------------------------------------
# Everything the app writes lives in DATA_DIR (never committed). The v1 files
# vector_store/ and embeddings_cache.pkl are not read any more.
DATA_DIR = _path("DATA_DIR", BACKEND_DIR / "data")
# "local" keeps files on this machine, "cloudinary" uploads them, "auto" uses Cloudinary
# only when all three of its keys are set.
STORAGE_BACKEND = (os.getenv("STORAGE_BACKEND") or "auto").lower()
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB") or 20)
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES") or 100)

# --- Server -------------------------------------------------------------------
# Only this computer can connect by default. Use HOST=0.0.0.0 to connect a phone: it must be
# paired first (see pairing.py). The connection is not encrypted, so use a network you trust.
HOST = os.getenv("HOST") or "127.0.0.1"
PORT = int(os.getenv("PORT") or 3000)
# Browser origins allowed to call the API (the mobile app is not affected by CORS).
CORS_ORIGIN_REGEX = os.getenv("CORS_ORIGIN_REGEX") or r"https?://(localhost|127\.0\.0\.1)(:\d+)?"


def cloudinary_configured() -> bool:
    return all((CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, CLOUDINARY_API_SECRET))


def get_device() -> str:
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available() and os.getenv("USE_MPS", "true").lower() == "true":
        return "mps"
    return "cpu"


def configure_cloudinary() -> None:
    import cloudinary

    cloudinary.config(
        cloud_name=CLOUDINARY_CLOUD_NAME,
        api_key=CLOUDINARY_API_KEY,
        api_secret=CLOUDINARY_API_SECRET,
        secure=True,
    )
