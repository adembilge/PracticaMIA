from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from app.auth import current_user_id
from app.db import get_supabase

router = APIRouter()

@router.get("/api/account/export")
async def export_account(user_id: UUID = Depends(current_user_id)) -> dict:
    client = get_supabase()
    chats = (
        client.table("conversations")
        .select("title, created_at, updated_at, messages(role, content, citations, created_at)")
        .eq("user_id", str(user_id))
        .order("created_at")
        .execute()
        .data
        or []
    )
    for chat in chats:
        chat["messages"].sort(key=lambda message: message["created_at"])
    usage = (
        client.table("usage_daily")
        .select("day, request_count")
        .eq("user_id", str(user_id))
        .order("day")
        .execute()
        .data
        or []
    )
    return {"chats": chats, "questions_per_day": usage}

@router.delete("/api/account", status_code=204)
async def delete_account(user_id: UUID = Depends(current_user_id)) -> None:
    client = get_supabase()
    client.table("conversations").delete().eq("user_id", str(user_id)).execute()
    client.table("usage_daily").delete().eq("user_id", str(user_id)).execute()
    try:
        client.auth.admin.delete_user(str(user_id))
    except Exception as exc:
        raise HTTPException(status_code=502, detail={"code": "upstream", "message": "The account could not be deleted."}) from exc
