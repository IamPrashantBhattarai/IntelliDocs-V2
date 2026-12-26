"""Fine-tune bert-base-uncased as the IntelliDocs query router.

Writes the model to backend/models/fine_tuned_model (the path backend/config.py expects)
and metrics to research/runs/router/metrics.json.

Usage: python train_router.py [--epochs 4 --lr 3e-5 --batch-size 32]
"""
import argparse
import json
import random
import time
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "research" / "data" / "router"
LABELS = ["freewill", "image_retrieval", "text_retrieval"]
L2I = {l: i for i, l in enumerate(LABELS)}
MAX_LEN = 128  # same as backend/classificationModel.py


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def device():
    if torch.cuda.is_available():
        return "cuda"
    return "mps" if torch.backends.mps.is_available() else "cpu"


DYNAMIC_PAD = False  # pad to longest in batch (much faster on CPU); attention mask makes results equivalent


def batches(rows, tok, bs, shuffle):
    def collate(b):
        enc = tok([r["text"] for r in b], truncation=True, max_length=MAX_LEN, return_tensors="pt",
                  padding=True if DYNAMIC_PAD else "max_length")
        enc["labels"] = torch.tensor([L2I[r["label"]] for r in b])
        return enc

    return DataLoader(rows, batch_size=bs, shuffle=shuffle, collate_fn=collate)


@torch.no_grad()
def predict(model, tok, rows, dev, bs=64):
    model.eval()
    preds = []
    for b in batches(rows, tok, bs, False):
        b = {k: v.to(dev) for k, v in b.items() if k != "labels"}
        preds += model(**b).logits.argmax(-1).cpu().tolist()
    return preds


def evaluate(model, tok, rows, dev):
    y = [L2I[r["label"]] for r in rows]
    p = predict(model, tok, rows, dev)
    return {
        "n": len(rows),
        "accuracy": round(accuracy_score(y, p), 4),
        "macro_f1": round(f1_score(y, p, average="macro"), 4),
        "per_class": classification_report(y, p, labels=[0, 1, 2], target_names=LABELS, output_dict=True, zero_division=0),
        "confusion_matrix(rows=true,cols=pred)": confusion_matrix(y, p, labels=[0, 1, 2]).tolist(),
        "errors": [{"text": r["text"], "true": r["label"], "pred": LABELS[q]} for r, q in zip(rows, p) if L2I[r["label"]] != q][:40],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--device", default=None, help="cpu | mps | cuda (default: auto)")
    ap.add_argument("--dynamic-pad", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "backend" / "models" / "fine_tuned_model"))
    args = ap.parse_args()

    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    global DYNAMIC_PAD
    DYNAMIC_PAD = args.dynamic_pad
    dev = args.device or device()
    train, val, test = (load(DATA / f"{s}.jsonl") for s in ("train", "val", "test"))
    challenge = load(Path(__file__).with_name("challenge.jsonl"))

    tok = AutoTokenizer.from_pretrained("bert-base-uncased")
    model = AutoModelForSequenceClassification.from_pretrained(
        "bert-base-uncased", num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I
    ).to(dev)

    # class weights against imbalance
    counts = np.bincount([L2I[r["label"]] for r in train], minlength=3)
    weights = torch.tensor(counts.sum() / (3 * counts), dtype=torch.float32, device=dev)
    loss_fn = torch.nn.CrossEntropyLoss(weight=weights)

    loader = batches(train, tok, args.batch_size, True)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    total = len(loader) * args.epochs
    sched = get_linear_schedule_with_warmup(opt, int(0.1 * total), total)

    best_f1, best_state, history = -1, None, []
    t0 = time.time()
    for epoch in range(1, args.epochs + 1):
        model.train()
        running = 0.0
        for b in loader:
            b = {k: v.to(dev) for k, v in b.items()}
            labels = b.pop("labels")
            loss = loss_fn(model(**b).logits, labels)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            running += loss.item()
        v = evaluate(model, tok, val, dev)
        history.append({"epoch": epoch, "train_loss": round(running / len(loader), 4), "val_acc": v["accuracy"], "val_macro_f1": v["macro_f1"]})
        print(history[-1], flush=True)
        if v["macro_f1"] > best_f1:
            best_f1 = v["macro_f1"]
            best_state = {k: t.detach().cpu().clone() for k, t in model.state_dict().items()}

    model.load_state_dict(best_state)
    results = {
        "config": vars(args) | {"device": dev, "train_n": len(train), "train_seconds": round(time.time() - t0, 1)},
        "history": history,
        "val": evaluate(model, tok, val, dev),
        "test_heldout_templates": evaluate(model, tok, test, dev),
        "challenge_handwritten": evaluate(model, tok, challenge, dev),
    }
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    model.cpu().save_pretrained(out)
    tok.save_pretrained(out)
    runs = ROOT / "research" / "runs" / "router"
    runs.mkdir(parents=True, exist_ok=True)
    (runs / "metrics.json").write_text(json.dumps(results, indent=2, ensure_ascii=False))
    for k in ("val", "test_heldout_templates", "challenge_handwritten"):
        print(f"{k}: acc={results[k]['accuracy']} macroF1={results[k]['macro_f1']} cm={results[k]['confusion_matrix(rows=true,cols=pred)']}")
    print("saved model ->", out)


if __name__ == "__main__":
    main()
