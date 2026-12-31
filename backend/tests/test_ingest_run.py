import pytest

from ingest.__main__ import _gone, main, run_batch
from ingest.fetch import FetchResult
from ingest.models import SourceSpec
from test_embed_prefix import FakeEmbedder


def _html_fixture() -> bytes:
    words = " ".join(["parola"] * 250)
    return (
        "<!DOCTYPE html><html><head><title>Titolo ufficiale</title></head>"
        f"<body><p>{words}</p></body></html>"
    ).encode()


def _source(source_id: str = "src-test", url: str = "https://www.poliziadistato.it/articolo/225") -> SourceSpec:
    return SourceSpec(
        id=source_id,
        topic="immigrazione",
        name="Test source",
        batch="a",
        portal_url=url,
        urls=[url],
        keywords=["permesso"],
        max_pages=30,
    )


class CountingEmbedder:
    def __init__(self) -> None:
        self.embed_passages_calls = 0
        self._inner = FakeEmbedder()

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        self.embed_passages_calls += 1
        return self._inner.embed_passages(texts)


class MemoryIngestStore:
    def __init__(self) -> None:
        self._next_id = 1
        self.documents_by_url: dict[str, dict] = {}
        self.chunks_by_doc_id: dict[str, list[dict]] = {}
        self.sources: dict[str, dict] = {}
        self.source_updates: list[dict] = []

    def ensure_source(self, source: SourceSpec) -> None:
        self.sources[source.id] = {
            "id": source.id,
            "topic": source.topic,
            "name": source.name,
            "batch": source.batch,
            "portal_url": source.portal_url,
        }

    def find_document(self, url: str) -> dict | None:
        doc = self.documents_by_url.get(url)
        if doc is None:
            return None
        return {
            "id": doc["id"],
            "content_hash": doc["content_hash"],
            "topic": doc.get("topic"),
            "source_id": doc.get("source_id"),
        }

    def update_topic(self, document_id: str, topic: str) -> None:
        for doc in self.documents_by_url.values():
            if doc["id"] == document_id:
                doc["topic"] = topic

    def insert_document(self, **fields) -> str:
        url = fields["url"]
        if url in self.documents_by_url:
            doc_id = self.documents_by_url[url]["id"]
            self.documents_by_url[url] = {**fields, "id": doc_id}
            return doc_id
        doc_id = f"doc-{self._next_id}"
        self._next_id += 1
        self.documents_by_url[url] = {**fields, "id": doc_id}
        return doc_id

    def list_documents(self, source_id: str) -> list[dict]:
        return [
            {"id": doc["id"], "url": url}
            for url, doc in self.documents_by_url.items()
            if doc["source_id"] == source_id
        ]

    def delete_documents(self, documents: list[dict]) -> None:
        for row in documents:
            self.documents_by_url.pop(row["url"])
            self.chunks_by_doc_id.pop(row["id"], None)

    def delete_chunks(self, document_id: str) -> None:
        self.chunks_by_doc_id.pop(document_id, None)

    def has_chunks(self, document_id: str) -> bool:
        return bool(self.chunks_by_doc_id.get(document_id))

    def replace_chunks(self, document_id: str, rows: list[dict]) -> None:
        self.chunks_by_doc_id[document_id] = list(rows)

    def update_source(
        self,
        source_id: str,
        *,
        status: str,
        error: str | None,
        last_crawled_at: str,
    ) -> None:
        self.source_updates.append(
            {
                "source_id": source_id,
                "status": status,
                "error": error,
                "last_crawled_at": last_crawled_at,
            }
        )

    def count_chunks(self) -> int:
        return sum(len(rows) for rows in self.chunks_by_doc_id.values())


def _ok_fetch(body: bytes | None = None):
    payload = body if body is not None else _html_fixture()

    def fetch(url: str) -> FetchResult:
        return FetchResult(
            url=url,
            status=200,
            content_type="text/html",
            body=payload,
            skipped_reason=None,
        )

    return fetch


def test_run_batch_second_pass_unchanged(monkeypatch, capsys):
    source = _source()
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])

    store = MemoryIngestStore()
    embedder = CountingEmbedder()
    fetch = _ok_fetch()

    assert run_batch("a", fetch, embedder, store) == 0
    assert len(store.documents_by_url) == 1
    doc_id = next(iter(store.documents_by_url.values()))["id"]
    chunks = store.chunks_by_doc_id[doc_id]
    assert len(chunks) >= 1
    assert all(len(row["embedding"]) == 1024 for row in chunks)
    calls_after_first = embedder.embed_passages_calls
    assert calls_after_first >= 1

    first_line = capsys.readouterr().out.strip().splitlines()[-1]
    assert "inserted=1" in first_line
    assert "unchanged=0" in first_line

    assert run_batch("a", fetch, embedder, store) == 0
    assert embedder.embed_passages_calls == calls_after_first

    second_line = capsys.readouterr().out.strip().splitlines()[-1]
    assert "unchanged=1" in second_line


def test_run_batch_continues_after_source_exception(monkeypatch, capsys):
    url_ok = "https://www.poliziadistato.it/articolo/225"
    url_bad = "https://www.interno.gov.it/it/temi/immigrazione-e-asilo"
    source_bad = _source("src-bad", url_bad)
    source_ok = _source("src-ok", url_ok)
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source_bad, source_ok])

    body = _html_fixture()

    def fetch(url: str) -> FetchResult:
        if url == url_bad:
            raise RuntimeError("fetch failed")
        return FetchResult(
            url=url,
            status=200,
            content_type="text/html",
            body=body,
            skipped_reason=None,
        )

    store = MemoryIngestStore()
    code = run_batch("a", fetch, FakeEmbedder(), store)

    assert code == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 2
    assert lines[0].startswith("src-bad error")
    assert lines[1].startswith("src-ok ok")
    assert store.source_updates[0]["status"] == "error"
    assert store.source_updates[0]["error"] == "fetch failed"
    assert store.source_updates[1]["status"] == "ok"


def test_run_batch_returns_one_when_every_source_fails(monkeypatch, capsys):
    source = _source()
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])

    def fetch(url: str) -> FetchResult:
        return FetchResult(
            url=url,
            status=0,
            content_type="",
            body=b"",
            skipped_reason="robots",
        )

    store = MemoryIngestStore()
    assert run_batch("a", fetch, FakeEmbedder(), store) == 1
    line = capsys.readouterr().out.strip()
    assert line.startswith("src-test error")
    assert "skipped=1" in line
    assert store.source_updates[0]["error"] == "robots"


def test_main_missing_supabase(capsys, monkeypatch):
    def fail_supabase():
        raise RuntimeError("supabase is not configured")

    monkeypatch.setattr("ingest.__main__.get_supabase", fail_supabase)
    code = main(["run", "--batch", "a"])
    assert code == 2
    assert capsys.readouterr().out.strip() == "supabase is not configured"


def test_main_requires_run_subcommand():
    assert main([]) == 2
    assert main(["crawl", "--batch", "a"]) == 2


def test_main_prints_error_to_stderr_on_failure(capsys, monkeypatch):
    class FailingEmbedder:
        def __init__(self) -> None:
            raise RuntimeError("db down")

    monkeypatch.setattr("ingest.__main__.get_supabase", lambda: object())
    monkeypatch.setattr("ingest.__main__.Embedder", FailingEmbedder)
    code = main(["run", "--batch", "a"])
    captured = capsys.readouterr()
    assert code == 1
    assert captured.err.strip() == "db down"
    assert captured.out == ""

def test_main_seeds_topic_profiles_before_crawling(monkeypatch):
    class ProfileStore(MemoryIngestStore):
        def __init__(self) -> None:
            super().__init__()
            self.profiles: list[str] = []

        def upsert_profile(self, topic, description, portal_url, portal_name, embedding) -> None:
            self.profiles.append(topic)

        def prune_sources(self, _keep) -> None:
            pass

    store = ProfileStore()
    seen_at_crawl: list[int] = []

    def fake_run_batch(*_args):
        seen_at_crawl.append(len(store.profiles))
        return 0

    monkeypatch.setattr("ingest.__main__.get_supabase", lambda: object())
    monkeypatch.setattr("ingest.__main__.SupabaseIngestStore", lambda _client: store)
    monkeypatch.setattr("ingest.__main__.Embedder", FakeEmbedder)
    monkeypatch.setattr("ingest.__main__.run_batch", fake_run_batch)

    assert main(["run", "--batch", "a"]) == 0
    assert seen_at_crawl == [13]


def test_main_removes_sources_that_left_the_catalog(monkeypatch):
    class PruneStore(MemoryIngestStore):
        def __init__(self) -> None:
            super().__init__()
            self.kept: set[str] | None = None

        def upsert_profile(self, *_args) -> None:
            pass

        def prune_sources(self, keep: set[str]) -> None:
            self.kept = keep

    store = PruneStore()
    monkeypatch.setattr("ingest.__main__.get_supabase", lambda: object())
    monkeypatch.setattr("ingest.__main__.SupabaseIngestStore", lambda _client: store)
    monkeypatch.setattr("ingest.__main__.Embedder", FakeEmbedder)
    monkeypatch.setattr("ingest.__main__.run_batch", lambda *_args: 0)

    assert main(["run", "--batch", "a"]) == 0
    assert store.kept is not None
    assert "sistema-ts" in store.kept
    assert "salute" not in store.kept


def _store_with_old_page(source: SourceSpec) -> MemoryIngestStore:
    store = MemoryIngestStore()
    store.insert_document(
        source_id=source.id, url=source.urls[0] + "#footer", content_hash="old"
    )
    return store


def test_run_batch_deletes_pages_the_crawl_no_longer_sees(monkeypatch, capsys):
    source = _source()
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    store = _store_with_old_page(source)

    run_batch("a", _ok_fetch(), FakeEmbedder(), store)

    assert list(store.documents_by_url) == source.urls
    assert "deleted=1" in capsys.readouterr().out


@pytest.mark.parametrize("status,reason", [(503, None), (0, "robots"), (404, None)])
def test_run_batch_keeps_old_pages_when_a_start_page_fails(monkeypatch, status, reason):
    good = "https://www.poliziadistato.it/a"
    bad = "https://www.poliziadistato.it/b"
    source = _source(url=good).model_copy(update={"urls": [good, bad]})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    store = _store_with_old_page(source)

    def fetch(url: str) -> FetchResult:
        if url == good:
            return _ok_fetch()(url)
        return FetchResult(
            url=url, status=status, content_type="", body=b"", skipped_reason=reason
        )

    run_batch("a", fetch, FakeEmbedder(), store)

    assert good + "#footer" in store.documents_by_url


def test_run_batch_stores_the_same_text_once(monkeypatch, capsys):
    first = "https://www.poliziadistato.it/a"
    second = "https://www.poliziadistato.it/index.php/a"
    source = _source(url=first).model_copy(update={"urls": [first, second]})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    store = MemoryIngestStore()

    run_batch("a", _ok_fetch(), FakeEmbedder(), store)

    assert list(store.documents_by_url) == [first]
    assert "duplicate=1" in capsys.readouterr().out


def test_run_batch_at_the_page_limit_deletes_only_what_it_can_judge(monkeypatch):
    source = _source().model_copy(update={"max_pages": 1})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    store = _store_with_old_page(source)
    unvisited = "https://www.poliziadistato.it/unvisited"
    store.insert_document(source_id=source.id, url=unvisited, content_hash="old")

    run_batch("a", _ok_fetch(), FakeEmbedder(), store)

    assert set(store.documents_by_url) == {source.urls[0], unvisited}


def test_run_batch_removes_an_excluded_page_even_after_an_incomplete_crawl(monkeypatch):
    good = "https://www.poliziadistato.it/a"
    bad = "https://www.poliziadistato.it/b"
    source = _source(url=good).model_copy(update={"urls": [good, bad]})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    store = _store_with_old_page(source)
    noise = "https://www.poliziadistato.it/cookie-policy"
    store.insert_document(source_id=source.id, url=noise, content_hash="old")

    def fetch(url: str) -> FetchResult:
        if url == good:
            return _ok_fetch()(url)
        return FetchResult(
            url=url, status=503, content_type="", body=b"", skipped_reason=None
        )

    run_batch("a", fetch, FakeEmbedder(), store)

    assert set(store.documents_by_url) == {good, good + "#footer"}


def _page(tag: str) -> bytes:
    words = " ".join(f"{tag}{i}" for i in range(260))
    return (
        f"<!DOCTYPE html><html><head><title>Titolo {tag}</title></head>"
        f"<body><article><p>{words}</p></article></body></html>"
    ).encode()


def _urls(*names: str) -> list[str]:
    return [f"https://www.poliziadistato.it/{name}" for name in names]


def _two_page_source(monkeypatch) -> SourceSpec:
    urls = _urls("a", "b")
    source = _source(url=urls[0]).model_copy(update={"urls": urls})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    return source


def _fetch_pages(overrides: dict[str, bytes] | None = None):
    def fetch(url: str) -> FetchResult:
        body = (overrides or {}).get(url) or _page(url.rsplit("/", 1)[-1])
        return _ok_fetch(body)(url)

    return fetch


def test_run_batch_goes_on_after_a_page_error(monkeypatch):
    urls = _urls("a", "b", "c")
    source = _source(url=urls[0]).model_copy(update={"urls": urls})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    store = _store_with_old_page(source)

    def fetch(url: str) -> FetchResult:
        if url == urls[1]:
            raise TimeoutError("timed out")
        return _fetch_pages()(url)

    run_batch("a", fetch, FakeEmbedder(), store)

    assert {urls[0], urls[2]} <= set(store.documents_by_url)
    # the crawl was incomplete, so nothing old is deleted
    assert urls[0] + "#footer" in store.documents_by_url


@pytest.mark.parametrize(
    "body",
    [
        b"<html><body></body></html>",
        b"<html><head><title>x</title></head><body><p>Sito in manutenzione.</p></body></html>",
    ],
)
def test_run_batch_keeps_a_document_whose_page_came_back_empty(monkeypatch, body):
    source = _two_page_source(monkeypatch)
    store = MemoryIngestStore()
    run_batch("a", _fetch_pages(), FakeEmbedder(), store)

    run_batch("a", _fetch_pages({source.urls[1]: body}), FakeEmbedder(), store)

    assert set(store.documents_by_url) == set(source.urls)


class FullStore(MemoryIngestStore):
    def count_chunks(self) -> int:
        return 20000


def test_run_batch_at_the_corpus_cap_still_refreshes_stored_pages(monkeypatch):
    source = _two_page_source(monkeypatch)
    first = MemoryIngestStore()
    run_batch("a", _fetch_pages(), FakeEmbedder(), first)
    full = FullStore()
    full.__dict__.update(first.__dict__)

    run_batch("a", _fetch_pages({source.urls[1]: _page("nuovo")}), FakeEmbedder(), full)

    changed = full.documents_by_url[source.urls[1]]
    assert "nuovo0" in full.chunks_by_doc_id[changed["id"]][0]["content"]
    assert full.source_updates[-1]["status"] == "ok"


def test_run_batch_applies_a_topic_change_to_unchanged_pages(monkeypatch):
    source = _two_page_source(monkeypatch)
    store = MemoryIngestStore()
    run_batch("a", _fetch_pages(), FakeEmbedder(), store)
    moved = source.model_copy(update={"topic": "fisco"})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [moved])

    run_batch("a", _fetch_pages(), FakeEmbedder(), store)

    assert {doc["topic"] for doc in store.documents_by_url.values()} == {"fisco"}


def test_run_batch_leaves_the_topic_of_another_sources_page(monkeypatch):
    source = _two_page_source(monkeypatch)
    store = MemoryIngestStore()
    run_batch("a", _fetch_pages(), FakeEmbedder(), store)
    other = source.model_copy(update={"id": "src-other", "topic": "fisco"})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [other])

    run_batch("a", _fetch_pages(), FakeEmbedder(), store)

    assert {doc["topic"] for doc in store.documents_by_url.values()} == {"immigrazione"}


def test_run_batch_resolves_links_against_the_redirected_url(monkeypatch):
    start = _urls("permesso")[0]
    source = _source(url=start).model_copy(update={"max_pages": 2})
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    html = _page("p").replace(b"</article>", b'<a href="rinnovo">permesso</a></article>')
    asked: list[str] = []

    def fetch(url: str) -> FetchResult:
        asked.append(url)
        result = _ok_fetch(html)(url)
        if url == start:
            return result.model_copy(
                update={"final_url": "https://www.poliziadistato.it/it/permesso/"}
            )
        return result

    run_batch("a", fetch, FakeEmbedder(), MemoryIngestStore())

    assert asked == [start, "https://www.poliziadistato.it/it/permesso/rinnovo"]


@pytest.mark.parametrize(
    "status,reason,gone",
    [
        (200, "type", True),
        (200, "login", True),
        (404, "type", True),
        (503, "type", False),
        (429, "type", False),
        (502, "login", False),
        (0, "host", True),
        (0, "robots", False),
        (503, None, False),
        (410, None, True),
    ],
)
def test_a_maintenance_reply_of_another_type_does_not_delete_the_page(status, reason, gone):
    result = FetchResult(
        url="https://www.poliziadistato.it/b", status=status, content_type="text/plain",
        body=b"", skipped_reason=reason,
    )

    assert _gone(result) is gone


def test_a_refused_source_says_that_the_site_blocked_it(monkeypatch):
    source = _source()
    monkeypatch.setattr("ingest.__main__.load_sources", lambda _batch: [source])
    store = MemoryIngestStore()
    errors: list[str | None] = []
    update = store.update_source
    monkeypatch.setattr(
        store,
        "update_source",
        lambda source_id, **fields: (errors.append(fields["error"]), update(source_id, **fields)),
    )
    body = b"<html><head><title>Accesso negato</title></head><body><p>" + b"parola " * 250 + b"</p></body></html>"
    run_batch("a", _ok_fetch(body), CountingEmbedder(), store)
    assert errors == ["blocked page"]
