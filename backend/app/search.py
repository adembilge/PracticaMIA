"""Finding words in the reader's own chats."""

import re

# the matches looked at for one search, newest first
MAX_MATCHES = 200

_ACCENTED = {"a": "aàáâãä", "e": "eèéêë", "i": "iìíîï", "o": "oòóôõö", "u": "uùúûü", "c": "cç"}
_PLAIN = {variant: plain for plain, variants in _ACCENTED.items() for variant in variants}
_CONTEXT = 40


def search_pattern(query: str) -> str:
    """A case-insensitive regex, read alike by Python and Postgres, that ignores accents."""
    parts = []
    for char in " ".join(query.split()).lower():
        plain = _PLAIN.get(char, char)
        parts.append(f"[{_ACCENTED[plain]}]" if plain in _ACCENTED else re.escape(char))
    return "".join(parts)


def _tidy(text: str) -> str:
    """Drops the Markdown marks and citation numbers of an answer."""
    return re.sub(r"\s+", " ", re.sub(r"【\d+】|[*#>`|]", "", text))


def excerpt(content: str, pattern: str) -> dict[str, str] | None:
    """The first match with a little of the text around it."""
    found = re.search(pattern, content, re.IGNORECASE)
    if found is None:
        return None
    before = _tidy(content[: found.start()]).lstrip()
    after = _tidy(content[found.end() :]).rstrip()
    if len(before) > _CONTEXT:
        before = "…" + before[-_CONTEXT:]
    if len(after) > _CONTEXT:
        after = after[:_CONTEXT] + "…"
    return {"before": before, "match": found.group(), "after": after}
