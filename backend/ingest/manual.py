"""Pages copied by hand from official sites that refuse crawlers.

Some official sites (salute.gov.it behind a bot check) cannot be read by the crawler, and it must not
get around that. A person reads the page in a browser instead and saves its text as a file in
`ingest/manual/`: the real address and the day it was copied in a header, then the wording of the page
as it stands, without menus, footers or anything that is not the page. `python -m ingest manual` loads
those files like crawled pages, so a citation still points at the real address.

A file starts with a header between two `---` lines:

    url: https://www.salute.gov.it/...        the page's own address, on an allowed host
    title: ...                                the page's title
    publisher: Ministero della Salute
    topic: sanita
    taken_on: 2026-12-14                      the day the text was copied
    page_updated: 2025-01-09                  optional: the date the page states for itself

Under `## ` headings come the page's questions or sections. Each one is searched as its own passage
with the question in it, so the text under it has to answer it.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from pathlib import Path
from urllib.parse import urlsplit

import yaml

from ingest.fetch import host_allowed
from ingest.models import TOPICS, SourceSpec
from ingest.upsert import finish_source, upsert_document

MANUAL_DIR = Path(__file__).with_name("manual")
# A copy older than this is worth a look at the page again: rules and amounts change.
STALE_AFTER_DAYS = 120
_MIN_WORDS = 200
_REQUIRED = ("url", "title", "publisher", "topic", "taken_on")


class ManualPageError(ValueError):
    """A file in the manual folder cannot be used, so none of them are loaded."""


@dataclass(frozen=True)
class ManualPage:
    path: Path
    url: str
    title: str
    publisher: str
    topic: str
    taken_on: date
    body: str


def _as_date(value: object, field: str, path: Path) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ManualPageError(f"{path.name}: {field} must be a date such as 2026-12-14") from None


def parse_page(path: Path, today: date | None = None) -> ManualPage:
    text = path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if not text.startswith("---") or len(parts) < 3:
        raise ManualPageError(f"{path.name}: the file must start with a header between --- lines")
    try:
        header = yaml.safe_load(parts[1])
    except yaml.YAMLError as exc:
        raise ManualPageError(f"{path.name}: the header is not valid: {exc}") from None
    if not isinstance(header, dict):
        raise ManualPageError(f"{path.name}: the header is empty")
    for field in _REQUIRED:
        if not str(header.get(field) or "").strip():
            raise ManualPageError(f"{path.name}: {field} is missing from the header")

    url = str(header["url"]).strip()
    if not url.startswith("https://") or not host_allowed(url):
        raise ManualPageError(f"{path.name}: {url} is not an https address on an allowed official host")
    topic = str(header["topic"]).strip()
    if topic not in TOPICS:
        raise ManualPageError(f"{path.name}: unknown topic {topic}")
    taken_on = _as_date(header["taken_on"], "taken_on", path)
    if taken_on > (today or date.today()):
        raise ManualPageError(f"{path.name}: taken_on is in the future")
    if "page_updated" in header:
        _as_date(header["page_updated"], "page_updated", path)

    body = parts[2].strip()
    if len(body.split()) < _MIN_WORDS:
        raise ManualPageError(f"{path.name}: the text is too short to be the whole page")
    return ManualPage(
        path=path,
        url=url,
        title=" ".join(str(header["title"]).split()),
        publisher=" ".join(str(header["publisher"]).split()),
        topic=topic,
        taken_on=taken_on,
        body=body,
    )


def load_pages(directory: Path | None = None, today: date | None = None) -> list[ManualPage]:
    directory = MANUAL_DIR if directory is None else directory
    if not directory.is_dir():
        return []
    pages = [parse_page(path, today) for path in sorted(directory.glob("*.md"))]
    seen: dict[str, Path] = {}
    for page in pages:
        if page.url in seen:
            raise ManualPageError(f"{page.path.name} and {seen[page.url].name} are the same page")
        seen[page.url] = page.path
    return pages


def source_for(page: ManualPage) -> SourceSpec:
    host = (urlsplit(page.url).hostname or "").removeprefix("www.")
    slug = host.replace(".", "-")
    return SourceSpec(
        id=f"manual-{slug}-{page.topic.replace('_', '-')}",
        topic=page.topic,
        name=f"{page.publisher} (copied by hand)",
        batch="b",
        portal_url=f"https://{urlsplit(page.url).hostname}/",
        urls=[page.url],
        keywords=[],
        max_pages=1,
    )


def manual_source_ids(directory: Path | None = None) -> set[str]:
    """Kept by every run: the clean-up of sources that left the catalog must not remove these."""
    return {source_for(page).id for page in load_pages(directory)}


def indexed_text(page: ManualPage) -> str:
    """The text as the crawler's pipeline wants it.

    A line starting `# ` opens a new passage and is kept out of its words, so each `## ` question is
    written twice: as the passage's heading, and as the first words of the passage, where a search can
    find it.
    """
    lines = [f"# {page.title}"]
    for line in page.body.splitlines():
        if line.startswith("# "):
            continue  # the page's own title is the heading above
        if line.startswith("## "):
            question = line[3:].strip()
            lines += [f"# {question}", question]
        else:
            lines.append(line.removeprefix("- ") if line.startswith("- ") else line)
    return "\n".join(lines)


def _taken_at(page: ManualPage) -> str:
    return datetime.combine(page.taken_on, time.min, tzinfo=timezone.utc).isoformat()


def run_manual(pages: list[ManualPage], embedder, store, today: date | None = None) -> int:
    today = today or date.today()
    grouped: dict[str, tuple[SourceSpec, list[ManualPage]]] = {}
    for page in pages:
        source = source_for(page)
        grouped.setdefault(source.id, (source, []))[1].append(page)

    failed = 0
    for source, source_pages in grouped.values():
        outcomes: list[str] = []
        errors: list[str] = []
        try:
            store.ensure_source(source)
            for page in source_pages:
                age = (today - page.taken_on).days
                if age > STALE_AFTER_DAYS:
                    print(f"  {page.path.name}: copied {age} days ago, read the page again")
                try:
                    outcomes.append(
                        upsert_document(
                            source,
                            page.url,
                            page.title,
                            indexed_text(page),
                            embedder,
                            store,
                            count_chunks=store.count_chunks,
                            fetched_at=_taken_at(page),
                        )
                    )
                except Exception as exc:
                    errors.append(str(exc) or type(exc).__name__)
                    outcomes.append("skipped")
            # a file taken out of the folder takes its page out of the search
            wanted = {page.url for page in source_pages}
            stale = [row for row in store.list_documents(source.id) if row["url"] not in wanted]
            store.delete_documents(stale)
            deleted = len(stale)
        except Exception as exc:
            errors.append(str(exc) or type(exc).__name__)
            deleted = 0
        finish_source(source.id, outcomes, errors, store)
        ok = any(item in ("inserted", "unchanged") for item in outcomes)
        failed += not ok
        print(
            f"{source.id} {'ok' if ok else 'error'} inserted={outcomes.count('inserted')} "
            f"unchanged={outcomes.count('unchanged')} skipped={outcomes.count('skipped')} "
            f"deleted={deleted}"
        )
    return 1 if grouped and failed == len(grouped) else 0
