# Test plan: reading real Nepali documents

**Status:** draft, 29 December 2026. This plan is committed before any real document is collected or read.
Later changes are listed at the end with the date and the reason; the original text is not rewritten.

## Question

How much does reading accuracy drop from our fake documents to real Nepali documents, and why?

The fake documents and the rules that correct reading mistakes were made by the same person, so the scores on
them (91.7% of the important citizenship card fields, 84.5% for bluebooks) cannot answer this.

## What we collect

- Citizenship cards and vehicle bluebooks from 20-30 adults, each with a signed consent form.
- Every document that is offered and allowed is used. Old, worn and handwritten ones are not left out.
- Two photos of each page with a normal phone: one taken carefully, one taken quickly. No editing.
- For each document we note: type, printed or handwritten or mixed, year of issue, phone model, visible damage.

A photo is only left out if the document is not fully in the picture or the person withdraws. We report how many
were left out and why.

## Correct answers

1. The researcher types the fields from the document itself, before seeing what the OCR reads.
2. A second person does the same for at least one in five documents, without seeing the first answers.
3. Differences are settled by looking at the document. We report how often the two disagreed.
4. A field that a person cannot read is marked `unreadable` and is not scored. We report how many there were.

## What we measure

| Measure | Meaning |
|---|---|
| **Fields read exactly** (main result) | Names, numbers, dates and districts that are completely right |
| Number read exactly | Citizenship number, or number plate |
| Wrong numbers with a warning | How often the app says "please check" when a number is wrong |
| Right numbers with a warning | How often it warns without need |

Only the fields are typed, not every word on the page, so there is no character error rate for real documents.

The code is `research/ocr/evaluate_ocr.py`, the same rules as for the fake documents. We give a 95% range by drawing
people, not photos, again (bootstrap), because photos of the same person are alike.

## What we compare

1. The OCR in the app, at the commit written below.
2. The version 1 cleanup.
3. Tesseract without any cleanup.
4. Tesseract trained on Mozhi, if that model is finished before the first real photo is read.

Results are also given separately for printed and handwritten documents, for careful and quick photos, and for each
field. These groups are small, so they are descriptions and not proof.

## Rules

- Commit to test: `[fill in before reading the first real photo]`
- Each system reads the photos once. Nothing is changed after seeing the results and then measured again on them.
- All four systems are reported, including any that do worse than expected.
- If the OCR is improved later with these documents, they stop being test data and new ones are needed.

## Handling the documents

- Photos and typed answers stay in `research/data/real_documents/` on one computer. The folder is never committed.
- Nothing is sent to Groq, Cloudinary or any other service. The photos are read by the evaluation script, not
  uploaded in the app.
- File names use a code (`P01`). The list of names and codes is kept on paper with the consent forms.
- Everything is deleted on the date promised in the consent form.
- Before collecting: ask the supervisor or college whether ethics approval is needed.

## Limits we already know

- 20-30 people, mostly friends and relatives, do not represent Nepal. The range will be wide.
- One researcher built the system and types the answers. The second person reduces this problem but does not remove it.

## Changes

None yet.
