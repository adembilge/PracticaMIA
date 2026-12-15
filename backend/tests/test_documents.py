from io import BytesIO
from uuid import uuid4

import pypdf
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.agent.graph import stream_grounded_answer
from app.api.documents import router
from app.auth import current_user_id
from app.documents import (
    CUT_MARK,
    MAX_DOCUMENT_CHARS,
    MAX_PDF_BYTES,
    DocumentError,
    mask_identifiers,
    read_pdf,
)
from app.main import http_exception_handler
from app.security import MAX_BODY_BYTES, SecurityMiddleware


def _pdf(*pages: str) -> bytes:
    """A minimal PDF with one line of Helvetica text per page."""
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 20 700 Td ({text}) Tj ET" if text else ""
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    out = BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n{body}\nendobj\n".encode())
    start = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n".encode())
    out.write(f"startxref\n{start}\n%%EOF".encode())
    return out.getvalue()


def test_reads_the_text_of_every_page():
    result = read_pdf(_pdf("Convocazione in Questura", "Portare il passaporto"))

    assert "Convocazione in Questura" in result["text"]
    assert "Portare il passaporto" in result["text"]
    assert result["pages"] == 2
    assert result["truncated"] is False


def test_long_text_is_cut_and_marked():
    result = read_pdf(_pdf("parola " * 1500))

    assert len(result["text"]) == MAX_DOCUMENT_CHARS
    assert result["text"].endswith("the rest was left out.]")
    assert result["truncated"] is True


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (b"\xff\xd8\xff a photo", "not_pdf"),
        (b"%PDF-1.4 broken", "unreadable"),
        (_pdf(""), "no_text"),
    ],
)
def test_refuses_what_it_cannot_read(body, code):
    with pytest.raises(DocumentError) as caught:
        read_pdf(body)
    assert caught.value.code == code


def test_password_protected_pdf_is_unreadable():
    writer = pypdf.PdfWriter(clone_from=BytesIO(_pdf("segreto")))
    writer.encrypt("password", algorithm="RC4-128")
    out = BytesIO()
    writer.write(out)

    with pytest.raises(DocumentError) as caught:
        read_pdf(out.getvalue())
    assert caught.value.code == "unreadable"


@pytest.mark.parametrize(
    "value",
    [
        "RSSMRA85T10A562S",
        "YA1234567",
        "I12345678",
        "IT60X0542811101000000123456",
        "IT60 X054 2811 1010 0000 0123 456",
        "mario.rossi@example.com",
    ],
)
def test_identifiers_are_masked(value):
    assert mask_identifiers(f"Dato: {value}.") == "Dato: [hidden]."


def test_dates_fees_and_law_numbers_stay():
    text = "Entro il 12/03/2027 pagare 70,46 euro, D.lgs. 286/1998, art. 5, Mod. 209."
    assert mask_identifiers(text) == text


def _client() -> TestClient:
    application = FastAPI()
    application.add_middleware(SecurityMiddleware)
    application.add_exception_handler(HTTPException, http_exception_handler)
    application.dependency_overrides[current_user_id] = lambda: uuid4()
    application.include_router(router)
    return TestClient(application)


def test_upload_returns_the_text():
    response = _client().post("/api/documents", content=_pdf("Appuntamento il lunedi"))

    assert response.status_code == 200
    assert response.json()["text"] == "Appuntamento il lunedi"


def test_upload_may_be_larger_than_other_requests():
    body = _pdf("Ciao") + b" " * (MAX_BODY_BYTES * 2)

    assert _client().post("/api/documents", content=body).status_code == 200


def test_upload_over_the_file_limit_is_refused():
    response = _client().post("/api/documents", content=b"x" * (MAX_PDF_BYTES + 1))

    assert response.status_code == 413


def test_upload_error_carries_a_code():
    response = _client().post("/api/documents", content=b"not a pdf")

    assert response.status_code == 400
    assert response.json()["code"] == "not_pdf"


def test_upload_needs_sign_in():
    application = FastAPI()
    application.include_router(router)

    response = TestClient(application).post("/api/documents", content=_pdf("Ciao"))

    assert response.status_code == 401


class _Embedder:
    def __init__(self) -> None:
        self.queries: list[str] = []

    def embed_query(self, query: str) -> list[float]:
        self.queries.append(query)
        return [1.0, 0.0]


def test_document_joins_the_search_and_the_prompt():
    embedder = _Embedder()
    texts: list[str] = []
    prompts: list[list[dict]] = []

    def rpc(_embedding, query_text, _topic_filter, _match_count):
        texts.append(query_text)
        return []

    def complete(messages):
        prompts.append(messages)
        return "The letter asks you to go to the Questura.\nCITATIONS:"

    question = "What does this letter ask me to do?"
    events = list(
        stream_grounded_answer(
            question, [], embedder, complete, [], rpc, "Convocazione in Questura"
        )
    )

    # no official passage matched, yet the letter is still explained instead of the portal reply
    assert events[-1][1] == {
        "answer": "The letter asks you to go to the Questura.",
        "citations": [],
    }
    # searched both ways: the question alone and with the opening of the letter
    assert question in embedder.queries
    assert f"{question}\nConvocazione in Questura" in embedder.queries
    # the full-text search keeps to the question
    assert set(texts) == {question}
    assert "DOCUMENT\nConvocazione in Questura" in prompts[0][1]["content"]
    assert "not an official source" in prompts[0][0]["content"]


def test_a_document_is_sent_to_the_model_once():
    calls: list[int] = []

    def complete(_messages):
        calls.append(1)
        return """Ok.
CITATIONS:
REFINE: rinnovo permesso"""

    list(
        stream_grounded_answer(
            "What does this letter say?", [], _Embedder(), complete, [], lambda *_: [], "Testo"
        )
    )

    assert len(calls) == 1


def test_official_passages_come_from_the_question_and_the_document():
    def chunk(name: str) -> dict:
        return {
            "id": name,
            "content": name,
            "heading": "",
            "url": f"https://example.com/{name}",
            "title": name,
            "topic": "genel",
            "fetched_at": "2026-11-01",
            "cosine_similarity": 0.8,
        }

    class MarkingEmbedder:
        def embed_query(self, query: str) -> list[float]:
            return [0.0, 1.0] if "Questura" in query else [1.0, 0.0]

    def rpc(embedding, *_args):
        names = ("letter1", "letter2") if embedding[1] else ("spid1", "spid2")
        return [chunk(name) for name in names]

    prompts: list[str] = []

    def complete(messages):
        prompts.append(messages[1]["content"])
        return "Ok."

    list(
        stream_grounded_answer(
            "How do I apply for SPID?", [], MarkingEmbedder(), complete, [], rpc, "Questura"
        )
    )

    found = [line for line in prompts[0].splitlines() if line.startswith("id: ")]
    assert found == ["id: spid1", "id: letter1", "id: spid2"]


def test_long_passages_are_shortened_next_to_a_document():
    passage = {
        "id": "one",
        "content": "x" * 11000,
        "heading": "",
        "url": "https://example.com",
        "title": "Tabella",
        "topic": "genel",
        "fetched_at": "2026-11-01",
        "cosine_similarity": 0.8,
    }
    prompts: list[str] = []

    def complete(messages):
        prompts.append(messages[1]["content"])
        return "Ok."

    list(
        stream_grounded_answer(
            "What does this letter say?",
            [],
            _Embedder(),
            complete,
            [],
            lambda *_: [dict(passage)],
            "Testo",
        )
    )

    assert "x" * 2500 in prompts[0]
    assert "x" * 2501 not in prompts[0]


@pytest.mark.parametrize(("document", "noted"), [("Testo" + CUT_MARK, True), ("Testo", False)])
def test_a_partly_read_document_is_said_so_under_the_answer(document, noted):
    events = list(
        stream_grounded_answer(
            "What is the deposit in this contract?",
            [],
            _Embedder(),
            lambda _messages: "Not stated here.",
            [],
            lambda *_: [],
            document,
        )
    )

    answer = events[-1][1]["answer"]
    assert ("Only the first part" in answer) is noted
    # the streamed text and the stored answer agree
    assert "".join(payload for kind, payload in events if kind == "token") == answer


def test_a_reply_is_searched_and_answered_with_its_question():
    embedder = _Embedder()
    texts: list[str] = []
    prompts: list[list[dict]] = []

    def rpc(_embedding, query_text, _topic_filter, _match_count):
        texts.append(query_text)
        return []

    def complete(messages):
        prompts.append(messages)
        return "Ok.\nCITATIONS:"

    history = [
        {"role": "user", "content": "How do I register for health care?"},
        {"role": "assistant", "content": "Are you an EU citizen?"},
    ]
    list(stream_grounded_answer("Nein", history, embedder, complete, [], rpc, "Testo"))

    assert "How do I register for health care?\nNein" in embedder.queries
    assert set(texts) == {"How do I register for health care?"}
    assert "Write in English." in prompts[0][0]["content"]
    assert prompts[0][1]["content"].endswith("QUESTION\nNein")



@pytest.mark.parametrize(
    "value",
    [
        "CA00000AA",
        "YA 1234567",
        "RSS MRA 80A01 H501U",
        "DE89 3704 0044 0532 0130 00",
        "GB29NWBK60161331926819",
    ],
)
def test_hides_identifiers_written_in_other_ways(value):
    assert mask_identifiers(f"Dato: {value}.") == "Dato: [hidden]."


@pytest.mark.parametrize(
    "text",
    [
        "protocollo PR1234567",
        "Prot. n. PR 1234567",
        "il contributo e di a 1234567 euro",
        "PERMESSO DI SOGGIORNO PER LAVORO SUBORDINATO",
    ],
)
def test_keeps_what_only_looks_like_an_identifier(text):
    assert mask_identifiers(text) == text
