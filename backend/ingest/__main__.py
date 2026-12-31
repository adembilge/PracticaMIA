import argparse
import sys
import time
from collections.abc import Callable
from typing import Literal
from urllib.robotparser import RobotFileParser

import httpx
from supabase import Client

from app.db import get_supabase
from app.rag.embed import Embedder
from app.rag.topics import seed_topic_profiles
from ingest.catalog import load_sources
from ingest.discover import discover, excluded
from ingest.extract import extract_html, extract_pdf
from ingest.chain import open_client
from ingest.fetch import (
    USER_AGENT,
    FetchResult,
    fetch_url,
    get_checked,
    host_allowed,
    robots_parser,
)
from ingest.manual import ManualPageError, load_pages, manual_source_ids, run_manual
from ingest.models import SourceSpec
from ingest.normattiva import is_act_url, read_act
from ingest.upsert import blocked_title, finish_source, text_hash, upsert_document


class SupabaseIngestStore:
    def __init__(self, client: Client) -> None:
        self._client = client

    def ensure_source(self, source: SourceSpec) -> None:
        self._client.table("sources").upsert(
            {
                "id": source.id,
                "topic": source.topic,
                "name": source.name,
                "batch": source.batch,
                "portal_url": source.portal_url,
            }
        ).execute()

    def upsert_profile(
        self,
        topic: str,
        description: str,
        portal_url: str,
        portal_name: str,
        embedding: list[float],
    ) -> None:
        self._client.table("topic_profiles").upsert(
            {
                "topic": topic,
                "description": description,
                "portal_url": portal_url,
                "portal_name": portal_name,
                "embedding": embedding,
            }
        ).execute()

    def prune_sources(self, keep: set[str]) -> None:
        rows = self._client.table("sources").select("id").execute().data or []
        stale = [row["id"] for row in rows if row["id"] not in keep]
        if stale:
            self._client.table("sources").delete().in_("id", stale).execute()

    def find_document(self, url: str) -> dict | None:
        resp = (
            self._client.table("documents")
            .select("id, content_hash, title, topic, source_id")
            .eq("url", url)
            .limit(1)
            .execute()
        )
        if not resp.data:
            return None
        return resp.data[0]

    def insert_document(
        self,
        *,
        source_id: str,
        url: str,
        title: str,
        topic: str,
        language: str,
        fetched_at: str,
        content_hash: str,
    ) -> str:
        resp = (
            self._client.table("documents")
            .upsert(
                {
                    "source_id": source_id,
                    "url": url,
                    "title": title,
                    "topic": topic,
                    "language": language,
                    "fetched_at": fetched_at,
                    "content_hash": content_hash,
                },
                on_conflict="url",
            )
            .select("id")
            .execute()
        )
        return resp.data[0]["id"]

    def update_title(self, document_id: str, title: str) -> None:
        self._client.table("documents").update({"title": title}).eq("id", document_id).execute()

    def update_topic(self, document_id: str, topic: str) -> None:
        self._client.table("documents").update({"topic": topic}).eq("id", document_id).execute()

    def list_documents(self, source_id: str) -> list[dict]:
        resp = (
            self._client.table("documents")
            .select("id, url")
            .eq("source_id", source_id)
            .execute()
        )
        return resp.data or []

    def delete_documents(self, documents: list[dict]) -> None:
        # Chunks go with their document (on delete cascade).
        ids = [row["id"] for row in documents]
        for start in range(0, len(ids), 100):
            batch = ids[start : start + 100]
            self._client.table("documents").delete().in_("id", batch).execute()

    def delete_chunks(self, document_id: str) -> None:
        self._client.table("chunks").delete().eq("document_id", document_id).execute()

    def has_chunks(self, document_id: str) -> bool:
        resp = (
            self._client.table("chunks")
            .select("id")
            .eq("document_id", document_id)
            .limit(1)
            .execute()
        )
        return bool(resp.data)

    def replace_chunks(self, document_id: str, rows: list[dict]) -> None:
        payload = [
            {
                "document_id": document_id,
                "chunk_index": row["chunk_index"],
                "heading": row["heading"],
                "content": row["content"],
                "content_hash": row["content_hash"],
                "embedding": row["embedding"],
            }
            for row in rows
        ]
        if payload:
            self._client.table("chunks").insert(payload).execute()

    def update_source(
        self,
        source_id: str,
        *,
        status: str,
        error: str | None,
        last_crawled_at: str,
    ) -> None:
        self._client.table("sources").update(
            {
                "status": status,
                "error": error,
                "last_crawled_at": last_crawled_at,
            }
        ).eq("id", source_id).execute()

    def count_chunks(self) -> int:
        resp = (
            self._client.table("chunks")
            .select("id", count="exact", head=True)
            .execute()
        )
        return resp.count or 0


class DryRunStore(SupabaseIngestStore):
    """Reads the database, prints what a run would change and writes nothing."""

    def ensure_source(self, source: SourceSpec) -> None:
        pass

    def upsert_profile(self, *_args) -> None:
        pass

    def prune_sources(self, keep: set[str]) -> None:
        rows = self._client.table("sources").select("id").execute().data or []
        for row in rows:
            if row["id"] not in keep:
                print(f"would remove source {row['id']}")

    def insert_document(self, **fields) -> str:
        print(f"would write {fields['url']}")
        return "dry-run"

    def update_title(self, document_id: str, title: str) -> None:
        print(f"would rename {document_id} to {title}")

    def update_topic(self, document_id: str, topic: str) -> None:
        print(f"would move {document_id} to {topic}")

    def delete_documents(self, documents: list[dict]) -> None:
        for row in documents:
            print(f"would delete {row['url']}")

    def delete_chunks(self, document_id: str) -> None:
        pass

    def replace_chunks(self, document_id: str, rows: list[dict]) -> None:
        print(f"  chunks={len(rows)}")

    def update_source(self, source_id: str, **_fields) -> None:
        pass


class _NoEmbedder:
    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [[0.0] for _ in texts]


def _source_status(outcomes: list[str]) -> str:
    if any(item in ("inserted", "unchanged") for item in outcomes):
        return "ok"
    return "error"


def _outcome_tally(outcomes: list[str], label: str) -> int:
    return sum(1 for item in outcomes if item == label)


def run_batch(
    batch: Literal["a", "b", "c", "all"],
    fetch: Callable[[str], FetchResult],
    embedder,
    store,
) -> int:
    sources = load_sources(batch)
    # Shared by all sources: a page is stored once, and no source deletes another's page.
    kept_urls: set[str] = set()
    kept_hashes: set[str] = set()
    failed = 0
    for source in sources:
        outcomes: list[str] = []
        errors: list[str] = []
        # Old documents are deleted only after a crawl that saw everything it should.
        complete = True
        stored = 0
        try:
            store.ensure_source(source)
            queue = list(source.urls)
            seen: set[str] = set()
            while queue and len(seen) < source.max_pages:
                url = queue.pop(0)
                if url in seen:
                    continue
                seen.add(url)
                try:
                    result = fetch(url)
                    if result.skipped_reason or not result.body or result.status != 200:
                        # Keep the reason so the sources page says why a source has no pages.
                        errors.append(result.skipped_reason or f"http {result.status}")
                        outcomes.append("skipped")
                        if url in source.urls or not _gone(result):
                            complete = False
                        continue

                    media = result.content_type.casefold()
                    if media == "application/pdf":
                        title, text = extract_pdf(result.body)
                    elif media == "text/html":
                        decoded_html = result.body.decode("utf-8", errors="replace")
                        if is_act_url(url):
                            title = source.name
                            text = read_act(
                                url, decoded_html, source.name, fetch, source.articles or None
                            )
                        else:
                            title, text = extract_html(result.body, url)
                            for link in discover(decoded_html, result.final_url or url, source, seen):
                                queue.append(link)
                    else:
                        outcomes.append("skipped")
                        continue

                    if blocked_title(title or ""):
                        complete = False
                        # without a reason of its own, the sources page would only say "skipped"
                        errors.append("blocked page")

                    if not text.strip():
                        errors.append("no text")
                        outcomes.append("skipped")
                        # the page answered, so what was stored from it stays
                        kept_urls.add(url)
                        continue

                    if len(text.split()) < 200:
                        errors.append("text too short")

                    if (
                        len(text.split()) >= 200
                        and store.count_chunks() >= 20000
                        and store.find_document(url) is None
                    ):
                        errors.append("corpus cap")
                        outcomes.append("skipped")
                        complete = False
                        continue

                    digest = text_hash(text)
                    if digest in kept_hashes:
                        outcomes.append("duplicate")
                        continue

                    outcome = upsert_document(
                        source,
                        url,
                        title or "",
                        text,
                        embedder,
                        store,
                        count_chunks=store.count_chunks,
                    )
                    outcomes.append(outcome)
                    if outcome in ("inserted", "unchanged"):
                        kept_urls.add(url)
                        kept_hashes.add(digest)
                        stored += 1
                    elif outcome == "skipped":
                        # too short or blocked, as a maintenance notice is: keep the old copy
                        kept_urls.add(url)
                except Exception as exc:
                    errors.append(str(exc) or type(exc).__name__)
                    outcomes.append("skipped")
                    complete = False
        except Exception as exc:
            errors.append(str(exc))
            complete = False

        deleted = 0
        if stored:
            try:
                # At the page limit, a page that was not visited may still exist.
                # A URL with a fragment is an old copy: the crawler drops fragments.
                # An excluded page goes by rule, however far the crawl got.
                limited = len(seen) >= source.max_pages
                stale = [
                    row
                    for row in store.list_documents(source.id)
                    if row["url"] not in kept_urls
                    and (
                        excluded(row["url"])
                        or complete
                        and (not limited or row["url"] in seen or "#" in row["url"])
                    )
                ]
                store.delete_documents(stale)
                deleted = len(stale)
            except Exception as exc:
                errors.append(str(exc))

        finish_source(source.id, outcomes, errors, store)
        status = _source_status(outcomes)
        failed += status == "error"
        inserted = _outcome_tally(outcomes, "inserted")
        unchanged = _outcome_tally(outcomes, "unchanged")
        skipped = _outcome_tally(outcomes, "skipped")
        duplicate = _outcome_tally(outcomes, "duplicate")
        print(
            f"{source.id} {status} inserted={inserted} "
            f"unchanged={unchanged} skipped={skipped} "
            f"duplicate={duplicate} deleted={deleted}"
        )
    # one source down is normal; all of them means the run itself is broken
    return 1 if sources and failed == len(sources) else 0


def _gone(result: FetchResult) -> bool:
    """True when a page will not come back, as opposed to a failure of this run."""
    if result.skipped_reason in ("login", "type"):
        # a maintenance or rate-limit reply also has another type: only a page that answered is gone
        return 200 <= result.status < 300 or result.status in (404, 410)
    if result.skipped_reason:
        return result.skipped_reason in ("host", "size")
    return result.status in (404, 410)


def _build_fetch(client: httpx.Client) -> Callable[[str], FetchResult]:
    host_next: dict[str, float] = {}
    robots_cache: dict[str, RobotFileParser | None] = {}

    def robots_for(host: str) -> RobotFileParser | None:
        if host not in robots_cache:
            robots_url = f"https://{host}/robots.txt"
            try:
                response = get_checked(
                    client,
                    robots_url,
                    allowed=host_allowed,
                    headers={"User-Agent": USER_AGENT},
                )
                text = response.body.decode("utf-8", errors="replace")
                robots_cache[host] = robots_parser(response.status, text)
            except Exception:
                robots_cache[host] = None
        return robots_cache[host]

    def fetch(url: str) -> FetchResult:
        return fetch_url(
            url,
            client,
            robots_for=robots_for,
            now=time.time,
            host_next=host_next,
            sleep=time.sleep,
        )

    return fetch


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("run", nargs="?", help="run: crawl the sources; manual: load pages copied by hand")
    parser.add_argument("--batch", default="a", choices=["a", "b", "c", "all"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.run not in ("run", "manual"):
        return 2
    pages = []
    if args.run == "manual":
        try:
            pages = load_pages()
        except ManualPageError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    try:
        client = get_supabase()
    except RuntimeError as exc:
        if str(exc) == "supabase is not configured":
            print("supabase is not configured")
            return 2
        raise
    try:
        if args.dry_run:
            store = DryRunStore(client)
            embedder = _NoEmbedder()
        else:
            store = SupabaseIngestStore(client)
            embedder = Embedder()
            if args.run == "run":
                seed_topic_profiles(embedder, store)
        if args.run == "manual":
            code = run_manual(pages, embedder, store)
            print(f"chunk_count={store.count_chunks()}")
            return code
        # pages copied by hand have no crawl to keep them: listing them here is what stops the clean-up
        # from removing their sources, and their pages with them
        store.prune_sources({source.id for source in load_sources("all")} | manual_source_ids())
        with open_client() as http_client:
            fetch = _build_fetch(http_client)
            batch_code = run_batch(args.batch, fetch, embedder, store)
        chunk_count = store.count_chunks()
        print(f"chunk_count={chunk_count}")
        if chunk_count > 20000:
            return 1
        return batch_code
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))