import re

from app.agent.state import Citation


_MIN_PREFIX = 8
_DECORATION = re.compile(r"^[\s>#*_`]+")
_WRAPPING = " *_`[]"
_URL = re.compile(r"(?:https?://|\bwww\.)\S+", re.IGNORECASE)


def unwrap(line: str) -> str:
    """Models sometimes write a marker in bold or in a quote; compare without that."""
    return _DECORATION.sub("", line).replace("**:", ":", 1)


def strip_urls(text: str) -> str:
    return _URL.sub("", text)


def _parse_ids(value: str) -> list[str]:
    return [part for part in (piece.strip(_WRAPPING) for piece in value.split(",")) if part]


def parse_generation(raw: str) -> tuple[str, list[str], str | None]:
    lines = raw.splitlines()
    citation_ids: list[str] = []
    refine: str | None = None
    answer_end = len(lines)

    for index, raw_line in enumerate(lines):
        line = unwrap(raw_line)
        if line.startswith("CITATIONS:"):
            answer_end = min(answer_end, index)
            citation_ids = _parse_ids(line[len("CITATIONS:") :])
        elif line.startswith("REFINE:"):
            answer_end = min(answer_end, index)
            value = line[len("REFINE:") :].strip(_WRAPPING)
            refine = value or None

    answer = strip_urls("\n".join(lines[:answer_end]).strip())
    return answer, citation_ids, refine


def validate_citations(ids: list[str], chunks: list[dict]) -> list[Citation]:
    by_id = {chunk["id"]: chunk for chunk in chunks}
    cites: list[Citation] = []
    seen: set[str] = set()
    for raw_id in ids:
        chunk = by_id.get(raw_id)
        if chunk is None and len(raw_id) >= _MIN_PREFIX:
            # Models often shorten a UUID to its first characters; accept a unique prefix.
            matches = [c for c in chunks if c["id"].startswith(raw_id)]
            chunk = matches[0] if len(matches) == 1 else None
        if chunk is None or chunk["id"] in seen:
            continue
        chunk_id = chunk["id"]
        seen.add(chunk_id)
        cite = Citation(
            chunk_id=chunk_id,
            title=chunk["title"],
            url=chunk["url"],
            heading=chunk["heading"],
            fetched_at=chunk["fetched_at"],
        )
        if chunk.get("topic"):
            cite["topic"] = chunk["topic"]
        if chunk.get("content"):
            cite["passage"] = chunk["content"]
        cites.append(cite)
    return cites