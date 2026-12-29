"""IntelliDocs HTTP API. Run with `python main.py`; interactive docs are at /docs."""
import logging
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

import config
import pairing
import storage
from classificationModel import predict_category
from documentStore import get_store
from errors import AppError
from freewillModel import chat_with_groq
from imageRetrievalModel import image_retrieval
from textRetrievalModel import answer_question

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("intellidocs")

app = FastAPI(title="IntelliDocs API", version="2.0")


@app.middleware("http")
async def only_paired_devices(request: Request, call_next):
    """Runs before every request. Only /api/pair is open to devices that are not paired yet."""
    if request.url.path != "/api/pair" and not pairing.is_allowed(request):
        return JSONResponse(status_code=401, content={"detail": "This device is not paired with the backend."})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=config.CORS_ORIGIN_REGEX,
    allow_methods=["*"],
    allow_headers=["*"],
)

MODEL_BY_KEY = {1: "text_retrieval", 2: "image_retrieval", 3: "freewill"}
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "txt": "text/plain; charset=utf-8",
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}

# The endpoints are plain `def` on purpose: OCR and the models are slow, and FastAPI runs
# such functions in worker threads so other requests are not blocked.


@app.exception_handler(AppError)
def handle_app_error(request: Request, error: AppError) -> JSONResponse:
    logger.warning("%s %s: %s", request.method, request.url.path, error)
    return JSONResponse(status_code=error.status_code, content={"detail": str(error)})


def absolute_url(request: Request, url: str) -> str:
    """Local files have relative links; complete them with the address the client used."""
    return str(request.base_url).rstrip("/") + url if url.startswith("/") else url


def describe(request: Request, doc: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "public_id": doc["id"],
        "filename": doc["filename"],
        "url": absolute_url(request, doc["url"]),
        "format": doc["ext"],
        "pages": len(doc["pages"]),
        "created_at": doc["created_at"],
        "warnings": doc["warnings"],
    }


@app.post("/api/pair")
def pair_device(code: str = Form(...)) -> Dict[str, str]:
    """Exchange the code shown by the backend for this device's own key."""
    return {"key": pairing.pair(code)}


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "documents": len(get_store().list()),
        "storage": "cloudinary" if storage.use_cloudinary() else "local",
        "llm_configured": bool(config.GROQ_API_KEY),
        "groq_model": config.GROQ_MODEL,
        "router_model_found": config.ROUTER_MODEL_PATH.exists(),
        "clip_finetuned_found": config.CLIP_FINETUNED_PATH.exists(),
        "tesseract_found": bool(config.TESSERACT_CMD),
        "device": config.get_device(),
    }


@app.get("/api/files")
def list_files(request: Request) -> Dict[str, Any]:
    return {"files": [describe(request, doc) for doc in get_store().list()]}


@app.get("/api/files/{public_id}/content")
def file_content(public_id: str) -> FileResponse:
    doc = get_store().get(public_id)
    path = storage.local_file(public_id, doc["ext"]) if doc else None
    if path is None or not path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(
        path,
        media_type=MEDIA_TYPES[doc["ext"]],
        filename=doc["filename"],
        content_disposition_type="inline",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@app.delete("/api/files/{public_id}")
def delete_file(public_id: str) -> Dict[str, str]:
    if not get_store().delete(public_id):
        raise HTTPException(status_code=404, detail="File not found")
    return {"message": "File deleted", "public_id": public_id}


@app.post("/api/upload")
def upload_file(request: Request, file: UploadFile = File(...)) -> Dict[str, Any]:
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    handle, temp_name = tempfile.mkstemp()
    temp = Path(temp_name)
    try:
        size = 0
        with os.fdopen(handle, "wb") as out:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > limit:
                    raise HTTPException(
                        status_code=413, detail=f"The file is larger than {config.MAX_UPLOAD_MB} MB."
                    )
                out.write(chunk)
        doc, created = get_store().add(temp, file.filename or "document")
    finally:
        temp.unlink(missing_ok=True)
    message = "File uploaded and processed successfully" if created else "This file was already uploaded"
    return {"message": message, "already_uploaded": not created, **describe(request, doc)}


@app.post("/api/import-cloudinary")
def import_cloudinary() -> Dict[str, Any]:
    """Index files that are already in the Cloudinary account. Can take several minutes."""
    return get_store().import_from_cloudinary()


@app.post("/api/process-input/{key}")
def process_input(request: Request, key: int, text_prompt: Optional[str] = Form(None)) -> Dict[str, Any]:
    """key: 0 = choose automatically, 1 = ask documents, 2 = find images, 3 = chat."""
    prompt = (text_prompt or "").strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="text_prompt is required")
    if key != 0 and key not in MODEL_BY_KEY:
        raise HTTPException(status_code=400, detail=f"Invalid key {key}; use 0-3")
    model = predict_category(prompt) if key == 0 else MODEL_BY_KEY[key]

    if model == "text_retrieval":
        result = answer_question(prompt)
        sources = [{**s, "url": absolute_url(request, s["url"])} for s in result["sources"]]
        return {
            "model": model,
            "response": result["answer"],
            "sources": sources,
            "passages_only": result.get("passages_only", False),
            "numbers_to_check": result.get("numbers_to_check", []),
        }
    if model == "image_retrieval":
        results = [{**r, "url": absolute_url(request, r["url"])} for r in image_retrieval(prompt)]
        response = [r["url"] for r in results] or "No images have been uploaded yet."
        return {"model": model, "response": response, "results": results}
    return {"model": model, "response": chat_with_groq(prompt)}


if __name__ == "__main__":
    import uvicorn

    if pairing.open_to_network():
        print(f"\n  Pairing code for a new phone: {pairing.new_code()}  (works once)\n", flush=True)
    uvicorn.run(app, host=config.HOST, port=config.PORT)
