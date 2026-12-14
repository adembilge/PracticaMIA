import functools
import math
import threading
from collections import OrderedDict

import httpx

from app.config import get_settings

# Not a setting: the vector size is fixed by the database schema.
MODEL = "@cf/baai/bge-m3"
DIM = 1024
_BATCH = 50
# Workers AI pads a batch to its longest text and rejects more than 60,000 tokens in total.
# A token is at least one character, so this bound on characters is safe.
_PADDED_CHARS = 60_000
# A question is embedded twice (to pick its subject and to search) and the same rule text for every
# question about an expired permit: the recent texts are kept so that the second request is not made.
_QUERY_CACHE_SIZE = 128
_URL = "https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/" + MODEL


def l2_normalize(vector: list[float]) -> list[float] | None:
    norm = math.sqrt(sum(item * item for item in vector))
    if norm == 0.0:
        return None
    return [float(item) / norm for item in vector]


def _batches(texts: list[str]):
    batch: list[str] = []
    longest = 0
    for text in texts:
        size = max(longest, len(text))
        if batch and (len(batch) == _BATCH or size * (len(batch) + 1) > _PADDED_CHARS):
            yield batch
            batch, size = [], len(text)
        batch.append(text)
        longest = size
    if batch:
        yield batch


class Embedder:
    """bge-m3 on Cloudflare Workers AI, so the server holds no model in memory."""

    def __init__(self, client: httpx.Client | None = None) -> None:
        settings = get_settings()
        if not settings.cloudflare_account_id or not settings.cloudflare_api_token:
            raise RuntimeError("cloudflare is not configured")
        self._url = _URL.format(account=settings.cloudflare_account_id)
        self._headers = {"Authorization": f"Bearer {settings.cloudflare_api_token}"}
        self._client = client or httpx.Client(
            timeout=30.0, transport=httpx.HTTPTransport(retries=2)
        )
        # kept in memory only, and gone when the process stops
        self._recent: OrderedDict[str, list[float]] = OrderedDict()
        self._lock = threading.Lock()

    def _run(self, texts: list[str]) -> list[list[float]]:
        response = self._client.post(self._url, headers=self._headers, json={"text": texts})
        response.raise_for_status()
        vectors = response.json()["result"]["data"]
        if len(vectors) != len(texts) or any(len(vector) != DIM for vector in vectors):
            raise ValueError("unexpected embedding response")
        return vectors

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for batch in _batches(texts):
            for embedding in self._run(batch):
                normalized = l2_normalize(embedding)
                if normalized is not None:
                    vectors.append(normalized)
        return vectors

    def embed_query(self, text: str) -> list[float]:
        with self._lock:
            cached = self._recent.get(text)
            if cached is not None:
                self._recent.move_to_end(text)
                return list(cached)
        normalized = l2_normalize(self._run([text])[0])
        if normalized is None:
            raise ValueError("zero-norm embedding")
        with self._lock:
            self._recent[text] = normalized
            while len(self._recent) > _QUERY_CACHE_SIZE:
                self._recent.popitem(last=False)
        return list(normalized)


@functools.cache
def shared_embedder() -> Embedder:
    """One client per process, so connections to Cloudflare are reused."""
    return Embedder()
