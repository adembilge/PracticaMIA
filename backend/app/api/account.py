from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from app.auth import current_user_id
from app.db import get_supabase

router = APIRouter()

# the most rows the database API returns for one request
_PAGE = 1000


def _every_row(query) -> list[dict]:
    rows: list[dict] = []
    while True:
        page = query().range(len(rows), len(rows) + _PAGE - 1).execute().data or []
        rows += page
        if len(page) < _PAGE:
            return rows

@router.get("/api/account/export")
def export_account(user_id: UUID = Depends(current_user_id)) -> dict:
    client = get_supabase()
    chats = _every_row(
        lambda: client.table("conversations")
        .select("title, created_at, updated_at, messages(role, content, citations, created_at)")
        .eq("user_id", str(user_id))
        .order("created_at")
    )
    for chat in chats:
        chat["messages"].sort(key=lambda message: message["created_at"])
    usage = _every_row(
        lambda: client.table("usage_daily")
        .select("day, request_count")
        .eq("user_id", str(user_id))
        .order("day")
    )
    return {"chats": chats, "questions_per_day": usage}


@router.delete("/api/account", status_code=204)
def delete_account(user_id: UUID = Depends(current_user_id)) -> None:
    # chats, messages and usage go with the user: their foreign keys cascade
    try:
        get_supabase().auth.admin.delete_user(str(user_id))
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "upstream", "message": "The account could not be deleted."}) from exc
