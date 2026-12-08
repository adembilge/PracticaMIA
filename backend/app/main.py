from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from app.api.account import router as account_router
from app.api.conversations import router as conversations_router
from app.api.documents import router as documents_router
from app.api.messages import router as messages_router
from app.api.sources import router as sources_router
from app.config import get_settings
from app.db import get_supabase
from app.security import SecurityMiddleware

app = FastAPI(title="PracticaMIA", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(SecurityMiddleware)
app.include_router(account_router)
app.include_router(conversations_router)
app.include_router(documents_router)
app.include_router(messages_router)
app.include_router(sources_router)
STATIC_DIR = Path(__file__).resolve().parent / "static"
_NO_ANSWER_PAGE = (
    '<!doctype html><html lang="en"><meta charset="UTF-8"><title>Not found · PracticaMIA</title>'
    '<p>There is no such page. <a href="/answers">Answers to common questions</a></p></html>'
)


def probe_db() -> str:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        return "unconfigured"
    try:
        get_supabase().table("global_usage_daily").select("day").limit(1).execute()
    except Exception:
        return "down"
    return "ok"


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    if isinstance(exc.detail, dict) and "code" in exc.detail:
        return JSONResponse(status_code=exc.status_code, content=exc.detail)
    return JSONResponse(status_code=exc.status_code, content={"code": "error", "message": str(exc.detail)})


@app.get("/api/health")
def health() -> dict[str, str]:
    db = probe_db()
    status = "degraded" if db == "down" else "ok"
    return {"status": status, "db": db}


def register_spa(application: FastAPI) -> None:
    index = STATIC_DIR / "index.html"
    if not index.exists():
        return
    # The request only looks a name up here and never builds a path, so it cannot
    # reach a file outside the folder (such as /proc/self/environ, which holds the keys).
    files = {
        path.relative_to(STATIC_DIR).as_posix(): path
        for path in STATIC_DIR.rglob("*")
        if path.is_file()
    }

    @application.get("/", include_in_schema=False)
    def spa_root():
        return FileResponse(index)

    @application.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse(status_code=404, content={"code": "not_found", "message": "Not found."})
        folder_page = f"{full_path.rstrip('/')}/index.html"
        found = files.get(full_path) or files.get(folder_page)
        # the app has no such route, so the shell would be a blank page answered with 200
        if found is None and full_path.startswith("answers/"):
            return HTMLResponse(_NO_ANSWER_PAGE, status_code=404)
        return FileResponse(found or index)


register_spa(app)
