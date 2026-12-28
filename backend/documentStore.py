"""Uploaded documents: checking, text extraction, storage and semantic search.

Everything is kept in config.DATA_DIR:
    files/<id>.<ext>        original file
    documents/<id>.json     details and extracted text, page by page
    index/<settings>/       FAISS index, rebuilt automatically from documents/ if missing

The id is the SHA-1 of the file content, so uploading the same file twice has no effect.
"""
import hashlib
import json
import logging
import os
import re
import shutil
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pypdfium2 as pdfium
import requests
from langchain_community.vectorstores import FAISS
from langchain_text_splitters import RecursiveCharacterTextSplitter
from PIL import Image

import config
import storage
from errors import AppError, InvalidFileError
from textExtractionFromImgModel import describe_image, read_image

logger = logging.getLogger("documents")
IMAGE_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
IMAGE_EXTENSIONS = set(IMAGE_FORMATS.values())
MIN_PAGE_TEXT = 20  # a PDF page with less text than this is treated as a scan and OCR'd
OCR_DPI = 300


def detect_type(path: Path, filename: str) -> str:
    """Return pdf, txt, jpg, png or webp from the content; the name alone is not trusted."""
    with open(path, "rb") as f:
        head = f.read(1024)
    if not head:
        raise InvalidFileError("The file is empty.")
    if b"%PDF-" in head:
        return "pdf"
    try:
        with Image.open(path) as image:
            image_format = image.format
            image.load()
        if image_format in IMAGE_FORMATS:
            return IMAGE_FORMATS[image_format]
    except Exception:
        pass
    if filename.lower().endswith(".txt"):
        try:
            path.read_text(encoding="utf-8-sig")
            return "txt"
        except UnicodeDecodeError:
            raise InvalidFileError("Text files must be saved as UTF-8.")
    raise InvalidFileError("Only PDF, TXT, JPG, PNG and WEBP files are supported, or the file is damaged.")


def extract_pdf(path: Path) -> List[Dict[str, Any]]:
    try:
        pdf = pdfium.PdfDocument(str(path))
    except pdfium.PdfiumError as e:
        raise InvalidFileError("The PDF is damaged or password-protected.") from e
    try:
        if len(pdf) > config.MAX_PDF_PAGES:
            raise InvalidFileError(f"The PDF has {len(pdf)} pages; the limit is {config.MAX_PDF_PAGES}.")
        pages = []
        for number, page in enumerate(pdf, start=1):
            text = page.get_textpage().get_text_bounded().strip()
            result = {"page": number, "text": text, "method": "text"}
            if len(text) < MIN_PAGE_TEXT:
                scan = read_image(page.render(scale=OCR_DPI / 72).to_pil())
                if len(scan["text"]) > len(text):
                    result = {"page": number, "method": "ocr", **scan}
            pages.append(result)
        return pages
    finally:
        pdf.close()


def extract_document(path: Path, ext: str) -> Tuple[List[Dict[str, Any]], str, List[str]]:
    """Return (pages, image caption, warnings).

    Pages read by OCR also have "unsure_numbers": numbers the user should compare with the photo.
    """
    if ext == "pdf":
        return extract_pdf(path), "", []
    if ext == "txt":
        text = path.read_text(encoding="utf-8-sig").strip()
        return [{"page": 1, "text": text, "method": "text"}], "", []
    caption, warnings = "", []
    page = {"page": 1, "method": "ocr", **read_image(path)}
    if config.ENABLE_CAPTIONS:
        # A caption only helps search, so a failed model download must not block the upload.
        try:
            caption = "; ".join(dict.fromkeys(describe_image(str(path))))
        except Exception as e:
            logger.warning("Captioning failed: %s", e)
            warnings.append("The image description could not be created.")
    return [page], caption, warnings


def load_embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings

    return HuggingFaceEmbeddings(model_name=config.TEXT_EMBEDDING_MODEL)


class DocumentStore:
    def __init__(self):
        self.documents_dir = config.DATA_DIR / "documents"
        self.documents_dir.mkdir(parents=True, exist_ok=True)
        # Vectors depend on these settings, so each combination gets its own index.
        name = f"{config.TEXT_EMBEDDING_MODEL}-{config.CHUNK_SIZE}-{config.CHUNK_OVERLAP}"
        self.index_dir = config.DATA_DIR / "index" / re.sub(r"[^\w.-]+", "_", name)
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP
        )
        self._write_lock = threading.Lock()  # one upload, delete or import at a time
        self._index_lock = threading.RLock()
        self._embeddings = None
        self._index: Optional[FAISS] = None
        self._index_ready = False
        self.documents: Dict[str, Dict[str, Any]] = {}
        for path in self.documents_dir.glob("*.json"):
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
                self.documents[doc["id"]] = doc
            except (ValueError, KeyError) as e:
                logger.error("Skipping unreadable document record %s: %s", path.name, e)

    # ---- reading ------------------------------------------------------------------
    def list(self) -> List[Dict[str, Any]]:
        return sorted(self.documents.copy().values(), key=lambda d: d["created_at"], reverse=True)

    def get(self, doc_id: str) -> Optional[Dict[str, Any]]:
        return self.documents.get(doc_id)

    def images(self) -> Dict[str, Path]:
        """Local path of every image, for the photo search index."""
        return {
            d["id"]: storage.local_file(d["id"], d["ext"])
            for d in self.list()
            if d["ext"] in IMAGE_EXTENSIONS
        }

    # ---- adding and removing --------------------------------------------------------
    def add(self, path: Path, filename: str, remote: Optional[Dict[str, str]] = None):
        """Check, read, store and index one file. Returns (document, created).

        `remote` is given when the file is already in Cloudinary and must not be re-uploaded.
        """
        filename = Path(filename.replace("\\", "/")).name or "document"
        ext = detect_type(path, filename)
        doc_id = hashlib.sha1(path.read_bytes()).hexdigest()
        with self._write_lock:
            if doc_id in self.documents:
                return self.documents[doc_id], False
            pages, caption, warnings = extract_document(path, ext)
            if not any(p["text"] for p in pages):
                warnings.append("No readable text was found, so questions about this file cannot be answered.")
            local = storage.keep_local_copy(path, doc_id, ext)
            try:
                if remote:
                    url, remote_id = remote["url"], remote["remote_id"]
                    stored_in = "cloudinary"
                else:
                    active = storage.get_storage()
                    url, remote_id = active.save(local, doc_id, ext)
                    stored_in = active.name
            except Exception:
                local.unlink(missing_ok=True)
                raise
            doc = {
                "id": doc_id,
                "filename": filename,
                "ext": ext,
                "url": url,
                "remote_id": remote_id,
                "storage": stored_in,
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "pages": pages,
                "caption": caption,
                "warnings": warnings,
            }
            self._write_record(doc)
            self.documents[doc_id] = doc
            self._sync_index()
            return doc, True

    def delete(self, doc_id: str) -> bool:
        with self._write_lock:
            doc = self.documents.get(doc_id)
            if doc is None:
                return False
            if doc["storage"] == "cloudinary":
                storage.CloudinaryStorage().delete(doc["remote_id"], doc["ext"])
            (self.documents_dir / f"{doc_id}.json").unlink(missing_ok=True)
            storage.local_file(doc_id, doc["ext"]).unlink(missing_ok=True)
            del self.documents[doc_id]
            self._sync_index()
            return True

    def import_from_cloudinary(self) -> Dict[str, Any]:
        """Add files that are already in the Cloudinary account (for example from v1)."""
        known = {d["remote_id"] for d in self.list() if d["storage"] == "cloudinary"}
        added, failed = 0, []
        for remote in storage.CloudinaryStorage().remote_files():
            if remote["remote_id"] in known:
                continue
            name = remote["url"].rsplit("/", 1)[-1]
            handle, temp_name = tempfile.mkstemp()
            os.close(handle)
            temp = Path(temp_name)
            try:
                response = requests.get(remote["url"], timeout=60)
                response.raise_for_status()
                temp.write_bytes(response.content)
                _, created = self.add(temp, name, remote=remote)
                added += created
            except (AppError, requests.RequestException) as e:
                logger.error("Could not import %s: %s", name, e)
                failed.append({"filename": name, "error": str(e)})
            finally:
                temp.unlink(missing_ok=True)
        return {"added": added, "failed": failed}

    def _write_record(self, doc: Dict[str, Any]) -> None:
        # Write to a temporary file first, so a crash cannot leave half a record.
        target = self.documents_dir / f"{doc['id']}.json"
        temp = target.with_suffix(".tmp")
        temp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        temp.replace(target)

    # ---- semantic search --------------------------------------------------------------
    def _chunks(self, doc: Dict[str, Any]) -> List[Dict[str, Any]]:
        chunks = [
            {"text": text, "metadata": {"doc_id": doc["id"], "page": page["page"]}}
            for page in doc["pages"]
            for text in self.splitter.split_text(page["text"])
        ]
        if doc["caption"]:
            text = f"Image description: {doc['caption']}"
            chunks.append({"text": text, "metadata": {"doc_id": doc["id"], "page": 1}})
        return chunks

    def _load_index(self) -> None:
        if self._embeddings is None:
            self._embeddings = load_embeddings()
        if self.index_dir.exists():
            try:
                # Pickle is safe here: only this program writes to DATA_DIR.
                self._index = FAISS.load_local(
                    str(self.index_dir), self._embeddings, allow_dangerous_deserialization=True
                )
            except Exception as e:
                logger.warning("Search index is unreadable and will be rebuilt: %s", e)
                self._index = None
        self._index_ready = True

    def _sync_index(self) -> None:
        """Make the index match the documents: add what is missing, drop what was deleted."""
        with self._index_lock:
            if not self._index_ready:
                self._load_index()
            entries = self._index.docstore._dict if self._index else {}
            stale = [key for key, e in entries.items() if e.metadata["doc_id"] not in self.documents]
            indexed = {e.metadata["doc_id"] for e in entries.values()}
            new = [c for d in self.list() if d["id"] not in indexed for c in self._chunks(d)]
            if not stale and not new:
                return
            if stale and len(stale) == len(entries):
                self._index = None
            elif stale:
                self._index.delete(stale)
            if new:
                texts, metadatas = [c["text"] for c in new], [c["metadata"] for c in new]
                if self._index:
                    self._index.add_texts(texts, metadatas)
                else:
                    self._index = FAISS.from_texts(texts, self._embeddings, metadatas)
            if self._index:
                self._index.save_local(str(self.index_dir))
            else:
                shutil.rmtree(self.index_dir, ignore_errors=True)

    def search(self, query: str, k: Optional[int] = None) -> List[Dict[str, Any]]:
        """Best matching passages: [{text, page, distance, document}], closest first."""
        if not self.documents:
            return []
        with self._index_lock:
            if not self._index_ready:
                self._sync_index()
            if self._index is None:
                return []
            hits = self._index.similarity_search_with_score(query, k=k or config.RETRIEVAL_K)
        return [
            {
                "text": hit.page_content,
                "page": hit.metadata["page"],
                "distance": float(distance),
                "document": self.documents[hit.metadata["doc_id"]],
            }
            for hit, distance in hits
            if hit.metadata["doc_id"] in self.documents
        ]


_store: Optional[DocumentStore] = None
_store_lock = threading.Lock()


def get_store() -> DocumentStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = DocumentStore()
    return _store
