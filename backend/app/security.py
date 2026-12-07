"""Response headers and a request size limit, as plain ASGI so streaming is untouched."""

from app.config import get_settings

# The largest question is 8,000 characters, which stays well below this even when escaped.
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


class SecurityMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                message = {**message, "headers": [*message.get("headers", []), *_headers()]}
            await send(message)

        # Read the body here, so an oversized one is refused even without a Content-Length.
        buffered: list[dict] = []
        size = 0
        while True:
            message = await receive()
            buffered.append(message)
            size += len(message.get("body", b""))
            if size > MAX_BODY_BYTES:
                await _too_large(send_with_headers)
                return
            if message["type"] != "http.request" or not message.get("more_body"):
                break

        async def replay():
            return buffered.pop(0) if buffered else await receive()

        await self.app(scope, replay, send_with_headers)


async def _too_large(send) -> None:
    body = b'{"code":"too_large","message":"The request is too large."}'
    await send(
        {
            "type": "http.response.start",
            "status": 413,
            "headers": [(b"content-type", b"application/json")],
        }
    )
    await send({"type": "http.response.body", "body": body})
