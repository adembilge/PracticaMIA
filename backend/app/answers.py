"""Answers to the pre-printed questions, written once and published after a person checks them.

A page is two files: `name.md` (a header and the answer) and `name.sources.json` (the passages it
rests on). It is used only once its header carries the date it was checked.
"""

import functools
import json
from pathlib import Path

PAGES_DIR = Path(__file__).resolve().parent / "answer_pages"
_CITATION_KEYS = ("chunk_id", "title", "url", "heading", "fetched_at", "topic", "passage")


def read_page(path: Path) -> dict:
    _, header, body = path.read_text(encoding="utf-8").split("---\n", 2)
    fields = dict(line.split(":", 1) for line in header.splitlines() if line)
    page = {key.strip(): value.strip() for key, value in fields.items()}
    sources = path.with_suffix(".sources.json")
    return {
        **page,
        "name": path.stem,
        "answer": body.strip(),
        "sources": json.loads(sources.read_text(encoding="utf-8")),
    }


def load_pages(directory: Path = PAGES_DIR) -> list[dict]:
    return [read_page(path) for path in sorted(directory.glob("*.md"))]


def checked_pages(directory: Path = PAGES_DIR) -> list[dict]:
    return [page for page in load_pages(directory) if page.get("checked")]


def _key(question: str) -> str:
    return " ".join(question.split()).casefold().rstrip(" ?")


@functools.cache
def _by_question(directory: Path) -> dict[str, dict]:
    return {_key(page["question"]): page for page in checked_pages(directory)}


def stored_answer(question: str) -> tuple[str, list[dict]] | None:
    """The checked answer and its citations, when this very question has one."""
    page = _by_question(PAGES_DIR).get(_key(question))
    if page is None:
        return None
    citations = [
        {key: source[key] for key in _CITATION_KEYS if key in source} for source in page["sources"]
    ]
    return page["answer"], citations
