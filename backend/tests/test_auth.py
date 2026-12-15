import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from app.auth import decode_access_token

def _jwks_for(private_key, kid="test-key"):
    public = private_key.public_key().public_numbers()
    e = public.e.to_bytes(3, "big")
    n = public.n.to_bytes((public.n.bit_length() + 7) // 8, "big")
    def b64(raw: bytes) -> str:
        import base64
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()
    return {"keys": [{"kty": "RSA", "kid": kid, "use": "sig", "alg": "RS256", "n": b64(n), "e": b64(e)}]}

def test_decode_returns_sub():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    user_id = str(uuid4())
    token = jwt.encode(
        {"sub": user_id, "aud": "authenticated", "exp": int(time.time()) + 60},
        key, algorithm="RS256", headers={"kid": "test-key"},
    )
    assert str(decode_access_token(token, _jwks_for(key))) == user_id

def test_decode_rejects_other_key():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    token = jwt.encode(
        {"sub": str(uuid4()), "aud": "authenticated", "exp": int(time.time()) + 60},
        other, algorithm="RS256", headers={"kid": "test-key"},
    )
    with pytest.raises(HTTPException) as caught:
        decode_access_token(token, _jwks_for(key))
    assert caught.value.status_code == 401

def test_missing_header_is_401():
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from app.auth import current_user_id
    from app.main import http_exception_handler

    application = FastAPI()
    application.add_exception_handler(HTTPException, http_exception_handler)

    @application.get("/who")
    def who():
        return {"id": str(current_user_id(authorization=None))}

    response = TestClient(application).get("/who")
    assert response.status_code == 401
    assert response.json() == {"code": "unauthorized", "message": "Sign in again."}


def _confirmed_route(monkeypatch, confirmed):
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from app import auth
    from app.main import http_exception_handler

    asked = []

    def email_confirmed(user_id):
        asked.append(user_id)
        if isinstance(confirmed, Exception):
            raise confirmed
        return confirmed

    monkeypatch.setattr(auth, "email_confirmed", email_confirmed)
    application = FastAPI()
    application.add_exception_handler(HTTPException, http_exception_handler)
    user = uuid4()
    application.dependency_overrides[auth.current_user_id] = lambda: user

    @application.post("/ask")
    def ask(user_id=auth.Depends(auth.confirmed_user_id)):
        return {"id": str(user_id)}

    return TestClient(application), asked


def test_an_unconfirmed_address_cannot_ask(monkeypatch):
    client, _asked = _confirmed_route(monkeypatch, False)
    response = client.post("/ask")
    assert response.status_code == 403
    assert response.json()["code"] == "unconfirmed"


def test_a_confirmed_address_is_checked_once(monkeypatch):
    client, asked = _confirmed_route(monkeypatch, True)
    assert client.post("/ask").status_code == 200
    assert client.post("/ask").status_code == 200
    assert len(asked) == 1


def test_a_failed_check_is_not_taken_as_confirmed(monkeypatch):
    client, _asked = _confirmed_route(monkeypatch, RuntimeError("auth down"))
    response = client.post("/ask")
    assert response.status_code == 503
    assert response.json()["code"] == "upstream"


@pytest.mark.parametrize("confirmed_at,expected", [("2026-12-01T10:00:00Z", True), (None, False)])
def test_confirmation_is_read_from_the_account(monkeypatch, confirmed_at, expected):
    from types import SimpleNamespace
    import app.auth as auth
    from app import db

    user = SimpleNamespace(email_confirmed_at=confirmed_at)
    admin = SimpleNamespace(get_user_by_id=lambda _uid: SimpleNamespace(user=user))
    # the autouse fixture replaced email_confirmed: this test reads the real one
    monkeypatch.undo()
    monkeypatch.setattr(db, "get_supabase", lambda: SimpleNamespace(auth=SimpleNamespace(admin=admin)))
    assert auth.email_confirmed(uuid4()) is expected
