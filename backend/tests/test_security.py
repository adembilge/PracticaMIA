import time
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from fastapi.testclient import TestClient
from test_auth import _jwks_for

from app.auth import check_rate, decode_access_token
from app.main import app


def test_responses_carry_security_headers():
    headers = TestClient(app).get("/api/health").headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "camera=()" in headers["permissions-policy"]
    assert headers["strict-transport-security"].startswith("max-age=")


def test_api_documentation_is_off():
    client = TestClient(app)
    for path in ("/openapi.json", "/docs", "/redoc"):
        response = client.get(path)
        assert "swagger" not in response.text.lower()
        assert '"openapi"' not in response.text


def test_oversized_body_is_refused():
    response = TestClient(app).post("/api/conversations", content=b"x" * 70_000)
    assert response.status_code == 413
    assert response.json()["code"] == "too_large"


def test_rate_limit_per_user():
    user = uuid4()
    for _ in range(60):
        check_rate(user, 100.0)
    with pytest.raises(HTTPException) as caught:
        check_rate(user, 100.0)
    assert caught.value.status_code == 429
    check_rate(user, 161.0)


def test_token_from_another_issuer_is_refused():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    token = jwt.encode(
        {
            "sub": str(uuid4()),
            "aud": "authenticated",
            "iss": "https://other.example/auth/v1",
            "exp": int(time.time()) + 60,
        },
        key,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )
    with pytest.raises(HTTPException):
        decode_access_token(token, _jwks_for(key), "https://mine.example/auth/v1")
