# IntelliDocs-V2 — research experiments

Reproducible training and evaluation for the two learned components of IntelliDocs.
The v1 paper (Bhattarai et al., JOEIS 5(2), 2026, doi:10.3126/joeis.v5i2.97808) did not release its
trained weights, training labels or test split, so both models are rebuilt here from
documented data.

All commands run from `research/` with the backend venv:

```bash
PY=../backend/myvenv/bin/python
```

## 1. Query router (BERT)

Routes a query to `freewill` | `image_retrieval` | `text_retrieval`.

```bash
$PY router/make_dataset.py          # -> data/router/{train,val,test}.jsonl
$PY router/train_router.py          # -> backend/models/fine_tuned_model, runs/router/metrics.json
```

- **Data:** template + slot-filler generator (`router/make_dataset.py`) with a written
  labelling guideline in its docstring. Templates cover Nepali personal documents
  (citizenship, lalpurja, bluebook, SEE marksheet, ...) and romanized-Nepali queries.
- **Leakage control:** each *template* belongs to exactly one split (hash-based), so the
  test set measures generalisation to unseen phrasings, not memorised sentences.
- **Challenge set:** `router/challenge.jsonl`, 75 hand-written queries (25 per class),
  not template-generated. Because the same author wrote templates and challenge set,
  an independent set written by other people is still needed.
- **Model:** `bert-base-uncased`, 4 epochs, lr 3e-5, batch 32, class-weighted loss, best
  epoch by validation macro-F1.
- **Round 2 (deployed):** round 1 misrouted "give me a summary of X" (held-out template) as an
  image request. Round 2 adds 20 summary/overview templates and 10 contrasting
  "give me <the document itself>" templates; original templates keep their split.
  Same round-2 test set (918 queries): round 1 → 91.1% acc, round 2 → **98.4%** (macro-F1 0.979);
  summary queries 17.5% → 97.5%; hand-written challenge 100% → 96% (3/75 errors).
  Round-1 model kept in `runs/router/round1_model`, metrics in `runs/router/metrics_round1.json`.
  Train on CPU with `--device cpu --dynamic-pad` (~5 min) when the GPU is busy.
- **Known weaknesses:** romanized Nepali with typos ("Mustang kop hoto haru dekhau"), and
  institutional questions without a document word ("Who is our deputy head of department?"
  → freewill, although it is the v1 paper's own example of a document question).

## 2. Image–text retrieval (CLIP ViT-B/16)

```bash
$PY clip/finetune_clip.py --eval-only                       # zero-shot baseline
$PY clip/finetune_clip.py --epochs 3 --batch-size 32 --lr 1e-5 --train-last 4
# -> backend/models/clip_finetuned/clip_finetuned.pth, runs/clip/*.json
```

- **Data:** Flickr30K with the standard Karpathy split (29,000 train / 1,014 val /
  1,000 test images, 5 captions each), from Hugging Face `nlphuji/flickr30k`
  (downloaded to `data/flickr30k/`, not committed; Flickr30K is for non-commercial
  research use).
- **Training:** symmetric InfoNCE loss, AdamW, cosine schedule with 5% warm-up. Only the
  last 4 transformer blocks of each encoder plus final norms/projections are trained
  (41.6M of 149.6M parameters), so it fits 16 GB Apple-silicon unified memory at batch 32.
- **Evaluation (`clip/common.py`):** 1K test images / 5K captions. Reports both directions:
  - text→image: one relevant image per caption, so P@5 ≤ 20% and mAP = MRR;
  - image→text: five relevant captions per image.
  Metrics: R@1/5/10, median rank, MRR, P@1, P@5, mAP, mean cosine of positive/negative pairs.
- **Sanity check:** zero-shot ViT-B/16 gives text→image R@1/R@5 = 62.1/85.7 and
  image→text 82.2/96.6, matching OpenAI's published CLIP numbers, which validates the
  evaluation code.

### Results (Flickr30K 1K test, Karpathy split)

3 epochs, 54 min on Apple M5; best epoch (3) by validation R-sum.

| | t2i R@1 | t2i R@5 | t2i R@10 | t2i MRR | i2t R@1 | i2t R@5 | i2t P@5 | i2t mAP |
|---|---|---|---|---|---|---|---|---|
| CLIP ViT-B/16 zero-shot | 62.1 | 85.7 | 91.9 | 0.725 | 82.2 | 96.6 | 60.6 | 0.670 |
| **Fine-tuned (ours)** | **76.9** | **94.4** | **97.4** | **0.846** | **90.7** | **99.3** | **73.5** | **0.801** |
| v1 paper (protocol unstated) | 78 | 92 | 97 | 0.86 | – | – | 84* | 0.89* |

\* v1 does not state the direction or test split; P@5 = 84% implies multiple relevant items.
Mean cosine positive/negative: zero-shot 0.317/0.169 (margin 0.148), fine-tuned 0.307/0.101 (margin 0.207).

## Notes for the v2 paper

- v1 Table 3 reports P@5 = 84%, which is impossible for text→image retrieval with one
  relevant image per query (max 20%). The v1 direction/protocol must be stated explicitly
  when comparing.
- v1 reports positive/negative cosine 0.82/0.42; raw CLIP ViT-B/16 cosines on Flickr30K are
  ≈0.32/0.17, so v1 likely used a different scale. Compare margins, not raw values.

## Hardware used

Apple M5, 16 GB unified memory, PyTorch 2.6 MPS backend.
