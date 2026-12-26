"""Fine-tune CLIP ViT-B/16 on Flickr30K (Karpathy train split) with the symmetric
contrastive (InfoNCE) loss, then evaluate on the 1K test split.

Saves weights in the exact format backend/imageRetrievalModel.py loads:
  backend/models/clip_finetuned/clip_finetuned.pth  (state_dict of clip.load("ViT-B/16"))

Usage:
  python finetune_clip.py --eval-only            # zero-shot baseline only
  python finetune_clip.py --epochs 2             # fine-tune + evaluate
"""
import argparse
import json
import random
import time
from pathlib import Path

import clip
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch.utils.data import DataLoader, Dataset

from common import IMG_DIR, ROOT, device, encode, load_split, retrieval_metrics

RUNS = ROOT / "research" / "runs" / "clip"


class PairDataset(Dataset):
    """One (image, random caption-of-5) pair per image per epoch."""

    def __init__(self, items, preprocess):
        self.items, self.preprocess = items, preprocess

    def __len__(self):
        return len(self.items)

    def __getitem__(self, i):
        fname, caps = self.items[i]
        img = self.preprocess(Image.open(IMG_DIR / fname).convert("RGB"))
        return img, random.choice(caps)


def collate(batch):
    imgs, caps = zip(*batch)
    return torch.stack(imgs), clip.tokenize(list(caps), truncate=True)


def freeze_lower_layers(model, n_last: int):
    """Partial fine-tuning: keep embeddings and lower blocks frozen (fits 16 GB unified memory)."""
    for p in model.parameters():
        p.requires_grad = False
    v_blocks = model.visual.transformer.resblocks
    t_blocks = model.transformer.resblocks
    trainable = list(v_blocks[-n_last:]) + list(t_blocks[-n_last:]) + [model.visual.ln_post, model.ln_final]
    for m in trainable:
        for p in m.parameters():
            p.requires_grad = True
    model.visual.proj.requires_grad = True
    model.text_projection.requires_grad = True
    model.logit_scale.requires_grad = True
    n_train = sum(p.numel() for p in model.parameters() if p.requires_grad)
    n_all = sum(p.numel() for p in model.parameters())
    print(f"trainable params: {n_train / 1e6:.1f}M / {n_all / 1e6:.1f}M", flush=True)


def evaluate(model, preprocess, dev, split, limit=None):
    items = load_split(split)[:limit] if limit else load_split(split)
    img, txt, c2i = encode(model, preprocess, items, dev, clip.tokenize)
    return retrieval_metrics(img, txt, c2i)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=64)
    ap.add_argument("--lr", type=float, default=5e-6)
    ap.add_argument("--wd", type=float, default=0.1)
    ap.add_argument("--max-steps", type=int, default=0, help="stop early (for speed tests)")
    ap.add_argument("--eval-only", action="store_true")
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--train-last", type=int, default=4,
                    help="train only the last N transformer blocks of each encoder (+ final norms/projections); 0 = full fine-tune")
    ap.add_argument("--out", default=str(ROOT / "backend" / "models" / "clip_finetuned" / "clip_finetuned.pth"))
    args = ap.parse_args()

    random.seed(args.seed); np.random.seed(args.seed); torch.manual_seed(args.seed)
    dev = device()
    model, preprocess = clip.load("ViT-B/16", device="cpu", jit=False)
    model = model.float().to(dev)
    if args.train_last and not args.eval_only:
        freeze_lower_layers(model, args.train_last)
    RUNS.mkdir(parents=True, exist_ok=True)

    if args.eval_only:
        t = time.time()
        res = {"model": "CLIP ViT-B/16 zero-shot (no fine-tuning)", "split": "test (Karpathy 1K)", **evaluate(model, preprocess, dev, "test")}
        res["eval_seconds"] = round(time.time() - t, 1)
        (RUNS / "zeroshot_test.json").write_text(json.dumps(res, indent=2))
        print(json.dumps(res, indent=2))
        return

    train_items = load_split("train")
    loader = DataLoader(PairDataset(train_items, preprocess), batch_size=args.batch_size, shuffle=True,
                        num_workers=args.workers, collate_fn=collate, drop_last=True, persistent_workers=True)
    steps_per_epoch = len(loader)
    total = steps_per_epoch * args.epochs if not args.max_steps else args.max_steps
    warmup = max(1, int(0.05 * total))
    decay, no_decay = [], []
    for n, p in model.named_parameters():
        if not p.requires_grad:
            continue
        (no_decay if p.ndim < 2 or "logit_scale" in n or "positional" in n or "embedding" in n else decay).append(p)
    opt = torch.optim.AdamW([{"params": decay, "weight_decay": args.wd}, {"params": no_decay, "weight_decay": 0.0}],
                            lr=args.lr, betas=(0.9, 0.98), eps=1e-6)
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: (s + 1) / warmup if s < warmup else 0.5 * (1 + np.cos(np.pi * (s - warmup) / max(1, total - warmup)))
    )

    history, step, t0 = [], 0, time.time()
    best_rsum, best_state = -1, None
    for epoch in range(1, args.epochs + 1):
        model.train()
        running = 0.0
        for i, (imgs, toks) in enumerate(loader):
            imgs, toks = imgs.to(dev), toks.to(dev)
            img_f = F.normalize(model.encode_image(imgs), dim=-1)
            txt_f = F.normalize(model.encode_text(toks), dim=-1)
            logits = model.logit_scale.exp() * img_f @ txt_f.T
            target = torch.arange(len(imgs), device=dev)
            loss = (F.cross_entropy(logits, target) + F.cross_entropy(logits.T, target)) / 2
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step(); sched.step()
            with torch.no_grad():
                model.logit_scale.clamp_(0, np.log(100))
            running += loss.item(); step += 1
            if step % 50 == 0:
                el = time.time() - t0
                print(f"epoch {epoch} step {step}/{total} loss {running / (i + 1):.4f} "
                      f"{el / step:.2f}s/step eta {(total - step) * el / step / 60:.1f} min", flush=True)
            if args.max_steps and step >= args.max_steps:
                break
        val = evaluate(model, preprocess, dev, "val")
        rsum = val["text_to_image"]["R@1"] + val["text_to_image"]["R@5"] + val["image_to_text"]["R@1"] + val["image_to_text"]["R@5"]
        history.append({"epoch": epoch, "train_loss": round(running / (i + 1), 4), "val_t2i": val["text_to_image"], "val_i2t": val["image_to_text"]})
        print(json.dumps(history[-1]), flush=True)
        if rsum > best_rsum:
            best_rsum = rsum
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        if args.max_steps and step >= args.max_steps:
            break

    model.load_state_dict(best_state)
    test = evaluate(model, preprocess, dev, "test")
    res = {"model": "CLIP ViT-B/16 fine-tuned on Flickr30K train (Karpathy)", "split": "test (Karpathy 1K)",
           "config": vars(args) | {"device": dev, "steps": step, "train_minutes": round((time.time() - t0) / 60, 1)},
           "history": history, **test}
    (RUNS / "finetuned_test.json").write_text(json.dumps(res, indent=2))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({k: v.half() if v.is_floating_point() else v for k, v in best_state.items()}, out)
    print(json.dumps({k: res[k] for k in ("text_to_image", "image_to_text", "mean_cos_positive", "mean_cos_negative")}, indent=2))
    print("saved ->", out)


if __name__ == "__main__":
    import os, sys
    main()
    # torch DataLoader workers + multiprocessing.resource_tracker can hang at interpreter
    # shutdown on macOS; results are already written, so exit hard.
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(0)
