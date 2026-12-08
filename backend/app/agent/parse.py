import re

from app.agent.state import Citation


_MIN_PREFIX = 8
_DECORATION = re.compile(r"^[\s>#*_`]+")
_WRAPPING = " *_`[]"
_ADDRESS = r"(?:https?://|\bwww\.)"
_LINK = re.compile(rf"\[([^\]\n]*)\]\(\s*{_ADDRESS}[^\s)]*\s*\)", re.IGNORECASE)
_BRACKETED_URL = re.compile(rf"[ \t]*[(<]\s*{_ADDRESS}[^\s()<>]*\s*[)>]", re.IGNORECASE)
# Punctuation that ends the sentence or closes a bracket stays in the text.
_URL = re.compile(rf"""{_ADDRESS}\S*?(?=[.,;:!?)\]}}>"'”’]*(?:\s|$))""", re.IGNORECASE)
# Some models mark a source inside the text, repeating its internal id.
_SOURCE_MARK = re.compile(r"[ \t]*【[^】\n]*】")
# Others write the id itself, as in "(vedi **id**)", often with typographic hyphens.
_HYPHENS = "‐‑‒–"
_HYPHEN = f"[-{_HYPHENS}]"
_ID = rf"[*_`]*\b[0-9a-f]{{8}}(?:{_HYPHEN}[0-9a-f]{{4}}){{3}}{_HYPHEN}[0-9a-f]{{12}}\b[*_`]*"
_ID_MARK = re.compile(
    r"[ \t]*[(\[]\s*(?:(?:vedi|cfr\.?|font[ei]|see|sources?|chunks?|id)\s*:?\s*)?"
    rf"{_ID}(?:\s*(?:[,;]|\be\b|\band\b)\s*{_ID})*\s*[)\]]",
    re.IGNORECASE,
)
_BARE_ID = re.compile(rf"[ \t]*{_ID}", re.IGNORECASE)
_PLAIN_HYPHENS = str.maketrans({mark: "-" for mark in _HYPHENS})


def unwrap(line: str) -> str:
    """Models sometimes write a marker in bold or in a quote; compare without that."""
    return _DECORATION.sub("", line).replace("**:", ":", 1)


def is_bare_marker(line: str) -> bool:
    """A marker that a model left without its colon, alone on its line."""
    return unwrap(line).rstrip(_WRAPPING) in ("CITATIONS", "REFINE")


def clean_answer(text: str) -> str:
    """Removes addresses, which the model must not write, and its inline source marks."""
    text = _SOURCE_MARK.sub("", text)
    text = _BARE_ID.sub("", _ID_MARK.sub("", text))
    text = _LINK.sub(r"\1", text)
    text = _BRACKETED_URL.sub("", text)
    return _URL.sub("", text)


def _parse_ids(value: str) -> list[str]:
    pieces = value.translate(_PLAIN_HYPHENS).split(",")
    # some models repeat the "id:" label of the chunk before each id
    parts = (piece.strip(_WRAPPING).removeprefix("id:").strip(_WRAPPING) for piece in pieces)
    return [part for part in parts if part]


def parse_generation(raw: str) -> tuple[str, list[str], str | None]:
    lines = raw.splitlines()
    citation_ids: list[str] = []
    refine: str | None = None
    answer_end = len(lines)

    for index, raw_line in enumerate(lines):
        line = unwrap(raw_line)
        if is_bare_marker(raw_line):
            answer_end = min(answer_end, index)
        elif line.startswith("CITATIONS:"):
            answer_end = min(answer_end, index)
            citation_ids = _parse_ids(line[len("CITATIONS:") :])
        elif line.startswith("REFINE:"):
            answer_end = min(answer_end, index)
            value = line[len("REFINE:") :].strip(_WRAPPING)
            refine = value or None

    answer = clean_answer("\n".join(lines[:answer_end]).strip())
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