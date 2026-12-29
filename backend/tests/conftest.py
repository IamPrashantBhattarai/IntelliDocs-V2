import re
import zlib

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings import Embeddings

import config
import documentStore
import freewillModel
import imageRetrievalModel
import main
import storage

THIS_COMPUTER = "http://localhost:3000"
real_get_llm = freewillModel.get_llm  # tests may replace the module attribute


class WordEmbeddings(Embeddings):
    """Bag-of-words vectors: texts sharing words are close. Fast and deterministic."""

    def embed_query(self, text):
        vector = [0.0] * 256
        for word in re.findall(r"\w+", text.lower()):
            vector[zlib.crc32(word.encode()) % 256] += 1.0
        norm = sum(v * v for v in vector) ** 0.5 or 1.0
        return [v / norm for v in vector]

    def embed_documents(self, texts):
        return [self.embed_query(t) for t in texts]


def forget_loaded_state():
    """What a restart of the backend does."""
    documentStore._store = None
    imageRetrievalModel._retriever = None
    storage.get_storage.cache_clear()
    real_get_llm.cache_clear()


@pytest.fixture
def restart():
    return forget_loaded_state


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    """Empty data folder and no keys, whatever backend/.env contains."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(config, "STORAGE_BACKEND", "auto")
    monkeypatch.setattr(config, "ENABLE_CAPTIONS", False)
    for key in ("GROQ_API_KEY", "CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"):
        monkeypatch.setattr(config, key, None)
    forget_loaded_state()
    yield
    forget_loaded_state()


@pytest.fixture
def client(isolated, monkeypatch):
    """API client with the slow models replaced by simple stand-ins."""
    monkeypatch.setattr(documentStore, "load_embeddings", WordEmbeddings)
    monkeypatch.setattr(
        documentStore, "read_image", lambda image: {"text": "Citizenship No 12-34 Ram Thapa", "unsure_numbers": []}
    )
    with TestClient(main.app, THIS_COMPUTER, raise_server_exceptions=False, client=("127.0.0.1", 50000)) as c:
        yield c
