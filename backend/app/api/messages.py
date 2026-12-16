import json
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict

from app import db as db_mod
from app import quota as quota_mod
from app.agent.graph import stream_grounded_answer
from app.agent.history import trim_history
from app.answers import stored_answer
from app.auth import confirmed_user_id, current_user_id
from app.documents import MAX_DOCUMENT_CHARS, mask_identifiers
from app.security import is_uuid, storable
from app.store import Message, get_store
from app.telemetry import QuestionLog

_QUOTA_IT = "La capacità giornaliera di risposte è esaurita. Riprova domani."
_QUOTA_EN = "The daily answer capacity is used. Try again tomorrow."
_UPSTREAM = "The answer service is unavailable."

_QUOTA_CODES = {
    "user_daily": "quota_user",
    "global_daily": "quota_global",
}

router = APIRouter()
_log = logging.getLogger(__name__)

_MAX_QUESTION_LEN = 8000


class ContentBody(BaseModel):
    content: str
    # text of an attached PDF: used for this answer, never stored
    document: str = ""
    # id of an earlier question: it and everything after it are removed
    replaces: str | None = None
    model_config = ConfigDict(extra="ignore")


def sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def quota_denial_message(accept_language: str | None) -> str:
    if accept_language is not None and accept_language.strip().startswith("it"):
        return _QUOTA_IT
    return _QUOTA_EN


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={"code": "not_found", "message": "Chat not found."},
    )


def _title_from_question(content: str) -> str:
    value = " ".join(content.split())
    return value[:60]


def validate_content(content: str) -> None:
    if not content.strip():
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Question is required."},
        )
    if len(content) > _MAX_QUESTION_LEN:
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Question is too long."},
        )


def validate_document(document: str) -> None:
    if len(document) > MAX_DOCUMENT_CHARS:
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "The document is too long."},
        )


def _coerce_embedding(raw) -> list[float]:
    if isinstance(raw, list):
        return [float(item) for item in raw]
    if isinstance(raw, str):
        return [float(item) for item in json.loads(raw)]
    raise TypeError(f"unexpected embedding type: {type(raw)}")


def _load_profiles(client) -> list[dict]:
    rows = client.table("topic_profiles").select("topic, embedding").execute().data or []
    return [
        {"topic": row["topic"], "embedding": _coerce_embedding(row["embedding"])}
        for row in rows
    ]


def _match_rpc(client):
    def rpc(query_embedding, query_text, topic_filter, match_count):
        result = client.rpc(
            "match_chunks",
            {
                "query_embedding": query_embedding,
                "query_text": query_text,
                "topic_filter": topic_filter,
                "match_count": match_count,
            },
        ).execute()
        return result.data or []

    def previous_part(chunk_id):
        """The passage stored before this one in the same document, or None."""
        chunks = client.table("chunks")
        here = chunks.select("document_id, chunk_index").eq("id", chunk_id).execute().data
        if not here or here[0]["chunk_index"] == 0:
            return None
        found = (
            client.table("chunks")
            .select("id, heading, content")
            .eq("document_id", here[0]["document_id"])
            .eq("chunk_index", here[0]["chunk_index"] - 1)
            .execute()
            .data
        )
        return found[0] if found else None

    rpc.previous_part = previous_part
    return rpc


def build_turn_context() -> dict:
    from app.agent.graph import answer_stream
    from app.rag.embed import shared_embedder

    client = db_mod.get_supabase()
    return {
        "embedder": shared_embedder(),
        "profiles": _load_profiles(client),
        "rpc": _match_rpc(client),
        "complete": answer_stream,
    }


def _jsonable_citations(citations: list) -> list[dict]:
    rendered: list[dict] = []
    for item in citations:
        fetched = item.get("fetched_at", "")
        if fetched is not None and not isinstance(fetched, str):
            fetched = fetched.isoformat()
        row = {
            "chunk_id": item.get("chunk_id", ""),
            "title": item.get("title", ""),
            "url": item.get("url", ""),
            "heading": item.get("heading", ""),
            "fetched_at": "" if fetched is None else fetched,
        }
        for key in ("topic", "passage"):
            if item.get(key):
                row[key] = item[key]
        rendered.append(row)
    return rendered


def save_turn(*args, **kwargs):
    """The events of one turn, followed by its log line."""
    log = QuestionLog()
    try:
        yield from _turn(log, *args, **kwargs)
    except Exception as exc:
        log.failed(exc)
        raise
    finally:
        log.write()


def _quietly(what: str, action) -> None:
    """A step whose failure must not change what the user is told."""
    try:
        action()
    except Exception as exc:
        _log.warning("%s failed: %s", what, type(exc).__name__)


def _checked_answer(content: str):
    try:
        return stored_answer(content)
    except Exception as exc:
        _log.warning("stored answer failed: %s", type(exc).__name__)
        return None


def _turn(
    log: QuestionLog,
    user_id: UUID,
    conversation_id: str,
    content: str,
    accept_language: str | None,
    conv: dict,
    document: str = "",
    replaces: str | None = None,
):
    store = None
    day = quota_mod.rome_today()
    reserved = False
    removed: list[str] = []
    new_question: str | None = None
    # the new wording is on the server: only then may what it replaces go
    asked = False
    try:
        store = get_store()
        prior = store.list_messages(conversation_id)
        rename = conv["title"] == "New chat" and all(row["role"] != "assistant" for row in prior)
        if replaces is not None:
            start = next((i for i, row in enumerate(prior) if row["id"] == replaces), None)
            if start is not None:
                # a chat still named after its first question takes the new wording
                if start == 0 and conv["title"] == _title_from_question(prior[0]["content"]):
                    rename = True
                removed = [row["id"] for row in prior[start:]]
                prior = prior[:start]
        # A retry asks the question that failed again: it is already stored.
        retry = bool(prior) and prior[-1]["role"] == "user" and prior[-1]["content"] == content
        if retry:
            stored = prior[-1]
            prior = prior[:-1]
        first_question = next((row["content"] for row in prior if row["role"] == "user"), content)

        # A checked answer costs no model call. A follow-up or a document changes what is asked.
        ready = None if prior or document else _checked_answer(content)
        if ready is None:
            decision = quota_mod.reserve_quota(
                user_id, day, quota_mod.SupabaseQuotaStore(db_mod.get_supabase())
            )
            if not decision["allowed"]:
                code = _QUOTA_CODES.get(decision["reason"])
                log.outcome = code or "upstream"
                message = quota_denial_message(accept_language) if code else _UPSTREAM
                yield sse("error", {"code": code or "upstream", "message": message})
                return
            reserved = True

        history = trim_history(
            [{"role": row["role"], "content": row["content"]} for row in prior]
        )
        if not retry:
            stored = store.insert_message(conversation_id, "user", content, [])
            new_question = stored["id"]
        asked = True
        # the page needs this id to replace the question later
        yield sse("question", {"id": stored["id"]})

        answer = ""
        citations: list[dict] = []
        free = False
        if ready:
            answer, citations = ready[0], _jsonable_citations(ready[1])
            yield sse("token", {"text": answer})
        else:
            context = build_turn_context()
            asked_in = None
            if accept_language:
                asked_in = "it" if accept_language.strip().lower().startswith("it") else "en"
            for kind, payload in stream_grounded_answer(
                content,
                history,
                context["embedder"],
                log.counted(context["complete"]),
                context["profiles"],
                context["rpc"],
                document,
                ui_language=asked_in,
            ):
                if kind == "token":
                    yield sse("token", {"text": payload})
                elif kind == "result":
                    answer = payload["answer"]
                    citations = _jsonable_citations(payload["citations"])
                    free = payload.get("free", False)
        message = store.insert_message(conversation_id, "assistant", answer, citations)
    # The reader stopped or left: the model call is spent, and an edit they sent stands,
    # so the messages it replaces must not come back.
    except GeneratorExit:
        if removed and asked:
            _quietly("delete", lambda: store.delete_messages(conversation_id, removed))
        raise
    except Exception as exc:
        log.failed(exc)
        if reserved:
            _quietly(
                "quota release",
                lambda: quota_mod.release_quota(
                    user_id, day, quota_mod.SupabaseQuotaStore(db_mod.get_supabase())
                ),
            )
        # a failed edit leaves the chat as it was, so the new wording goes
        if removed and new_question:
            _quietly("cleanup", lambda: store.delete_messages(conversation_id, [new_question]))
        yield sse("error", {"code": "upstream", "message": _UPSTREAM})
        return

    if reserved and free:
        _quietly(
            "quota release",
            lambda: quota_mod.release_quota(
                user_id, day, quota_mod.SupabaseQuotaStore(db_mod.get_supabase())
            ),
        )
    # only now that the new answer is saved do the replaced messages go
    if removed:
        _quietly("delete", lambda: store.delete_messages(conversation_id, removed))
    title = _title_from_question(first_question) if rename else None
    _quietly("touch", lambda: store.touch(conversation_id, title))
    # kept apart, so stored answers do not flatter the response times
    log.outcome = "stored" if ready else "answered"
    yield sse("citations", {"citations": citations})
    yield sse("done", {"message_id": message["id"], "answer": answer})


@router.get("/api/conversations/{conversation_id}/messages")
def list_conversation_messages(
    conversation_id: str,
    user_id: UUID = Depends(current_user_id),
) -> list[Message]:
    if not is_uuid(conversation_id):
        raise _not_found()
    store = get_store()
    if store.get_conversation(str(user_id), conversation_id) is None:
        raise _not_found()
    return store.list_messages(conversation_id)


@router.post("/api/conversations/{conversation_id}/messages")
def post_conversation_message(
    conversation_id: str,
    body: ContentBody,
    request: Request,
    user_id: UUID = Depends(confirmed_user_id),
) -> StreamingResponse:
    content = storable(body.content)
    document = storable(body.document)
    validate_content(content)
    validate_document(document)
    if not is_uuid(conversation_id):
        raise _not_found()
    # masked here too: the page that sends the text is not the only possible sender
    document = mask_identifiers(document)
    store = get_store()
    conv = store.get_conversation(str(user_id), conversation_id)
    if conv is None:
        raise _not_found()
    if body.replaces is not None and not any(
        row["id"] == body.replaces and row["role"] == "user"
        for row in store.list_messages(conversation_id)
    ):
        raise HTTPException(
            status_code=404,
            detail={"code": "not_found", "message": "Question not found."},
        )
    return StreamingResponse(
        save_turn(
            user_id,
            conversation_id,
            content,
            request.headers.get("accept-language"),
            conv,
            document,
            body.replaces,
        ),
        media_type="text/event-stream",
    )
