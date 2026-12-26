"""Cloudinary storage against a fake SDK (no account needed)."""
import cloudinary.api
import cloudinary.uploader
import pytest

import config
import documentStore
from helpers import ask, png, text_pdf, upload


class FakeCloudinary:
    def __init__(self):
        self.files = {"image": {}, "raw": {}}

    def upload(self, path, public_id, resource_type, **_):
        with open(path, "rb") as f:
            self.files[resource_type][public_id] = f.read()
        return {"public_id": public_id, "secure_url": self.url(resource_type, public_id)}

    def url(self, resource_type, public_id):
        return f"https://res.cloudinary.com/demo/{resource_type}/{public_id}"

    def destroy(self, public_id, resource_type, **_):
        found = self.files[resource_type].pop(public_id, None)
        return {"result": "ok" if found else "not found"}

    def resources(self, resource_type, next_cursor=0, **_):
        """One file per page, to exercise paging."""
        ids = list(self.files[resource_type])
        page = {"resources": [{"public_id": i, "secure_url": self.url(resource_type, i)} for i in ids[next_cursor:][:1]]}
        if next_cursor + 1 < len(ids):
            page["next_cursor"] = next_cursor + 1
        return page

    def get(self, url, **_):
        resource_type, public_id = url.split("/")[-2:]

        class Response:
            content = self.files[resource_type][public_id]

            def raise_for_status(self):
                pass

        return Response()


@pytest.fixture
def cloud(client, monkeypatch):
    fake = FakeCloudinary()
    for key in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"):
        monkeypatch.setattr(config, key, "test")
    monkeypatch.setattr(cloudinary.uploader, "upload", fake.upload)
    monkeypatch.setattr(cloudinary.uploader, "destroy", fake.destroy)
    monkeypatch.setattr(cloudinary.api, "resources", fake.resources)
    monkeypatch.setattr(documentStore.requests, "get", fake.get)
    return fake


def test_upload_and_delete(client, cloud):
    pdf = upload(client, "a.pdf", text_pdf("Passport number is PA998877 Kathmandu")).json()
    image = upload(client, "b.png", png()).json()
    assert list(cloud.files["raw"]) == [f"{pdf['public_id']}.pdf"]
    assert image["url"].startswith("https://res.cloudinary.com/")
    for doc in (pdf, image):
        assert client.delete(f"/api/files/{doc['public_id']}").status_code == 200
    assert cloud.files == {"image": {}, "raw": {}}


def test_import_reads_every_page_and_file_type(client, cloud):
    # v1 stored PDFs without an extension
    cloud.files["raw"] = {"old1": text_pdf("Passport number is PA998877 Kathmandu"), "old2": b"\x00\xff junk"}
    cloud.files["image"] = {"img1": png("red"), "img2": png("blue")}
    result = client.post("/api/import-cloudinary").json()
    assert result["added"] == 3 and [f["filename"] for f in result["failed"]] == ["old2"]
    assert "PA998877" in ask(client, "passport number").json()["response"]
    assert client.post("/api/import-cloudinary").json()["added"] == 0


def test_failed_upload_leaves_nothing(client, cloud, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("quota exceeded")

    monkeypatch.setattr(cloudinary.uploader, "upload", fail)
    assert upload(client, "b.png", png()).status_code == 502
    assert client.get("/api/files").json() == {"files": []}
    assert not [p for p in config.DATA_DIR.rglob("*") if p.is_file()]


def test_forced_cloudinary_without_keys_is_explained(client, monkeypatch):
    monkeypatch.setattr(config, "STORAGE_BACKEND", "cloudinary")
    response = upload(client, "b.png", png())
    assert response.status_code == 503 and "CLOUDINARY_API_KEY" in response.json()["detail"]
