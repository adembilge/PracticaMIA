from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.auth import confirmed_user_id
from app.documents import DocumentError, read_pdf_bounded

router = APIRouter()


@router.post("/api/documents")
async def read_document(
    request: Request,
    _user_id: UUID = Depends(confirmed_user_id),
) -> dict:
    """The body is the PDF itself. Its text goes back to the browser and is not stored."""
    body = await request.body()
    try:
        return await run_in_threadpool(read_pdf_bounded, body)
    except DocumentError as error:
        raise HTTPException(
            status_code=400, detail={"code": error.code, "message": error.message}
        ) from error
