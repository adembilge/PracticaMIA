import threading
import time
from collections import deque
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException
from jwt import PyJWK

from app.config import get_settings

_CACHE: dict[str, tuple[float, dict]] = {}
_FRESH = 600.0
_RETRY_AFTER = 60.0
# unknown key ids come from anyone, so they may only force a fetch this often
_FORCE_EVERY = 30.0
_FORCED: dict[str, float] = {}
_RATE_LIMIT = 60
_RATE_WINDOW = 60.0
_HITS: dict[UUID, deque] = {}
_HITS_LOCK = threading.Lock()
UNAUTHORIZED = HTTPException(status_code=401, detail={"code": "unauthorized", "message": "Sign in again."})
UNCONFIRMED = HTTPException(
    status_code=403, detail={"code": "unconfirmed", "message": "Confirm your email address first."}
)
# an address once confirmed stays so: asked once per user and process
_CONFIRMED: set[UUID] = set()


def _jwks(refresh: bool = False) -> dict:
    import httpx
    settings = get_settings()
    url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
    cached = _CACHE.get(url)
    now = time.time()
    if cached:
        if refresh and now - _FORCED.get(url, 0.0) >= _FORCE_EVERY:
            _FORCED[url] = now
        elif now - cached[0] < _FRESH:
            return cached[1]
    try:
        response = httpx.get(url, timeout=10)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("keys"), list):
            raise ValueError("not a key set")
    except (httpx.HTTPError, ValueError) as exc:
        if cached:
            # keys rarely change: keep the old ones and try again in a while
            _CACHE[url] = (now - _FRESH + _RETRY_AFTER, cached[1])
            return cached[1]
        raise HTTPException(
            status_code=503,
            detail={"code": "upstream", "message": "Sign-in could not be checked. Try again."},
        ) from exc
    _CACHE[url] = (now, payload)
    return payload


def check_rate(user_id: UUID, now: float) -> None:
    """Per signed-in user and per process, which is enough for a single instance."""
    with _HITS_LOCK:
        hits = _HITS.setdefault(user_id, deque())
        while hits and now - hits[0] >= _RATE_WINDOW:
            hits.popleft()
        if len(hits) >= _RATE_LIMIT:
            raise HTTPException(
                status_code=429,
                detail={"code": "rate_limited", "message": "Too many requests. Wait a minute."},
            )
        hits.append(now)


def decode_access_token(token: str, jwks: dict, issuer: str | None = None) -> UUID:
    try:
        header = jwt.get_unverified_header(token)
        keys = [item for item in jwks["keys"] if item.get("kid") == header.get("kid")]
        if not keys:
            raise UNAUTHORIZED
        jwk = PyJWK.from_dict(keys[0])
        payload = jwt.decode(
            token,
            jwk.key,
            algorithms=[keys[0].get("alg") or jwk.algorithm_name],
            audience="authenticated",
            issuer=issuer,
            options={"require": ["exp", "sub"]},
        )
        return UUID(payload["sub"])
    except HTTPException:
        raise
    except Exception as exc:
        raise UNAUTHORIZED from exc


def _key_set_for(token: str) -> dict:
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as exc:
        raise UNAUTHORIZED from exc
    jwks = _jwks()
    if any(item.get("kid") == kid for item in jwks["keys"]):
        return jwks
    # signing keys were rotated since the set was fetched
    return _jwks(refresh=True)


# not async: fetching the keys blocks, so this runs in the thread pool
def current_user_id(authorization: Annotated[str | None, Header()] = None) -> UUID:
    if not authorization or not authorization.startswith("Bearer "):
        raise UNAUTHORIZED
    token = authorization.removeprefix("Bearer ").strip()
    base = get_settings().supabase_url.rstrip("/")
    user_id = decode_access_token(token, _key_set_for(token), f"{base}/auth/v1" if base else None)
    check_rate(user_id, time.monotonic())
    return user_id


def email_confirmed(user_id: UUID) -> bool:
    """Asked of Supabase: the token does not say it, and the user can change user_metadata."""
    from app.db import get_supabase

    user = get_supabase().auth.admin.get_user_by_id(str(user_id)).user
    return bool(user and user.email_confirmed_at)


# for the routes that spend the shared daily capacity: questions and documents
def confirmed_user_id(user_id: Annotated[UUID, Depends(current_user_id)]) -> UUID:
    if user_id in _CONFIRMED:
        return user_id
    try:
        confirmed = email_confirmed(user_id)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "upstream", "message": "Sign-in could not be checked. Try again."},
        ) from exc
    if not confirmed:
        raise UNCONFIRMED
    _CONFIRMED.add(user_id)
    return user_id
