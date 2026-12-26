"""Text-to-image search over uploaded images with the fine-tuned CLIP model + FAISS.

Image vectors are cached in DATA_DIR and kept in step with the document store, so each
image is embedded once and deleted images disappear from the results.
"""
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import clip
import faiss
import numpy as np
import torch
from PIL import Image, ImageOps

import config
from documentStore import get_store

logger = logging.getLogger("imageRetrieval")


class ImageRetriever:
    def __init__(self):
        self.device = config.get_device()
        model, self.preprocess = clip.load("ViT-B/16", device="cpu", jit=False)
        # Vectors from different weights are not comparable: each checkpoint has its own cache.
        weights = config.CLIP_FINETUNED_PATH
        if weights.exists():
            model.load_state_dict(torch.load(str(weights), map_location="cpu", weights_only=True))
            tag = f"finetuned-{int(weights.stat().st_mtime)}"
        else:
            logger.warning("Fine-tuned CLIP weights not found at %s; using base ViT-B/16.", weights)
            tag = "base"
        self.cache_file = config.DATA_DIR / "index" / f"clip-{tag}.npz"
        self.model = model.float().to(self.device).eval()
        self._lock = threading.Lock()
        self.vectors: Dict[str, np.ndarray] = self._load_cache()

    def _load_cache(self) -> Dict[str, np.ndarray]:
        if not self.cache_file.exists():
            return {}
        try:
            with np.load(self.cache_file) as data:
                return dict(zip(data["ids"].tolist(), data["vectors"]))
        except Exception as e:
            logger.warning("Image cache is unreadable and will be rebuilt: %s", e)
            return {}

    def _save_cache(self) -> None:
        self.cache_file.parent.mkdir(parents=True, exist_ok=True)
        dim = self.model.visual.output_dim
        vectors = np.stack(list(self.vectors.values())) if self.vectors else np.empty((0, dim), "float32")
        np.savez(self.cache_file, ids=np.array(list(self.vectors), dtype=str), vectors=vectors)

    def _normalize(self, features: torch.Tensor) -> np.ndarray:
        return (features / features.norm(dim=-1, keepdim=True)).cpu().numpy().astype("float32")

    def _embed_image(self, path: Path) -> np.ndarray:
        with Image.open(path) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
        with torch.no_grad():
            return self._normalize(self.model.encode_image(self.preprocess(image).unsqueeze(0).to(self.device)))[0]

    def _embed_text(self, query: str) -> np.ndarray:
        with torch.no_grad():
            return self._normalize(self.model.encode_text(clip.tokenize([query], truncate=True).to(self.device)))

    def _sync(self, images: Dict[str, Path]) -> None:
        changed = False
        for doc_id in set(self.vectors) - set(images):
            del self.vectors[doc_id]
            changed = True
        for doc_id, path in images.items():
            if doc_id not in self.vectors:
                try:
                    self.vectors[doc_id] = self._embed_image(path)
                    changed = True
                except Exception as e:
                    logger.error("Could not embed image %s: %s", doc_id, e)
        if changed:
            self._save_cache()

    def search(self, query: str, images: Dict[str, Path], top_k: int = 3):
        """Return [(document id, cosine similarity)], best first."""
        with self._lock:
            self._sync(images)
            if not self.vectors:
                return []
            ids, matrix = list(self.vectors), np.stack(list(self.vectors.values()))
            index = faiss.IndexFlatIP(matrix.shape[1])
            index.add(matrix)
            scores, positions = index.search(self._embed_text(query), min(top_k, len(ids)))
        return [(ids[i], float(score)) for i, score in zip(positions[0], scores[0])]


_retriever = None
_retriever_lock = threading.Lock()


def get_retriever() -> ImageRetriever:
    global _retriever
    with _retriever_lock:
        if _retriever is None:
            _retriever = ImageRetriever()
    return _retriever


def image_retrieval(query: str, top_k: int = 3) -> List[Dict[str, Any]]:
    """Best matching uploaded images: [{public_id, filename, url, score}]."""
    store = get_store()
    images = store.images()
    if not images:
        return []
    results = []
    for doc_id, score in get_retriever().search(query, images, top_k):
        doc = store.get(doc_id)
        if doc:
            results.append(
                {"public_id": doc_id, "filename": doc["filename"], "url": doc["url"], "score": round(score, 4)}
            )
    return results


if __name__ == "__main__":
    for result in image_retrieval("a photo of a stone"):
        print(result)
