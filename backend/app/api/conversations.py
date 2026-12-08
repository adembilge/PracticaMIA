from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.auth import current_user_id
from app.search import excerpt, search_pattern
from app.security import is_uuid, storable
from app.store import Conversation, get_store

router = APIRouter()


class TitleBody(BaseModel):
    title: str
    model_config = ConfigDict(extra="ignore")


class ChangeBody(BaseModel):
    title: str | None = None
    pinned: bool | None = None
    model_config = ConfigDict(extra="ignore")


class SearchBody(BaseModel):
    query: str = Field(min_length=2, max_length=100)


def clean_title(title: str) -> str:
    value = " ".join(storable(title).split())
    if not value:
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Title is required."},
        )
    if len(value) > 60:
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Title is too long."},
        )
    return value


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=404,
        detail={"code": "not_found", "message": "Chat not found."},
    )


@router.post("/api/conversations", status_code=201)
def create_conversation(
    body: TitleBody,
    user_id: UUID = Depends(current_user_id),
) -> Conversation:
    store = get_store()
    title = clean_title(body.title)
    return store.insert_conversation(str(user_id), title)


@router.get("/api/conversations")
def list_conversations(
    user_id: UUID = Depends(current_user_id),
) -> list[Conversation]:
    store = get_store()
    return store.list_conversations(str(user_id))


# a POST, so that what is searched for stays out of access logs
@router.post("/api/conversations/search")
def search_conversations(
    body: SearchBody,
    user_id: UUID = Depends(current_user_id),
) -> list[dict[str, str]]:
    """One excerpt for each chat with a matching message, from the newest match."""
    pattern = search_pattern(body.query)
    if not pattern:
        return []
    hits: dict[str, dict[str, str]] = {}
    for row in get_store().search_messages(str(user_id), pattern):
        chat = row["conversation_id"]
        found = None if chat in hits else excerpt(row["content"], pattern)
        if found:
            hits[chat] = {"conversation_id": chat, **found}
    return list(hits.values())


@router.patch("/api/conversations/{conversation_id}")
def change_conversation(
    conversation_id: str,
    body: ChangeBody,
    user_id: UUID = Depends(current_user_id),
) -> Conversation:
    if not is_uuid(conversation_id):
        raise _not_found()
    store = get_store()
    if body.title is None and body.pinned is None:
        raise HTTPException(
            status_code=400,
            detail={"code": "bad_request", "message": "Nothing to change."},
        )
    title = None if body.title is None else clean_title(body.title)
    updated = None
    if title is not None:
        updated = store.rename_conversation(str(user_id), conversation_id, title)
        if updated is None:
            raise _not_found()
    if body.pinned is not None:
        updated = store.pin_conversation(str(user_id), conversation_id, body.pinned)
    if updated is None:
        raise _not_found()
    return updated


@router.delete("/api/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: str,
    user_id: UUID = Depends(current_user_id),
) -> None:
    if not is_uuid(conversation_id):
        raise _not_found()
    store = get_store()
    if not store.delete_conversation(str(user_id), conversation_id):
        raise _not_found()