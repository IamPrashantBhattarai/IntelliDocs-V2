"""Where original files are kept: this machine (default) or Cloudinary.

Both classes share the same small interface, so the rest of the backend does not care
which one is active:
    save(path, doc_id, ext) -> (url, remote_id)
    delete(remote_id, ext)
    remote_files() -> [{"remote_id", "url"}]
"""
import logging
import shutil
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Tuple

import config
from errors import NotConfiguredError, UpstreamError

logger = logging.getLogger("storage")
RAW_EXTENSIONS = {"pdf", "txt"}  # Cloudinary "raw" files; everything else is an image


def local_file(doc_id: str, ext: str) -> Path:
    return config.DATA_DIR / "files" / f"{doc_id}.{ext}"


class LocalStorage:
    name = "local"

    def save(self, path: Path, doc_id: str, ext: str) -> Tuple[str, str]:
        # The API adds its own address in front, so links work from emulators and phones.
        return f"/api/files/{doc_id}/content", doc_id

    def delete(self, remote_id: str, ext: str) -> None:
        pass  # the local copy is removed by the document store

    def remote_files(self) -> List[Dict[str, str]]:
        return []


class CloudinaryStorage:
    name = "cloudinary"

    def __init__(self):
        if not config.cloudinary_configured():
            raise NotConfiguredError(
                "Cloudinary storage needs CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY and "
                "CLOUDINARY_API_SECRET in backend/.env."
            )
        config.configure_cloudinary()

    @staticmethod
    def _resource_type(ext: str) -> str:
        return "raw" if ext in RAW_EXTENSIONS else "image"

    def save(self, path: Path, doc_id: str, ext: str) -> Tuple[str, str]:
        import cloudinary.uploader

        resource_type = self._resource_type(ext)
        # Raw files need the extension in their id, otherwise the download has no type.
        public_id = f"{doc_id}.{ext}" if resource_type == "raw" else doc_id
        try:
            result = cloudinary.uploader.upload(
                str(path), public_id=public_id, resource_type=resource_type, timeout=60
            )
        except Exception as e:
            raise UpstreamError(f"Cloudinary upload failed: {e}") from e
        return result["secure_url"], result["public_id"]

    def delete(self, remote_id: str, ext: str) -> None:
        import cloudinary.uploader

        try:
            result = cloudinary.uploader.destroy(
                remote_id, resource_type=self._resource_type(ext), invalidate=True
            )
        except Exception as e:
            raise UpstreamError(f"Cloudinary delete failed: {e}") from e
        if result.get("result") not in ("ok", "not found"):
            raise UpstreamError(f"Cloudinary delete failed: {result}")

    def remote_files(self) -> List[Dict[str, str]]:
        """Every file in the account (v1 read only the first 100 and never listed PDFs)."""
        import cloudinary.api

        files = []
        try:
            for resource_type in ("image", "raw"):
                cursor = None
                while True:
                    options = {"next_cursor": cursor} if cursor else {}
                    page = cloudinary.api.resources(
                        type="upload", resource_type=resource_type, max_results=500, **options
                    )
                    files += [
                        {"remote_id": r["public_id"], "url": r["secure_url"]}
                        for r in page.get("resources", [])
                    ]
                    cursor = page.get("next_cursor")
                    if not cursor:
                        break
        except Exception as e:
            raise UpstreamError(f"Could not list Cloudinary files: {e}") from e
        return files


def use_cloudinary() -> bool:
    if config.STORAGE_BACKEND not in ("auto", "local", "cloudinary"):
        raise NotConfiguredError("STORAGE_BACKEND must be auto, local or cloudinary.")
    if config.STORAGE_BACKEND == "auto":
        return config.cloudinary_configured()
    return config.STORAGE_BACKEND == "cloudinary"


@lru_cache(maxsize=1)
def get_storage():
    storage = CloudinaryStorage() if use_cloudinary() else LocalStorage()
    logger.info("File storage: %s", storage.name)
    return storage


def keep_local_copy(source: Path, doc_id: str, ext: str) -> Path:
    target = local_file(doc_id, ext)
    target.parent.mkdir(parents=True, exist_ok=True)
    if source != target:
        shutil.copyfile(source, target)
    return target
