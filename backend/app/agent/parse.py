import re

from app.agent.state import Citation


_MIN_PREFIX = 8
_DECORATION = re.compile(r"^[\s>#*_`•\[(-]+")
_WRAPPING = " *_`[]"
# an address without a scheme counts only with a path, which a sentence never has
_ADDRESS = (
    r"(?:https?://|\bwww\.|\b(?<![@.-])(?=(?:[a-z0-9-]+\.)+(?:it|eu|com|org|net|gov|int|info)/))"
)
# models also write narrow and non-breaking spaces before a mark
_SPACE = "[ \\t\u00a0\u202f]"
_LINK = re.compile(rf"\[([^\]\n]*)\]\(\s*{_ADDRESS}[^\s)]*\s*\)", re.IGNORECASE)
_BRACKETED_URL = re.compile(rf"{_SPACE}*[(<]\s*{_ADDRESS}[^\s()<>]*\s*[)>]", re.IGNORECASE)
# Punctuation that ends the sentence or closes a bracket stays in the text.
_URL = re.compile(rf"""{_ADDRESS}\S*?(?=[.,;:!?)\]}}>"'”’]*(?:\s|$))""", re.IGNORECASE)
# Some models mark a source inside the text, repeating its internal id.
_SOURCE_MARK = re.compile(rf"{_SPACE}*【[^】\n]*】")
# Others write the id itself, as in "(vedi **id**)", often with typographic hyphens.
_HYPHENS = "‐‑‒–"
_HYPHEN = f"[-{_HYPHENS}]"
_ID = rf"[*_`]*\b[0-9a-f]{{8}}(?:{_HYPHEN}[0-9a-f]{{4}}){{3}}{_HYPHEN}[0-9a-f]{{12}}\b[*_`]*"
_ID_MARK = re.compile(
    rf"{_SPACE}*[(\[]\s*(?:(?:vedi|cfr\.?|font[ei]|see|sources?|chunks?|id)\s*:?\s*)?"
    rf"{_ID}(?:\s*(?:[,;]|\be\b|\band\b)\s*{_ID})*\s*[)\]]",
    re.IGNORECASE,
)
_BARE_ID = re.compile(rf"{_SPACE}*{_ID}", re.IGNORECASE)
_UUID = re.compile(rf"[0-9a-f]{{8}}(?:{_HYPHEN}[0-9a-f]{{4}}){{3}}{_HYPHEN}[0-9a-f]{{12}}", re.IGNORECASE)
# an id cut short with dots, as in "(c2d1006a-…)" or "(c2d1006a-4…)"
_CUT_ID = re.compile(
    rf"{_SPACE}*\(\s*([0-9a-f]{{8}})(?:{_HYPHEN}[0-9a-f]{{4}})*(?:{_HYPHEN}[0-9a-f]{{0,3}})?(?:…|\.\.\.)\s*\)"
)
_BEFORE_PUNCTUATION = re.compile(rf"(?<=\S){_SPACE}+(?=[.,;:!?](?:\s|$))")
# "CITATIONS:" after the last sentence instead of on its own line
_SAME_LINE = re.compile(r"^(.*?\S)[ \t\u00a0\u202f]+([*_`\[(]*(?:CITATIONS|CITAZIONI)[*_`]*:.*)$")
_ID_LINE = re.compile(
    r"^[ \t]*(?:(?:[-*•]|\d+[.)])[ \t]+)?[*_`\[]*([0-9a-f]{8}[0-9a-f-]*)[*_`\]]*[,;.]?[ \t]*$"
)
_PLAIN_HYPHENS = str.maketrans({mark: "-" for mark in _HYPHENS})


def unwrap(line: str) -> str:
    """Models sometimes write a marker in bold or in a quote; compare without that."""
    return _DECORATION.sub("", line).replace("**:", ":", 1)


def is_bare_marker(line: str) -> bool:
    """A marker that a model left without its colon, alone on its line."""
    return unwrap(line).rstrip(_WRAPPING) in ("CITATIONS", "REFINE")


def clean_answer(text: str, chunk_ids: list[str] | None = None) -> str:
    """Removes addresses, which the model must not write, and its inline source marks.

    With `chunk_ids`, a bare id is taken out only when it is one of them: a reference code of the
    same shape stays.
    """
    known = None if chunk_ids is None else {chunk_id.lower() for chunk_id in chunk_ids}

    def drop(found: re.Match) -> str:
        ids = _UUID.findall(found[0].translate(_PLAIN_HYPHENS))
        if known is None or any(one.lower() in known for one in ids):
            return ""
        return found[0]

    # an invisible space inside a mark, as in "(id:...)", keeps the patterns below from seeing it
    text = _SOURCE_MARK.sub("", text.replace("\u200b", ""))
    text = _BARE_ID.sub(drop, _ID_MARK.sub("", text))
    text = _CUT_ID.sub(
        lambda cut: "" if known is None or any(one.startswith(cut[1]) for one in known) else cut[0],
        text,
    )
    text = _LINK.sub(r"\1", text)
    text = _BRACKETED_URL.sub("", text)
    return _BEFORE_PUNCTUATION.sub("", _URL.sub("", text))


def _parse_ids(value: str) -> list[str]:
    value = re.sub(r"\bid:", " ", value.translate(_PLAIN_HYPHENS), flags=re.IGNORECASE)
    parts = (piece.strip(_WRAPPING + ".:()").lower() for piece in re.split(r"[,;\s]+", value))
    return [part for part in parts if part]


def parse_generation(raw: str, chunk_ids: list[str] | None = None) -> tuple[str, list[str], str | None]:
    lines: list[str] = []
    for line in raw.splitlines():
        found = _SAME_LINE.match(line)
        # a quote or list sign before the marker is decoration, not a sentence
        lines.extend(found.groups() if found and re.search(r"\w", found[1]) else [line])
    citation_ids: list[str] = []
    refine: str | None = None
    answer_end = len(lines)
    listing = False

    for index, raw_line in enumerate(lines):
        line = unwrap(raw_line)
        keyword, colon, value = line.partition(":")
        keyword = keyword.upper() if colon else ""
        if is_bare_marker(raw_line):
            answer_end = min(answer_end, index)
            listing = unwrap(raw_line).startswith("CITATIONS")
        elif keyword in ("CITATIONS", "CITAZIONI"):
            answer_end = min(answer_end, index)
            citation_ids += _parse_ids(value)
            listing = True
        elif keyword == "REFINE":
            answer_end = min(answer_end, index)
            refine = value.strip(_WRAPPING) or None
            listing = False
        elif listing and raw_line.strip():
            # the ids written under the marker, one to a line
            found = _ID_LINE.match(raw_line.translate(_PLAIN_HYPHENS).lower())
            if found:
                citation_ids.append(found[1])
            else:
                listing = False

    answer = clean_answer("\n".join(lines[:answer_end]).strip(), chunk_ids)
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