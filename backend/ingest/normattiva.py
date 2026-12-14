"""Read a whole law from normattiva.it.

The page of an act holds only its table of contents. Each article is loaded from its
own URL, which needs the session cookie set by the act page.
"""

import html
import re
from collections.abc import Callable, Collection
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from ingest.fetch import FetchResult

_ARTICLE_LINK = re.compile(r"""/atto/caricaArticolo\?[^'"]+""")
_ARTICLE_LABEL = re.compile(r"\bArt\.\s*(\d+(?:[.-]\w+)*)", re.IGNORECASE)
# Notes under an article quote the wording of past amendments, not the law in force.
_AMENDMENT_NOTES = re.compile(r"-{3,}\s*AGGIORNAMENTO|\bAGGIORNAMENTO\s*\(\d+")


class ActError(Exception):
    """The act could not be read in full, so none of it is stored."""


def is_act_url(url: str) -> bool:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").casefold()
    return host.endswith("normattiva.it") and parsed.path == "/uri-res/N2Ls"


def article_links(page: str) -> list[str]:
    """Links to the version in force of every article, in the order of the act."""
    found = (html.unescape(link) for link in _ARTICLE_LINK.findall(page))
    # Links with art.imUpdate point to earlier versions or to the neighbour article.
    return list(dict.fromkeys(link for link in found if "art.imUpdate" not in link))


class _BodyText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._depth = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._depth:
            self.parts.append(" ")
            if tag == "div":
                self._depth += 1
        elif tag == "div" and "bodyTesto" in (dict(attrs).get("class") or "").split():
            self._depth = 1

    def handle_endtag(self, tag: str) -> None:
        if self._depth and tag == "div":
            self._depth -= 1

    def handle_data(self, data: str) -> None:
        if self._depth:
            self.parts.append(data)


def article_text(page: str) -> str:
    parser = _BodyText()
    parser.feed(page)
    text = "".join(parser.parts).replace("((", "").replace("))", "")
    text = _AMENDMENT_NOTES.split(text, maxsplit=1)[0]
    return " ".join(text.split())


def read_act(
    url: str,
    page: str,
    name: str,
    fetch: Callable[[str], FetchResult],
    only: Collection[str] = (),
    skip: Collection[str] = (),
) -> str:
    """Return the act as one text with a heading for each article.

    `only` keeps just the articles with these numbers ("34", "9-bis"), `skip` leaves them out.
    """
    links = article_links(page)
    if not links:
        raise ActError("no articles")

    sections: list[str] = []
    for link in links:
        result = fetch(urljoin(url, link))
        if result.skipped_reason or result.status != 200:
            raise ActError(f"article {result.skipped_reason or result.status}")
        text = article_text(result.body.decode("utf-8", errors="replace"))
        if not text:
            raise ActError("empty article")
        label = _ARTICLE_LABEL.search(text)
        number = label.group(1) if label else None
        if (only and number not in only) or (number is not None and number in skip):
            continue
        heading = f"Art. {number}" if number else name
        # The act's name is part of the text so that search can match it.
        sections.append(f"# {heading}\n{name}. {text}")
    if not sections:
        raise ActError("no article left")
    return "\n".join(sections)
