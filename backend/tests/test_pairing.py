import json
import stat

import pytest
from fastapi.testclient import TestClient

import config
import main
import pairing
from helpers import png, upload

MAC = "http://192.168.1.10:3000"


def device(address="192.168.1.20", url=MAC):
    return TestClient(main.app, url, raise_server_exceptions=False, client=(address, 50000))


@pytest.fixture
def phone(client, monkeypatch):
    """A phone on the same Wi-Fi that is not paired yet."""
    monkeypatch.setattr(pairing, "_code", None)
    return device()


def pair(phone, code):
    return phone.post("/api/pair", data={"code": code})


def wrong(code):
    return f"{(int(code) + 1) % 1_000_000:06d}"


def test_unpaired_phone_can_do_nothing(client, phone):
    doc = upload(client, "card.png", png()).json()
    for method, path in [
        ("GET", "/api/health"),
        ("GET", "/api/files"),
        ("GET", f"/api/files/{doc['public_id']}/content"),
        ("DELETE", f"/api/files/{doc['public_id']}"),
        ("POST", "/api/upload"),
        ("POST", "/api/process-input/1"),
        ("POST", "/api/import-cloudinary"),
        ("GET", "/docs"),
        ("GET", "/openapi.json"),
        ("GET", "/api/pair/"),
        ("GET", "//api/pair"),
    ]:
        assert phone.request(method, path).status_code == 401, path
    assert len(client.get("/api/files").json()["files"]) == 1


def test_every_route_except_pair_needs_a_key(phone):
    for route in main.app.routes:
        for method in route.methods - {"HEAD"}:
            path = route.path.replace("{public_id}", "x").replace("{key}", "1")
            expected = 422 if path == "/api/pair" else 401
            assert phone.request(method, path).status_code == expected, path


def test_paired_phone_works_also_after_a_restart(client, phone, restart):
    doc = upload(client, "card.png", png()).json()
    key = pair(phone, pairing.new_code()).json()["key"]
    phone.headers["Authorization"] = f"Bearer {key}"
    restart()
    files = phone.get("/api/files").json()["files"]
    assert files[0]["url"].startswith(MAC)
    assert phone.get(files[0]["url"]).status_code == 200
    assert phone.delete(f"/api/files/{doc['public_id']}").status_code == 200


def test_code_works_once(phone):
    code = pairing.new_code()
    assert pair(phone, f" {code} ").status_code == 200
    assert pair(phone, code).status_code == 403


def test_wrong_codes_close_pairing(phone):
    code = pairing.new_code()
    replies = [pair(phone, wrong(code)) for _ in range(pairing.MAX_TRIES)]
    assert [r.status_code for r in replies] == [403] * pairing.MAX_TRIES
    assert "Tries left: 4" in replies[0].json()["detail"]
    assert "Too many" in replies[-1].json()["detail"]
    assert pair(phone, code).status_code == 403  # the right code is too late


@pytest.mark.parametrize("code", ["", "०१२३४५", "None", "1" * 5000])
def test_strange_codes_are_refused(phone, code):
    pairing.new_code()
    assert pair(phone, code).status_code in (403, 422)


def test_pairing_is_closed_without_a_code(phone):
    assert pair(phone, "None").status_code == 403


@pytest.mark.parametrize("header", ["", "Bearer", "Bearer ", "Bearer wrong", "Basic {key}", "{key}"])
def test_wrong_keys_are_refused(phone, header):
    key = pair(phone, pairing.new_code()).json()["key"]
    assert phone.get("/api/files", headers={"Authorization": header.format(key=key)}).status_code == 401


def test_only_a_hash_is_saved_and_deleting_the_file_forgets_all(phone):
    first = pair(phone, pairing.new_code()).json()["key"]
    second = pair(phone, pairing.new_code()).json()["key"]
    file = config.DATA_DIR / "paired_devices.json"
    assert first not in file.read_text() and len(json.loads(file.read_text())) == 2
    assert stat.S_IMODE(file.stat().st_mode) == 0o600

    def status(key):
        return phone.get("/api/files", headers={"Authorization": f"Bearer {key}"}).status_code

    assert (status(first), status(second)) == (200, 200)
    file.write_text("damaged")
    assert status(first) == 401
    file.unlink()
    assert status(first) == 401


def test_outside_name_does_not_count_as_this_computer(phone):
    """A tunnel or a hostile website reaches the backend from this computer, but by another name."""
    assert device("127.0.0.1", "http://evil.example").get("/api/files").status_code == 401
    assert device("192.168.1.20", "http://localhost:3000").get("/api/files").status_code == 401
    assert device("127.0.0.1", "http://10.0.2.2:3000").get("/api/files").status_code == 200


@pytest.mark.parametrize("host, expected", [("127.0.0.1", False), ("localhost", False), ("0.0.0.0", True)])
def test_code_is_only_needed_on_the_network(monkeypatch, host, expected):
    monkeypatch.setattr(config, "HOST", host)
    assert pairing.open_to_network() is expected
