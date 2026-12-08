"""Names a page when its own title would tell a reader nothing on a source card."""

import re
from urllib.parse import unquote, urlsplit

# Left behind by an editor or a template, or the same on every page of a site.
_EMPTY = {
    "",
    "document",
    "layout 1",
    "news",
    "presentazione standard di powerpoint",
    "ministero della giustizia",
    "anagrafe nazionale – unica. per tutti.",
}
# Says something, but not about what.
_VAGUE = {
    "a chi interessa",
    "assistenza",
    "che cos'è",
    "cittadini",
    "citizens",
    "come fare domanda",
    "come funziona",
    "faq",
    "home",
    "homepage",
    "normativa",
}
_FILLER = {"pagine", "default", "home", "index.php", "portale"}
_EXTENSION = re.compile(r"\.(pdf|html?|page|aspx|wp)$", re.IGNORECASE)


def _page_name(url: str) -> str:
    """The words of the last telling part of the address, or ''."""
    parts = [unquote(part) for part in urlsplit(url).path.split("/")]
    # some sites put an identifier after the file name
    files = [part for part in parts if part.lower().endswith(".pdf")]
    parts = files or [part for part in parts if part.lower() not in _FILLER | {""}]
    if not parts:
        return ""
    name = " ".join(re.sub(r"[-_+]+", " ", _EXTENSION.sub("", parts[-1])).split())
    if not 4 <= len(name) <= 80 or "." in name or not re.search(r"[^\W\d]{3}", name):
        return ""
    return name[0].upper() + name[1:]


def readable_title(title: str, source_name: str, url: str) -> str:
    title = " ".join(title.split())
    key = title.casefold().replace("’", "'")
    if key in _EMPTY:
        name = _page_name(url)
        return f"{name} · {source_name}" if name else source_name
    if key in _VAGUE:
        return f"{title} · {source_name}"
    return title
