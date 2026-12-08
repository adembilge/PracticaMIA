from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import current_user_id
from app.db import get_supabase

router = APIRouter()

SOURCE_COLUMNS = "id,name,topic,batch,portal_url,last_crawled_at,status"


class SourceRow(BaseModel):
    id: str
    name: str
    topic: str
    batch: str
    portal_url: str
    last_crawled_at: str | None
    status: str


class Passage(BaseModel):
    content: str


@router.get("/api/sources")
async def list_sources(_user_id: UUID = Depends(current_user_id)) -> list[SourceRow]:
    client = get_supabase()
    result = client.table("sources").select(SOURCE_COLUMNS).execute()
    rows = result.data or []
    return [SourceRow.model_validate(row) for row in rows]


@router.get("/api/sources/passages/{chunk_id}")
async def read_passage(chunk_id: UUID, _user_id: UUID = Depends(current_user_id)) -> Passage:
    """The official text behind a citation. A recrawl of a changed page gives it a new id."""
    client = get_supabase()
    result = client.table("chunks").select("content").eq("id", str(chunk_id)).limit(1).execute()
    if not result.data:
        raise HTTPException(
            status_code=404,
            detail={"code": "not_found", "message": "Passage not found."},
        )
    return Passage.model_validate(result.data[0])
