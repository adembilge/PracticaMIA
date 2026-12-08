"""Response headers and a request size limit, as plain ASGI so streaming is untouched."""

import re
from uuid import UUID

from app.config import get_settings
from app.documents import MAX_PDF_BYTES

# The largest question is 8,000 characters and an attached document's text 6,000, which stay
# below this together.
MAX_BODY_BYTES = 64 * 1024


# Turnstile, the sign-in CAPTCHA, loads a script and a frame from this origin.
_CAPTCHA = "https://challenges.cloudflare.com"


def _headers() -> list[tuple[bytes, bytes]]:
    connect = " ".join(filter(None, ["'self'", get_settings().supabase_url.rstrip("/")]))
    policy = (
        f"default-src 'self'; script-src 'self' {_CAPTCHA}; frame-src {_CAPTCHA}; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; font-src 'self' data:; "
        f"connect-src {connect}; "
        "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
    )
    return [
        (b"content-security-policy", policy.encode()),
        (b"strict-transport-security", b"max-age=31536000"),
        (b"x-content-type-options", b"nosniff"),
        (b"x-frame-options", b"DENY"),
        (b"referrer-policy", b"strict-origin-when-cross-origin"),
        (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
    ]


_SURROGATES = re.compile("[\ud800-\udfff]")


def storable(text: str) -> str:
    """Without the characters Postgres or UTF-8 refuse."""
    return _SURROGATES.sub("\ufffd", text.replace("\x00", ""))


def is_uuid(value: str) -> bool:
    try:
        UUID(value)
    except ValueError:
        return False
    return True


class SecurityMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = False

        async def send_with_headers(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                message = {**message, "headers": [*message.get("headers", []), *_headers()]}
            await send(message)

        limit = MAX_PDF_BYTES if scope["path"] == "/api/documents" else MAX_BODY_BYTES

        # Read the body here, so an oversized one is refused even without a Content-Length.
        buffered: list[dict] = []
        size = 0
        while True:
            message = await receive()
            buffered.append(message)
            size += len(message.get("body", b""))
            if size > limit:
                await _refuse(
                    send_with_headers,
                    413,
                    b'{"code":"too_large","message":"The request is too large."}',
                )
                return
            if message["type"] != "http.request" or not message.get("more_body"):
                break

        async def replay():
            return buffered.pop(0) if buffered else await receive()

        try:
            await self.app(scope, replay, send_with_headers)
        except Exception:
            # answered here to keep the headers; raised on so that it is still logged
            if not started:
                await _refuse(
                    send_with_headers, 500, b'{"code":"error","message":"Something went wrong."}'
                )
            raise


async def _refuse(send, status: int, body: bytes) -> None:
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json")],
        }
    )
    await send({"type": "http.response.body", "body": body})
