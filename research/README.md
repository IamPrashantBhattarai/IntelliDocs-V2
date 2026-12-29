# IntelliDocs-V2 — research experiments

Reproducible training and evaluation for the two learned components of IntelliDocs, and test data for its OCR.
The v1 paper (Bhattarai et al., JOEIS 5(2), 2026, doi:10.3126/joeis.v5i2.97808) did not release its
trained weights, training labels or test split, so both models are rebuilt here from
documented data.

All commands run from `research/` with the backend venv:

```bash
PY=../backend/myvenv/bin/python
```

## 1. Query router (MuRIL)

Routes a query to `freewill` | `image_retrieval` | `text_retrieval`.

```bash
$PY router/make_dataset.py          # -> data/router/{train,val,test}.jsonl
$PY router/train_router.py --model google/muril-base-cased --name muril --dynamic-pad
# -> runs/router/muril_model and metrics_muril.json; put the model into the backend with:
mkdir -p ../backend/models/fine_tuned_model && cp runs/router/muril_model/* ../backend/models/fine_tuned_model/
```

- **Data:** template + slot-filler generator (`router/make_dataset.py`) with a written
  labelling guideline in its docstring. Templates cover Nepali personal documents
  (citizenship, lalpurja, bluebook, SEE marksheet, ...) and romanized-Nepali queries.
- **Leakage control:** each *template* belongs to exactly one split (hash-based), so the
  test set measures generalisation to unseen phrasings, not memorised sentences.
- **Challenge set:** `router/challenge.jsonl`, 75 hand-written queries (25 per class),
  not template-generated. Because the same author wrote templates and challenge set,
  an independent set written by other people is still needed.
- **Training:** 4 epochs, lr 3e-5, batch 32, class-weighted loss, best
  epoch by validation macro-F1.
- **Round 3 (deployed): Nepali.** Rounds 1 and 2 had no Devanagari training data, so many Nepali questions
  went to general chat. Round 3 adds templates in Devanagari and in Nepali typed with English letters
  (`router/templates_ne.py`), and 60 hand-written questions (`router/challenge_ne.jsonl`, written before the
  training data; a second native speaker has not reviewed them yet). The model is chosen by its
  validation score only. Accuracy in %, one run each:

  | Model | Validation | Test en / ne / romanized | Hand-written en / ne / romanized |
  |---|---|---|---|
  | Round 2 (bert-base-uncased, English data) | 80.7 | 98.4 / 41.0 / 60.0 | 96.0 / 36.7 / 66.7 |
  | TF-IDF baseline | 90.1 | 93.5 / 89.4 / 95.3 | 85.3 / 83.3 / 80.0 |
  | bert-base-uncased, new data | 89.4 | 99.5 / 67.4 / 97.7 | 96.0 / 83.3 / 90.0 |
  | mBERT | 91.0 | 91.3 / 84.1 / 96.5 | 90.7 / 90.0 / 90.0 |
  | XLM-R (base) | 95.8 | 99.3 / 97.6 / 93.2 | 96.0 / 96.7 / 86.7 |
  | **MuRIL (deployed)** | **99.1** | **99.6 / 99.1 / 99.1** | **96.0 / 100 / 100** |

  XLM-R is second by validation score, so MuRIL stays. Its weak side is Nepali typed with English letters, where
  even the TF-IDF baseline does better on the test templates. The validation set has no romanized document questions, an
  effect of splitting by template.
- **Round 2:** round 1 misrouted "give me a summary of X" (held-out template) as an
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

## 3. Fake citizenship cards for measuring OCR

```bash
$PY ocr/make_cards.py               # -> data/ocr_cards/ (needs Google Chrome)
```

- **What it makes:** 50 invented people, front and back, each as 7 photos: clean, tilted, blurred,
  with glare, dark, stamped, and mixed (stamp + tilt + dark + blur). That is 700 images.
- **Labels:** `cards.jsonl` has the exact text of every image, the value of every field and its four
  corners in the picture, so the same set can also train or test a field detector.
- **Split:** people are divided into `dev` (use it to improve the OCR) and `test` (use it only for
  final numbers).
- **Safe to publish:** every card says नमुना / SPECIMEN, has no emblem, government name or photo, and
  its number starts with district code 00, which does not exist.
- **Limits:** the text is computer-printed in four macOS fonts, while many real cards are handwritten
  or typed on old printers. The photo effects are simulated. Results on these cards are therefore
  likely to be better than on real ones. The BS and AD birth dates match only approximately.

### OCR results on the fake cards

```bash
$PY ocr/evaluate_ocr.py --split dev                          # while improving the OCR
$PY ocr/evaluate_ocr.py --split test                         # final numbers only
$PY ocr/evaluate_ocr.py --split test --method v1_cleanup     # what the backend did before
```

25 test people, 350 photos. The new OCR was developed on the 25 dev people only and measured once on
the test people. "Fields" are names, numbers, dates and districts that are exactly right; "number" is the
citizenship number.

| Photo | CER v1 | CER new | Fields v1 | Fields new | Number v1 | Number new |
|---|---|---|---|---|---|---|
| Clean | 2.1 | 1.4 | 92.5 | 96.1 | 78 | 100 |
| Tilt | 3.9 | 5.0 | 87.3 | 93.0 | 68 | 94 |
| Blur | 10.5 | 4.7 | 79.5 | 93.2 | 84 | 96 |
| Glare | 6.5 | 5.6 | 83.9 | 86.2 | 74 | 98 |
| Dark | 62.8 | 1.5 | 28.8 | 93.0 | 42 | 90 |
| Stamp | 10.2 | 2.6 | 69.6 | 88.3 | 2 | 76 |
| Mixed | 64.3 | 16.3 | 20.3 | 77.4 | 2 | 32 |
| **All** | **22.9** | **5.3** | **66.0** | **89.6** | **50.0** | **83.7** |

95% range over people: fields 63.7-68.3 (v1) and 87.2-91.8 (new). Tesseract on the untouched photo: CER 20.1,
fields 70.2, number 48.0, so the v1 cleanup did more harm than good.

What changed (`backend/photoCleanup.py`, `backend/textExtractionFromImgModel.py`):

1. **Even light:** every pixel is compared with the paper around it, instead of one fixed limit for black.
2. **Numbers read again:** each long number is cut out and read twice more with only digits allowed;
   the most confident reading is used. The photo is straightened first, or the cut misses digits.
3. **Stamps removed:** blue and purple ink is found by its colour ratio. The result is only used if at least as
   many words can be read afterwards, which protects blue handwriting.
4. **"Please check this number":** shown when fewer than two readings agree or the confidence is below 75. On the
   test people it caught 44 of 56 wrong numbers (79%), and also marked 76 of 450 right ones (17%).

### District names (added after the table above)

`backend/districtNames.py` compares the word after "District:", "जिल्ला:" or "कार्यालय," with the 77
districts and fixes it when exactly one name is close. Ties (सोल्पा could be रोल्पा or डोल्पा), unreadable
words, old districts and other common spellings stay as they were read. Test people, second and last run:

| | Before | After |
|---|---|---|
| All important fields | 89.6 | **91.4** (95% range 89.2-93.2) |
| District fields together | 86.2 | **91.7** |
| Birth district, English side | 69.7 | 80.6 |

48 words were fixed and none was changed to a wrong district (dev people: 58 and none). A name that was
misread as another real district cannot be noticed. The cards take their districts from the same list, so
the gain may be smaller on real cards.

### Short numbers and amounts (added after the district names)

Wards, days, months and years are now read again too. The two scripts go wrong in different ways, so each
has its own rule (`check_short_number` in `backend/textExtractionFromImgModel.py`):

- **English:** the page reading often takes 1 for 4 (1986 -> 4986). Reading only the number is better, so it replaces
  the first reading when it has the same length, at least two digits and a confidence of 90.
- **Nepali:** a short number alone often loses its १, so nothing is replaced. The whole line is read again in Nepali
  only, and the app warns when it disagrees, or when the number alone disagrees with a confidence of 95.

| Short numbers, 25 test people | Before | After |
|---|---|---|
| Right, English side (700) | 630 | **676** |
| Right, Nepali side (875) | 808 | 808 |
| Misread as another number, and the app warns | 0 | **25 of 30** |
| Not found, or read as letters: no warning possible | | 61 |
| Right, but the app warns anyway | 0 | 117 of 1484 (8%) |

No short number that was right became wrong. The rules were chosen on the dev people (102 -> 41 wrong on the
English side). This was the third run on the test people. It adds about half a second per photo.

**A mistake that this fixed:** reading long numbers again allowed only digits, which turned 1,500.00 into 150000 and
PA1234567 into 1234567. Such numbers now keep their text and are only compared. The cards have no amounts, so
the scores did not show it; `backend/tests/test_number_checks.py` does. The price: some card numbers with
stray letters (0Q-73-39-85435) are no longer repaired. All important fields: 91.4 -> 91.7 (89.7-93.4), citizenship number:
83.7 -> **82.6** (4 numbers lost, all 4 with a warning). Warnings on long numbers: 43 of 59 wrong and 73 of 445 right ones.

Known weaknesses: 16 wrong long numbers got no warning; a number that is not found at all gives no warning either;
black and red stamps are not removed; tilted photos get a little more stray text than before. The
stamp in `make_cards.py` was made see-through during development, because the first version hid the
text in a way real ink does not. All numbers above, also for v1, use the corrected cards.

## 4. Fake vehicle bluebooks

```bash
$PY ocr/make_bluebooks.py          # -> data/ocr_bluebooks/ (needs Google Chrome, about 1 minute)
$PY ocr/evaluate_ocr.py --cards data/ocr_bluebooks --split dev --out runs/ocr/bluebooks/dev
```

50 invented vehicles x 2 pages (`vehicle`, `renewal`) x the same 7 photo effects = 700 images, split into dev and test
like the cards. `ocr/draw.py` has the drawing and the effects for both document types.

- **Cannot pass as real:** नमुना / SPECIMEN on every page, no emblem or government name, lot ०० on the number plate, chassis
  numbers that start with 000, invented companies, and amounts that are not real tax rates.
- **Where the fields come from:** public guides ([Bagmati QR guide](https://nepaliict.com/bagmati-digital-bluebook-qr-code-guide/),
  [renewal guide](https://notarynepal.com/blog/bluebook-renewal-in-nepal)) and the zone and vehicle letters of the older
  [number plates](https://en.wikipedia.org/wiki/Vehicle_registration_plates_of_Nepal). **We found no official blank
  form:** the Nepali labels and the layout are ours, and must be compared with a real bluebook.

First look with the OCR as it is, **dev vehicles only** (the test vehicles have not been used):
CER 9.5, fields 76.2 (72.9-79.3), number plate 83.4. What it shows:

| Field (dev) | Read exactly | Main problem |
|---|---|---|
| Chassis number | 25 | 0 read as O. 40 of 120 wrong ones get no warning, because only the digits are compared |
| Engine number | 54 | 0 read as O, 5 as S, B as 8 |
| Model | 37 | the same |
| Amount | 57 | २३,५००.०० read as २३,५००,००: the marks are wrong more often than the digits |
| Dates (paid, expiry) | 82, 75 | |
| Owner, district, company | 93, 98, 96 | |

The three zeros at the start of every chassis number make that field harder than on a real bluebook.

### Engine numbers, chassis numbers and amounts

- **Engine and chassis numbers** (`backend/vehicleNumbers.py`): the number after the label is read three times more with only
  English capitals and digits, and the reading that comes up most is used. A chassis number of 17 characters never has
  I, O and Q (ISO 3779), so these become 1, 0 and 0. The app warns when no two readings agree, or when the number has
  an O or S, which is often a misread 0 or 5.
- **Amounts and dates** (`fix_marks`): the last group before the point always has three digits, so २३,५००,०० becomes
  २३,५००.००. २०७०|०८|०६ becomes २०७०/०८/०६. Digits are never changed.
- The rules were chosen on the dev vehicles (fields 76.2 -> 82.1). The citizenship cards do not change (dev 92.2).

Test vehicles, old and new code each run once:

| Read exactly (%) | Before | After |
|---|---|---|
| All important fields | 78.3 (74.0-81.6) | **84.5** (80.3-87.6) |
| Chassis number | 17 | **75** |
| Engine number | 57 | **77** |
| Amount | 61 | **81** |
| Dates (paid, expiry) | 84, 76 | 88, 79 |

384 fields became right and 5 became wrong. Of the 85 engine and chassis numbers that are still wrong, 65 get a warning,
2 do not, and for 18 the line with the label was not found. The price: 84 of 265 right ones get a warning too (32%).
Our engine numbers never contain a real O, so on real ones there will be more false warnings.
Still weak: the model name (55), blurred photos (74.9) and very bad photos (69.0).

## 5. Training Tesseract on real printed words (Mozhi)

```bash
$PY ocr/mozhi.py split && $PY ocr/mozhi.py pages
$PY ocr/mozhi.py train --name slow --rate 0.0001 --minutes 60
$PY ocr/mozhi.py export runs/ocr/mozhi/slow/<best>.checkpoint
$PY ocr/mozhi.py score --name ours --model nep=runs/ocr/mozhi/slow/best
```

**Result: much better on books, worse on our documents. The model is not used in the app.**

- **Data:** 200,060 real word images from Hindi and Marathi books (Mozhi, IIIT Hyderabad, CC BY 4.0). No public set
  of real Nepali printed words was found.
- **Own split:** in the official split 723 of 740 Hindi and 874 of 903 Marathi test pages are also training pages.
  Here whole books are kept apart. Words with letters that Nepali does not use are left out of the training.
- **Training:** Google's `tessdata_best` Nepali model, 133,064 words, two learning rates, one hour each. The
  validation books chose 0.0001 over 0.0005; the two were close.

Words read exactly on the test books, scored once (3,000 words per language, only words with letters that Nepali
uses, 95% range over pages):

| | Hindi | Marathi |
|---|---|---|
| Model in the app (`nep` of the conda package) | 74.3 (72.6-75.9) | 80.9 (79.3-82.5) |
| `tessdata_best` nep, the starting point | 70.2 (68.4-71.9) | 73.5 (71.8-75.2) |
| **Trained on Mozhi** | **90.2** (89.0-91.3) | **96.3** (95.4-96.9) |

Important fields read exactly on the fake documents (dev people, 350 photos each, whole app pipeline):

| | Cards | Bluebooks |
|---|---|---|
| Model in the app | **92.2** (90.1-94.2) | **82.1** (78.7-85.3) |
| `tessdata_best` nep | 91.8 | 78.2 |
| Trained on Mozhi | 88.4 (86.0-90.8) | 77.6 (74.2-80.9) |

Trained minus app, over people: cards -3.8 (-5.4 to -2.3), bluebooks -4.4 (-5.5 to -3.5).

What went wrong, from the mistakes:

1. **Spaces are lost.** The training images are single words, so the model never saw a space. Neighbouring words
   joined together: 7 -> 380 on the cards.
2. **Digits get worse.** Few training words have Nepali digits. Words with digits found on the cards: 92.1 -> 87.1%.
3. **Part of the bluebook loss is the starting model.** `tessdata_best` alone already reads the number plate much worse
   (83 -> 57 on the vehicle page).

Limits: the documents are our own fake ones; one training run per learning rate; the Nepali character set of Google's
model has no ऊ, so no training that starts from it can teach that letter.

## Notes for the v2 paper

- v1 Table 3 reports P@5 = 84%, which is impossible for text→image retrieval with one
  relevant image per query (max 20%). The v1 direction/protocol must be stated explicitly
  when comparing.
- v1 reports positive/negative cosine 0.82/0.42; raw CLIP ViT-B/16 cosines on Flickr30K are
  ≈0.32/0.17, so v1 likely used a different scale. Compare margins, not raw values.

## Hardware used

Apple M5, 16 GB unified memory, PyTorch 2.6 MPS backend.
