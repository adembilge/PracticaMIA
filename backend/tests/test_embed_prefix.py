import json
import math

import httpx
import pytest

from app.rag.embed import DIM, Embedder, l2_normalize


def _embedder(monkeypatch, handler) -> Embedder:
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acc")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "test-token")
    return Embedder(httpx.Client(transport=httpx.MockTransport(handler)))


def _reply(request: httpx.Request) -> httpx.Response:
    texts = json.loads(request.content)["text"]
    data = [[2.0] + [0.0] * (DIM - 1) for _ in texts]
    return httpx.Response(200, json={"success": True, "result": {"data": data}})


def test_calls_workers_ai_and_normalizes(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _reply(request)

    vector = _embedder(monkeypatch, handler).embed_query("ciao")
    assert vector[0] == 1.0
    assert len(vector) == DIM
    assert str(seen[0].url).endswith("/accounts/acc/ai/run/@cf/baai/bge-m3")
    assert seen[0].headers["Authorization"] == "Bearer test-token"


def test_passages_are_sent_in_batches(monkeypatch):
    sizes: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sizes.append(len(json.loads(request.content)["text"]))
        return _reply(request)

    assert len(_embedder(monkeypatch, handler).embed_passages(["a"] * 120)) == 120
    assert sizes == [50, 50, 20]


def test_long_passages_make_smaller_batches(monkeypatch):
    sizes: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        sizes.append(len(json.loads(request.content)["text"]))
        return _reply(request)

    texts = ["a" * 10_000] * 8 + ["b"] * 3
    assert len(_embedder(monkeypatch, handler).embed_passages(texts)) == 11
    assert sizes == [6, 5]


def test_http_error_raises(monkeypatch):
    embedder = _embedder(monkeypatch, lambda _request: httpx.Response(429))
    with pytest.raises(httpx.HTTPStatusError):
        embedder.embed_query("ciao")


def test_wrong_dimension_raises(monkeypatch):
    body = {"result": {"data": [[1.0, 0.0]]}}
    embedder = _embedder(monkeypatch, lambda _request: httpx.Response(200, json=body))
    with pytest.raises(ValueError):
        embedder.embed_query("ciao")


def test_missing_configuration_raises(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "")
    with pytest.raises(RuntimeError):
        Embedder()


def test_normalize_unit():
    vector = l2_normalize([3.0, 4.0])
    assert vector is not None
    assert abs(sum(item * item for item in vector) - 1) < 1e-9


def test_normalize_zero():
    assert l2_normalize([0.0, 0.0]) is None


class FakeEmbedder:
    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [self._unit_vector() for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._unit_vector()

    @staticmethod
    def _unit_vector() -> list[float]:
        return [1 / math.sqrt(DIM)] * DIM


def test_the_same_query_is_sent_once(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _reply(request)

    embedder = _embedder(monkeypatch, handler)
    first = embedder.embed_query("ciao")
    second = embedder.embed_query("ciao")
    assert len(seen) == 1
    assert first == second
    embedder.embed_query("addio")
    assert len(seen) == 2


def test_a_cached_vector_cannot_be_changed_by_the_caller(monkeypatch):
    embedder = _embedder(monkeypatch, _reply)
    embedder.embed_query("ciao")[0] = 99.0
    assert embedder.embed_query("ciao")[0] == 1.0


def test_only_the_recent_queries_are_kept(monkeypatch):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return _reply(request)

    embedder = _embedder(monkeypatch, handler)
    for number in range(130):
        embedder.embed_query(f"query {number}")
    assert len(seen) == 130
    embedder.embed_query("query 129")
    assert len(seen) == 130
    embedder.embed_query("query 0")
    assert len(seen) == 131
