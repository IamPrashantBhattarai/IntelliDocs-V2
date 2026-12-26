"""Shared Flickr30K (Karpathy split) data + retrieval evaluation for CLIP."""
import ast
import os
from pathlib import Path

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

import numpy as np
import pandas as pd
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset

ROOT = Path(__file__).resolve().parents[2]
FLICKR = ROOT / "research" / "data" / "flickr30k"
IMG_DIR = FLICKR / "flickr30k-images"


def device():
    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


def load_split(split: str):
    """Returns list of (filename, [5 captions]) for 'train' | 'val' | 'test'."""
    df = pd.read_csv(FLICKR / "flickr_annotations_30k.csv")
    df = df[df.split == split]
    return [(r.filename, ast.literal_eval(r.raw)) for r in df.itertuples()]


class ImageDataset(Dataset):
    def __init__(self, items, preprocess):
        self.items, self.preprocess = items, preprocess

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        return self.preprocess(Image.open(IMG_DIR / self.items[i][0]).convert("RGB"))


@torch.no_grad()
def encode(model, preprocess, items, dev, tokenize, batch_size=128, workers=4):
    model.eval()
    img_feats = []
    loader = DataLoader(ImageDataset(items, preprocess), batch_size=batch_size, num_workers=workers)
    for x in loader:
        f = model.encode_image(x.to(dev)).float()
        img_feats.append(torch.nn.functional.normalize(f, dim=-1).cpu())
    captions = [c for _, caps in items for c in caps]
    txt_feats = []
    for i in range(0, len(captions), 256):
        t = tokenize(captions[i : i + 256], truncate=True).to(dev)
        f = model.encode_text(t).float()
        txt_feats.append(torch.nn.functional.normalize(f, dim=-1).cpu())
    caption_to_image = np.array([i for i, (_, caps) in enumerate(items) for _ in caps])
    return torch.cat(img_feats), torch.cat(txt_feats), caption_to_image


def _ranking_metrics(sim: np.ndarray, relevant):
    """sim: queries x candidates; relevant[q] = set of correct candidate ids."""
    order = np.argsort(-sim, axis=1)
    first_ranks, aps, p1, p5 = [], [], [], []
    for q in range(sim.shape[0]):
        hits = np.isin(order[q], list(relevant[q]))
        pos = np.nonzero(hits)[0] + 1  # 1-based ranks of every relevant item
        first_ranks.append(pos[0])
        aps.append(np.mean(np.arange(1, len(pos) + 1) / pos))
        p1.append(hits[:1].mean())
        p5.append(hits[:5].mean())
    r = np.array(first_ranks)
    return {
        "R@1": round(float((r <= 1).mean() * 100), 2),
        "R@5": round(float((r <= 5).mean() * 100), 2),
        "R@10": round(float((r <= 10).mean() * 100), 2),
        "median_rank": float(np.median(r)),
        "MRR": round(float((1 / r).mean()), 4),
        "P@1": round(float(np.mean(p1) * 100), 2),
        "P@5": round(float(np.mean(p5) * 100), 2),
        "mAP": round(float(np.mean(aps)), 4),
    }


def retrieval_metrics(img, txt, cap2img):
    sim = (txt @ img.T).numpy()  # captions x images
    n_img = img.shape[0]
    t2i = _ranking_metrics(sim, [{cap2img[q]} for q in range(sim.shape[0])])
    img_to_caps = [set(np.nonzero(cap2img == i)[0]) for i in range(n_img)]
    i2t = _ranking_metrics(sim.T, img_to_caps)
    pos = sim[np.arange(sim.shape[0]), cap2img]
    mask = np.ones_like(sim, dtype=bool)
    mask[np.arange(sim.shape[0]), cap2img] = False
    return {
        "text_to_image": t2i,
        "image_to_text": i2t,
        "mean_cos_positive": round(float(pos.mean()), 4),
        "mean_cos_negative": round(float(sim[mask].mean()), 4),
        "n_images": int(n_img),
        "n_captions": int(sim.shape[0]),
    }
