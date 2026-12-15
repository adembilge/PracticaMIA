import asyncio
import json
import time
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.api.messages import save_turn
from app.main import http_exception_handler
from app.security import SecurityMiddleware
from memory_store import MemoryChatStore
from test_sse import ChunkRpc, _client, _install_context, _patch_quota, _post, parse_sse

OK = {"allowed": True, "reason": "ok"}
QUESTION = "Come rinnovo il permesso di soggiorno?"


def _answers(_messages):
    return "Answer text\nCITATIONS: chunk-1"


def _fails(_messages):
    raise RuntimeError("model down")


def _chat(monkeypatch, store=None, *, title="New chat", complete=_answers, charged=None):
    user_id = uuid4()
    client, store = _client(monkeypatch, user_id, store)
    conv = store.insert_conversation(str(user_id), title)
    _patch_quota(monkeypatch, OK, charged)
    _install_context(monkeypatch, complete=complete, rpc=ChunkRpc())
    return client, store, conv


def _title(store, conv):
    return store.get_conversation(conv["user_id"], conv["id"])["title"]


def test_a_failed_edit_leaves_the_chat_as_it_was(monkeypatch):
    charged: list = []
    client, store, conv = _chat(monkeypatch, title="Kept", complete=_fails, charged=charged)
    rows = [
        store.insert_message(conv["id"], role, f"{role}-{n}", [])
        for n in range(3)
        for role in ("user", "assistant")
    ]

    response = client.post(
        f"/api/conversations/{conv['id']}/messages",
        json={"content": QUESTION, "replaces": rows[0]["id"]},
    )

    assert parse_sse(response.text)[-1][1]["code"] == "upstream"
    assert store.list_messages(conv["id"]) == rows
    assert charged == []


def test_a_failed_delete_after_an_edit_still_sends_the_answer(monkeypatch):
    class Stuck(MemoryChatStore):
        def delete_messages(self, conversation_id, message_ids):
            raise RuntimeError("db")

    client, store, conv = _chat(monkeypatch, Stuck(), title="Kept")
    first = store.insert_message(conv["id"], "user", "old", [])

    response = client.post(
        f"/api/conversations/{conv['id']}/messages",
        json={"content": QUESTION, "replaces": first["id"]},
    )

    assert parse_sse(response.text)[-1][0] == "done"


def test_an_answer_that_cannot_be_saved_is_an_error_and_free(monkeypatch):
    class NoAnswers(MemoryChatStore):
        def insert_message(self, conversation_id, role, content, citations):
            if role == "assistant":
                raise RuntimeError("db")
            return super().insert_message(conversation_id, role, content, citations)

    charged: list = []
    client, _store, conv = _chat(monkeypatch, NoAnswers(), charged=charged)

    events = parse_sse(_post(client, conv["id"], QUESTION).text)

    assert events[-1][0] == "error"
    assert events[-1][1]["code"] == "upstream"
    assert charged == []


def test_a_failed_title_update_does_not_lose_the_answer(monkeypatch):
    class NoTouch(MemoryChatStore):
        def touch(self, conversation_id, title):
            raise RuntimeError("db")

    client, store, conv = _chat(monkeypatch, NoTouch())

    events = parse_sse(_post(client, conv["id"], QUESTION).text)

    assert events[-1][0] == "done"
    assert len(store.list_messages(conv["id"])) == 2


def test_a_quota_check_that_fails_is_an_error_event(monkeypatch):
    client, store, conv = _chat(monkeypatch)

    def reserve(*_args, **_kwargs):
        raise RuntimeError("db")

    monkeypatch.setattr("app.quota.reserve_quota", reserve)

    events = parse_sse(_post(client, conv["id"], QUESTION).text)

    assert [(name, data["code"]) for name, data in events] == [("error", "upstream")]
    assert store.list_messages(conv["id"]) == []


def test_an_unknown_quota_reply_is_not_called_a_full_day(monkeypatch):
    client, _store, conv = _chat(monkeypatch)
    _patch_quota(monkeypatch, {"allowed": False, "reason": None})

    events = parse_sse(_post(client, conv["id"], QUESTION).text)

    assert events[0][1]["code"] == "upstream"


def test_characters_the_database_refuses_are_removed(monkeypatch):
    client, store, conv = _chat(monkeypatch)

    response = client.post(
        f"/api/conversations/{conv['id']}/messages",
        content=json.dumps({"content": "Come rinnovo il permesso\u0000 \ud800?"}),
        headers={"content-type": "application/json"},
    )

    assert parse_sse(response.text)[-1][0] == "done"
    assert store.list_messages(conv["id"])[0]["content"] == "Come rinnovo il permesso �?"


def test_the_document_is_masked_before_the_model_sees_it(monkeypatch):
    seen: list[str] = []

    def complete(messages):
        seen.append(messages[1]["content"])
        return "Answer text\nCITATIONS: chunk-1"

    client, _store, conv = _chat(monkeypatch, complete=complete)

    client.post(
        f"/api/conversations/{conv['id']}/messages",
        json={"content": QUESTION, "document": "Sig. Rossi RSSMRA80A01H501U"},
    )

    assert "RSSMRA80A01H501U" not in seen[0]
    assert "[hidden]" in seen[0]


def test_a_chat_is_named_after_its_first_question_even_if_that_one_failed(monkeypatch):
    client, store, conv = _chat(monkeypatch, complete=_fails)
    _post(client, conv["id"], "Come cambio residenza?")
    _install_context(monkeypatch, complete=_answers, rpc=ChunkRpc())

    _post(client, conv["id"], QUESTION)

    assert _title(store, conv) == "Come cambio residenza?"


def test_an_answered_chat_renamed_to_new_chat_keeps_that_name(monkeypatch):
    client, store, conv = _chat(monkeypatch)
    _post(client, conv["id"], "Come cambio residenza?")
    store.rename_conversation(conv["user_id"], conv["id"], "New chat")

    _post(client, conv["id"], QUESTION)

    assert _title(store, conv) == "New chat"


def test_a_broken_stored_answer_falls_back_to_the_model(monkeypatch):
    client, _store, conv = _chat(monkeypatch)

    def broken(_question):
        raise ValueError("bad page")

    monkeypatch.setattr("app.api.messages.stored_answer", broken)

    assert parse_sse(_post(client, conv["id"], QUESTION).text)[-1][0] == "done"


def test_the_interface_language_reaches_the_agent(monkeypatch):
    seen: list = []

    def answer(*_args, ui_language=None):
        seen.append(ui_language)
        yield ("result", {"answer": "Ok.", "citations": []})

    client, _store, conv = _chat(monkeypatch)
    monkeypatch.setattr("app.api.messages.stream_grounded_answer", answer)

    _post(client, conv["id"], "SPID", accept_language="it-IT,it;q=0.9")
    _post(client, conv["id"], "SPID", accept_language="en-GB")

    assert seen == ["it", "en"]


def test_a_chat_id_that_is_no_uuid_is_not_found(monkeypatch):
    from app.api.conversations import router as conversations_router

    user_id = uuid4()
    client, _store = _client(monkeypatch, user_id)
    client.app.include_router(conversations_router)

    class NoStore:
        def __getattr__(self, name):
            raise AssertionError(f"store.{name} called")

    monkeypatch.setattr("app.api.messages.get_store", lambda: NoStore())
    monkeypatch.setattr("app.api.conversations.get_store", lambda: NoStore())

    for response in (
        client.get("/api/conversations/abc/messages"),
        client.post("/api/conversations/abc/messages", json={"content": "Hi"}),
        client.patch("/api/conversations/abc", json={"title": "x"}),
        client.delete("/api/conversations/abc"),
    ):
        assert response.status_code == 404
        assert response.json() == {"code": "not_found", "message": "Chat not found."}


def test_an_unexpected_error_is_json_with_the_security_headers():
    application = FastAPI()
    application.add_middleware(SecurityMiddleware)

    @application.get("/boom")
    def boom():
        raise RuntimeError("x")

    response = TestClient(application, raise_server_exceptions=False).get("/boom")

    assert response.status_code == 500
    assert response.json() == {"code": "error", "message": "Something went wrong."}
    assert "frame-ancestors" in response.headers["content-security-policy"]


def test_slow_database_calls_do_not_queue_behind_each_other(monkeypatch):
    from app.api.conversations import router
    from app.auth import current_user_id

    class Slow(MemoryChatStore):
        def list_conversations(self, user_id):
            time.sleep(0.5)
            return []

    monkeypatch.setattr("app.api.conversations.get_store", lambda: Slow())
    application = FastAPI()
    application.add_exception_handler(HTTPException, http_exception_handler)
    application.dependency_overrides[current_user_id] = lambda: uuid4()
    application.include_router(router)

    async def five_at_once():
        transport = httpx.ASGITransport(app=application)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await asyncio.gather(*(client.get("/api/conversations") for _ in range(5)))

    started = time.monotonic()
    responses = asyncio.run(five_at_once())

    assert [r.status_code for r in responses] == [200] * 5
    assert time.monotonic() - started < 1.5


def test_stopping_an_edit_does_not_bring_the_old_messages_back(monkeypatch):
    user = uuid4()
    _client_, store = _client(monkeypatch, user)
    conv = store.insert_conversation(str(user), "Kept")
    old = store.insert_message(conv["id"], "user", "old question?", [])
    store.insert_message(conv["id"], "assistant", "old answer", [])
    _patch_quota(monkeypatch, {"allowed": True, "reason": None}, [])
    _install_context(monkeypatch, complete=lambda _m: "Answer", rpc=ChunkRpc())

    turn = save_turn(user, conv["id"], "edited question?", "en", conv, "", old["id"])
    next(turn)
    turn.close()

    assert [row["content"] for row in store.list_messages(conv["id"])] == ["edited question?"]


def test_leaving_while_an_edit_is_refused_keeps_the_old_messages(monkeypatch):
    user = uuid4()
    _client_, store = _client(monkeypatch, user)
    conv = store.insert_conversation(str(user), "Kept")
    old = store.insert_message(conv["id"], "user", "old question?", [])
    store.insert_message(conv["id"], "assistant", "old answer", [])
    _patch_quota(monkeypatch, {"allowed": False, "reason": "user_daily"}, [])

    turn = save_turn(user, conv["id"], "edited question?", "en", conv, "", old["id"])
    assert "quota_user" in next(turn)
    turn.close()

    contents = [row["content"] for row in store.list_messages(conv["id"])]
    assert contents == ["old question?", "old answer"]

def test_a_search_outage_is_an_upstream_error_and_costs_nothing(monkeypatch):
    user = uuid4()
    client, store = _client(monkeypatch, user)
    conv = store.insert_conversation(str(user), "New chat")
    charged: list = []
    _patch_quota(monkeypatch, {"allowed": True, "reason": None}, charged)

    def down(*_args):
        raise RuntimeError("search is down")

    _install_context(monkeypatch, complete=lambda _m: "x", rpc=down)

    events = parse_sse(_post(client, conv["id"], "How do I renew my permit if I work here?").text)

    assert events[-1][0] == "error" and events[-1][1]["code"] == "upstream"
    assert not any(name == "token" for name, _ in events)
    assert charged == []
