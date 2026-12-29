# IntelliDocs-V2: Question Answering over Nepali-English Personal Documents

IntelliDocs reads photos and PDFs of personal documents, answers questions about them and shows
which file and page each answer came from. It has a Flutter app and a FastAPI backend that runs on
your own computer.

V2 is a research upgrade, **in progress**, of our Bachelor of Engineering project at Tribhuvan
University, Purwanchal Campus. Version 1 was published as:

> P. Bhattarai, S. Baral, K. Thapa, R. Chaudhary. *Intelli-Docs: An AI-Powered Personal Document
> Assistant Using RAG and Multimodal Retrieval.* Journal of Engineering Issues and Solutions, 5(2),
> 131-144, 2026. [doi:10.3126/joeis.v5i2.97808](https://doi.org/10.3126/joeis.v5i2.97808)

- [Preprint](docs/preprint/intellidocs-v2-preprint.pdf): goals, first results and research plan
- [App guide](frontend/README.md): where things are in the app and how to find a problem
- [Experiments](research/README.md): how to rebuild and evaluate the router and CLIP models

## 🚀 Features

- **OCR Text Extraction**: Extracts text from scanned images (IDs, certificates) using Pytesseract.
- **Image Retrieval**: Uses OpenAI CLIP for visual document search.
- **Intelligent Search**: Supports natural language queries via RAG + LLMs.
- **Storage**: On your own computer, or on Cloudinary if configured.
- **Mobile Interface**: Flutter-based mobile app for accessibility.

## 🛠 Installation

You need Python 3.12, [Tesseract](https://tesseract-ocr.github.io/tessdoc/Installation.html) with
the `eng`, `hin` and `nep` languages, and Flutter 3.x.

```bash
git clone https://github.com/IamPrashantBhattarai/IntelliDocs-V2.git
cd IntelliDocs-V2/backend
python3.12 -m venv myvenv
myvenv/bin/python -m pip install -r requirements-dev.txt
cp .env.example .env          # then add GROQ_API_KEY
```

The two fine-tuned models are not in git. Train them with the commands in
[research/README.md](research/README.md). Without the router, automatic mode does not work;
without the CLIP weights, image search uses the standard CLIP model.

### Run

```bash
cd backend && myvenv/bin/python main.py     # API on http://localhost:3000, docs at /docs
cd frontend && flutter run                  # in a second terminal
```

- **Android emulator:** `flutter run --dart-define=API_BASE_URL=http://10.0.2.2:3000`
- **Real phone:** set `HOST=0.0.0.0` in `backend/.env` and pass your computer's address, for
  example `--dart-define=API_BASE_URL=http://192.168.1.10:3000`. The backend then prints a 6-digit
  code when it starts; type it in the app once. To forget all phones, delete
  `backend/data/paired_devices.json`. The connection is not encrypted, so only do this on a
  network you trust.

### Settings

All settings are explained in `backend/.env.example`. Files stay on your computer in `backend/data/`
unless the three Cloudinary keys are set. Files on Cloudinary can be opened by anyone who has the
link. `GET /api/health` shows what is configured.

| Without | What happens |
|---|---|
| `GROQ_API_KEY` | Upload and search work; document questions return the closest passages; chat is off |
| Cloudinary keys | Files are stored locally |

### API

| Request | Purpose |
|---|---|
| `POST /api/pair` | Exchange the code for the phone's own key. Other devices need the key for every other request |
| `POST /api/upload` | Add a PDF, TXT, JPG, PNG or WEBP file |
| `GET /api/files` | List files |
| `GET /api/files/{id}/content` | Open a file |
| `DELETE /api/files/{id}` | Delete a file, its text and its search entries |
| `POST /api/process-input/{mode}` | Ask: 0 = automatic, 1 = documents, 2 = images, 3 = chat |
| `POST /api/import-cloudinary` | Add files that are already in the Cloudinary account |
| `GET /api/health` | Show the configuration |

### Tests

```bash
cd backend
myvenv/bin/python -m pytest -m "not integration"   # fast
myvenv/bin/python -m pytest -m integration         # real OCR, embedding, router and CLIP models
cd ../frontend && flutter test
# whole app in a simulator or phone, with the backend running:
flutter test integration_test -d <device id>
```

## 📱 Usage

Upload documents (PDFs, images) and ask natural language questions, for example:

> _"What is the issue date on my citizenship?"_  
> ➜ _"2016-07-25 [1]"_, source: _card.png, page 1_

## 🤝 Branches and Contributing

| Branch | Purpose |
|---|---|
| `test` | Daily work. New changes go here first. |
| `production` | Stable version. Only receives changes from `test`, after all [tests](#tests) pass. |

```bash
git switch test && git pull
git switch -c feature/your-feature     # do your work, run the tests, commit
git push -u origin feature/your-feature
```

Open a pull request into `test`. When `test` is stable, open a pull request from `test` into
`production`.

Never commit real personal documents, `.env` files or API keys: this repository is public.

## 📜 License

MIT License.

## 👥 Team

- Kritika Thapa 
- Prashant Bhattarai 
- Roshan Chaudhary  
- Saurab Baral 

_For queries, use the [GitHub Issues](https://github.com/IamPrashantBhattarai/IntelliDocs-V2/issues) page._

