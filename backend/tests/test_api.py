import json

import pytest

import config
import documentStore
import freewillModel
import main
import textRetrievalModel
from errors import NotConfiguredError
from helpers import ask, png, text_pdf, upload


# ---- files -----------------------------------------------------------------------
def test_upload_list_open_delete(client):
    body = upload(client, "note.txt", b"My blood group is O positive.").json()
    assert body["message"] == "File uploaded and processed successfully"
    listed = client.get("/api/files").json()["files"]
    assert [(f["filename"], f["format"]) for f in listed] == [("note.txt", "txt")]
    assert listed[0]["url"].startswith("http://localhost:3000/")
    assert client.get(listed[0]["url"]).content == b"My blood group is O positive."

    assert client.delete(f"/api/files/{body['public_id']}").status_code == 200
    assert client.get("/api/files").json() == {"files": []}
    assert client.get(listed[0]["url"]).status_code == 404
    assert client.delete(f"/api/files/{body['public_id']}").status_code == 404
    assert not [p for p in config.DATA_DIR.rglob("*") if p.is_file()]


def test_same_file_twice_is_stored_once(client):
    first = upload(client, "a.txt", b"same content")
    second = upload(client, "b.txt", b"same content")
    assert second.json()["message"] == "This file was already uploaded"
    assert (first.json()["already_uploaded"], second.json()["already_uploaded"]) == (False, True)
    assert second.json()["public_id"] == first.json()["public_id"]
    assert len(client.get("/api/files").json()["files"]) == 1


@pytest.mark.parametrize(
    "name, data",
    [
        ("empty.txt", b""),
        ("fake.png", b"this is not an image"),
        ("program.exe", b"MZ\x00\x01\xff"),
        ("binary.txt", b"\xff\xfe\x00\x81"),
        ("broken.pdf", b"%PDF-1.4 nothing here"),
        ("cut.png", png(size=(300, 300))[:120]),
    ],
)
def test_bad_files_are_rejected_and_leave_nothing(client, name, data):
    response = upload(client, name, data)
    assert response.status_code == 422 and response.json()["detail"]
    assert client.get("/api/files").json() == {"files": []}
    assert not [p for p in config.DATA_DIR.rglob("*") if p.is_file()]


def test_type_comes_from_content_not_name(client):
    assert upload(client, "photo.pdf", png()).json()["format"] == "png"


def test_upload_size_limit(client, monkeypatch):
    monkeypatch.setattr(config, "MAX_UPLOAD_MB", 1)
    assert upload(client, "big.txt", b"a" * (1024 * 1024 + 1)).status_code == 413


@pytest.mark.parametrize("name", ["../../evil.txt", "..\\..\\evil.txt"])
def test_filename_cannot_escape_the_data_folder(client, name):
    assert upload(client, name, b"hello").json()["filename"] == "evil.txt"
    files = list((config.DATA_DIR / "files").iterdir())
    assert len(files) == 1 and "evil" not in files[0].name


def test_only_local_websites_may_call_the_api(client):
    def allowed(origin):
        return client.get("/api/files", headers={"Origin": origin}).headers.get("access-control-allow-origin")

    assert allowed("http://localhost:51234") == "http://localhost:51234"
    assert allowed("https://evil.example") is None
    assert allowed("http://localhost.evil.example") is None


# ---- questions about documents -----------------------------------------------------
@pytest.fixture
def llm(monkeypatch):
    """Stand-in for Groq: records prompts and returns `llm.reply`."""

    class FakeLLM:
        reply, prompts = "", []

    fake = FakeLLM()
    fake.prompts = []

    def chat(prompt):
        fake.prompts.append(prompt)
        return fake.reply

    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(textRetrievalModel, "chat_with_groq", chat)
    monkeypatch.setattr(main, "chat_with_groq", chat)
    return fake


def test_answer_cites_file_and_page(client, llm):
    upload(client, "papers.pdf", text_pdf("The cat sleeps all day long", "Passport number is PA998877 issued Kathmandu"))
    llm.reply = "It is PA998877 [1]."
    body = ask(client, "passport number").json()
    assert body["model"] == "text_retrieval" and body["response"] == "It is PA998877 [1]."
    assert [(s["filename"], s["page"]) for s in body["sources"]] == [("papers.pdf", 2)]
    assert "PA998877" in body["sources"][0]["snippet"]
    assert "[1] (papers.pdf, page 2)" in llm.prompts[0]


def test_uncited_answer_has_no_sources(client, llm):
    upload(client, "note.txt", b"Blood group O positive")
    llm.reply = "That was not found in the documents."
    assert ask(client, "passport number").json()["sources"] == []


@pytest.mark.parametrize(
    "answer, expected",
    [("a [1] b [3]", [1, 3]), ("a [1, 2]", [1, 2]), ("a 【2】", [2]), ("a [9]", []), ("ward [no. 4]", []), ("none", [])],
)
def test_citation_parsing(answer, expected):
    assert textRetrievalModel.cited_numbers(answer, 4) == expected


@pytest.mark.parametrize(
    "answer, expected",
    [("a [2]", "a [1]"), ("a 【4】 b [2, 4]", "a [2] b [1][2]"), ("year [2024] [2]", "year [2024] [1]"), ("none", "none")],
)
def test_citations_are_renumbered_from_one(answer, expected):
    cited = textRetrievalModel.cited_numbers(answer, 4)
    assert textRetrievalModel.renumber_citations(answer, cited) == expected


@pytest.mark.parametrize(
    "answer, expected",
    [
        ("Your number is 00-23-52-47597 [1].", ["00-23-52-47597"]),
        ("तपाईंको नम्बर ००-२३-५२-४७५९७ हो [1]।", ["००-२३-५२-४७५९७"]),
        ("It is 00 - 23 - 52 - 47597", ["00 - 23 - 52 - 47597"]),
        ("Ward 11 00-23-52-47597", ["00-23-52-47597"]),
        ("You were born in 1976 [1].", []),  # another number on the same page, which was read well
    ],
)
def test_answer_with_a_hard_to_read_number_asks_for_a_check(client, llm, monkeypatch, answer, expected):
    scan = {"text": "Citizenship No ००-२३-५२-४७५९७ born 1976", "unsure_numbers": ["००-२३-५२-४७५९७"]}
    monkeypatch.setattr(documentStore, "read_image", lambda image: scan)
    upload(client, "card.png", png())
    llm.reply = answer
    assert ask(client, "citizenship no").json()["numbers_to_check"] == expected


@pytest.mark.parametrize(
    "answer, expected",
    [
        ("जन्म मिति २०१४/११/२० हो [1]।", ["२०"]),  # only the day was hard to read
        ("Born on 2014-11-20 [1].", ["20"]),
        ("Ward 8 [1].", ["8"]),  # printed as ०८
        ("The fee is 1,250 [1].", ["1,250"]),
        ("Number 00-20-34-00688 [1].", []),  # 20 is only a part of this number
        ("Born in 2014, month 11 [1].", []),
    ],
)
def test_short_unsure_numbers(client, llm, monkeypatch, answer, expected):
    scan = {"text": "मिति २०१४ ११ २० वडा ०८ fee 1,250", "unsure_numbers": ["२०", "०८", "1,250"]}
    monkeypatch.setattr(documentStore, "read_image", lambda image: scan)
    upload(client, "card.png", png())
    llm.reply = answer
    assert ask(client, "जन्म मिति").json()["numbers_to_check"] == expected


@pytest.mark.parametrize(
    "answer, expected",
    [
        ("Chassis number: 000XP16H2WN487605 [1].", ["000XP16H2WN487605"]),
        ("**000xp16h2wn487605** [1]", ["000xp16h2wn487605"]),
        ("Engine number 45VB8H262386 [1].", []),  # this one was read well
    ],
)
def test_unsure_chassis_number(client, llm, monkeypatch, answer, expected):
    scan = {"text": "chassis 000XP16H2WN487605 engine 45VB8H262386", "unsure_numbers": ["000XP16H2WN487605"]}
    monkeypatch.setattr(documentStore, "read_image", lambda image: scan)
    upload(client, "bluebook.png", png())
    llm.reply = answer
    assert ask(client, "chassis number").json()["numbers_to_check"] == expected


def test_short_unsure_number_of_another_document_is_ignored():
    def hit(unsure):
        return {"page": 1, "document": {"pages": [{"page": 1, "unsure_numbers": unsure}]}}

    hits = [hit([]), hit(["11", "00-23-52-47597"])]
    assert textRetrievalModel.numbers_to_check("Ward 11 [1].", hits, cited=[1]) == []
    assert textRetrievalModel.numbers_to_check("Ward 11 [2].", hits, cited=[2]) == ["11"]
    assert textRetrievalModel.numbers_to_check("It is 00-23-52-47597 [1].", hits, cited=[1]) == ["00-23-52-47597"]


def test_without_groq_key_documents_are_still_searchable(client):
    upload(client, "note.txt", b"Blood group O positive")
    body = ask(client, "blood group").json()
    assert "GROQ_API_KEY" in body["response"] and "O positive" in body["response"]
    assert body["passages_only"] is True and body["sources"][0]["format"] == "txt"


def test_question_before_any_upload(client):
    assert "uploaded yet" in ask(client, "blood group").json()["response"]


def test_documents_survive_restart_and_deleted_ones_are_forgotten(client, restart):
    keep = upload(client, "keep.txt", b"Blood group O positive").json()
    drop = upload(client, "drop.txt", b"Locker code 4455").json()
    restart()
    client.delete(f"/api/files/{drop['public_id']}")
    restart()
    sources = ask(client, "locker code").json()["sources"]
    assert {s["public_id"] for s in sources} == {keep["public_id"]}


def test_lost_or_damaged_index_is_rebuilt(client, restart):
    upload(client, "note.txt", b"Blood group O positive")
    next((config.DATA_DIR / "index").rglob("index.pkl")).write_bytes(b"garbage")
    restart()
    assert "O positive" in ask(client, "blood group").json()["response"]


def test_scanned_pdf_pages_are_read_with_ocr(client):
    upload(client, "scan.pdf", text_pdf("", "This page already has selectable text"))
    pages = documentStore.get_store().list()[0]["pages"]
    assert [p["method"] for p in pages] == ["ocr", "text"]


def test_image_without_text_gives_a_warning(client, monkeypatch):
    monkeypatch.setattr(documentStore, "read_image", lambda image: {"text": "", "unsure_numbers": []})
    assert "No readable text" in upload(client, "sky.png", png("blue")).json()["warnings"][0]


def test_failed_caption_does_not_block_upload(client, monkeypatch):
    def fail(path):
        raise OSError("no internet")

    monkeypatch.setattr(config, "ENABLE_CAPTIONS", True)
    monkeypatch.setattr(documentStore, "describe_image", fail)
    response = upload(client, "card.png", png())
    assert response.status_code == 200 and "description" in response.json()["warnings"][0]


# ---- routing, images, chat -----------------------------------------------------------
def test_auto_mode_uses_the_router(client, llm, monkeypatch):
    llm.reply = "hello"
    monkeypatch.setattr(main, "predict_category", lambda text: "freewill")
    assert ask(client, "hi", key=0).json() == {"model": "freewill", "response": "hello"}


def test_image_mode_returns_links(client, monkeypatch):
    doc = upload(client, "card.png", png()).json()

    class FakeRetriever:
        def search(self, query, images, top_k):
            return [(doc_id, 0.3) for doc_id in images]

    monkeypatch.setattr("imageRetrievalModel.get_retriever", FakeRetriever)
    body = ask(client, "my card", key=2).json()
    assert body["response"] == [doc["url"]] and body["results"][0]["filename"] == "card.png"


def test_image_mode_without_images(client):
    assert ask(client, "my card", key=2).json()["response"] == "No images have been uploaded yet."


def test_errors_have_real_status_codes(client, monkeypatch):
    assert ask(client, "  ").status_code == 400
    assert ask(client, "hi", key=9).status_code == 400
    missing_key = ask(client, "hi", key=3)
    assert missing_key.status_code == 503 and "GROQ_API_KEY" in missing_key.json()["detail"]

    class BrokenLLM:
        def invoke(self, messages):
            raise RuntimeError("model_decommissioned")

    monkeypatch.setattr(freewillModel, "get_llm", BrokenLLM)
    failed = ask(client, "hi", key=3)
    assert failed.status_code == 502 and "model_decommissioned" in failed.json()["detail"]


def test_missing_router_model_is_explained(client, monkeypatch, tmp_path):
    import classificationModel

    classificationModel._load_router.cache_clear()
    monkeypatch.setattr(config, "ROUTER_MODEL_PATH", tmp_path / "none")
    with pytest.raises(NotConfiguredError):
        classificationModel.predict_category("hi")


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["llm_configured"] is False and body["storage"] == "local"
    json.dumps(body)
