import json
import time
from uuid import uuid4

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from fastapi import HTTPException
from jwt.algorithms import ECAlgorithm
from test_auth import _jwks_for

from app import auth


def _key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _token(key, kid="test-key", algorithm="RS256", **claims):
    payload = {
        "sub": str(uuid4()),
        "aud": "authenticated",
        "iss": "https://x.test/auth/v1",
        "exp": int(time.time()) + 60,
    }
    payload.update(claims)
    payload = {name: value for name, value in payload.items() if value is not None}
    return jwt.encode(payload, key, algorithm=algorithm, headers={"kid": kid})


class Server:
    """Stands in for the key address: serves what it holds, or fails."""

    def __init__(self, jwks):
        self.jwks = jwks
        self.fetches = 0

    def get(self, url, timeout):
        self.fetches += 1
        if self.jwks is None:
            raise httpx.ConnectError("down")
        return httpx.Response(200, json=self.jwks, request=httpx.Request("GET", url))


@pytest.fixture
def server(monkeypatch):
    auth._CACHE.clear()
    auth._FORCED.clear()
    made = Server(None)
    monkeypatch.setattr(httpx, "get", made.get)
    monkeypatch.setattr(
        auth, "get_settings", lambda: type("S", (), {"supabase_url": "https://x.test"})()
    )
    yield made
    auth._CACHE.clear()
    auth._FORCED.clear()


def _call(token):
    return auth.current_user_id(authorization=f"Bearer {token}")


def test_a_rotated_key_is_fetched_once(server):
    old, new = _key(), _key()
    server.jwks = _jwks_for(old, "old")
    _call(_token(old, "old"))
    server.jwks = _jwks_for(new, "new")

    _call(_token(new, "new"))

    assert server.fetches == 2


def test_unknown_key_ids_cannot_force_a_fetch_each_time(server):
    key = _key()
    server.jwks = _jwks_for(key)
    _call(_token(key))
    for kid in ("a", "b", "c"):
        with pytest.raises(HTTPException) as caught:
            _call(_token(key, kid))
        assert caught.value.status_code == 401

    assert server.fetches == 2


def test_old_keys_are_used_while_the_address_is_down(server):
    key = _key()
    server.jwks = _jwks_for(key)
    _call(_token(key))
    url = next(iter(auth._CACHE))
    auth._CACHE[url] = (time.time() - 700, auth._CACHE[url][1])
    server.jwks = None

    _call(_token(key))
    _call(_token(key))

    # one failed retry, then a pause before the next
    assert server.fetches == 2


def test_no_keys_at_all_is_unavailable_rather_than_signed_out(server):
    with pytest.raises(HTTPException) as caught:
        _call(_token(_key()))

    assert caught.value.status_code == 503
    assert caught.value.detail == {
        "code": "upstream",
        "message": "Sign-in could not be checked. Try again.",
    }


def test_a_key_without_alg_uses_the_algorithm_of_its_type(server):
    key = ec.generate_private_key(ec.SECP256R1())
    jwk = json.loads(ECAlgorithm.to_jwk(key.public_key()))
    jwk.pop("alg", None)
    server.jwks = {"keys": [{**jwk, "kid": "ec"}]}

    _call(_token(key, "ec", algorithm="ES256"))


def test_a_token_that_never_expires_is_refused(server):
    key = _key()
    server.jwks = _jwks_for(key)

    with pytest.raises(HTTPException) as caught:
        _call(_token(key, exp=None))

    assert caught.value.status_code == 401
