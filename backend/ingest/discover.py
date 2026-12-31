import re
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin

from ingest.fetch import FORBIDDEN_URL_SUBSTRING, host_allowed
from ingest.models import SourceSpec
from ingest.normattiva import is_act_url


# Pages that answer nobody's question but still turn up in a search: site policies, search
# forms, news, event and press listings, ministry menus, developer manuals, office lists
# and half-empty translations.
_EXCLUDED = re.compile(
    r"cookie|privacy-policy|note-legali|media-policy|informativa-sul-trattamento"
    r"|/ricerca-[a-z]+(/(regione|comune)/.*|/?$)"
    r"|legal-e-privacy|pubblicita-legale|become-a-service-provider|/technical-procedure"
    r"|/comunicazione/eventi/|/comunicati-stampa/|/stampa-e-media/"
    r"|documenti-e-specifiche-tecniche|diventa-fornitore-di-servizi"
    r"|mg_form_submit|//trasparenza\."
    r"|cartaidentita\.interno\.gov\.it/(de|fr|slv)/"
    r"|/ricerca-news/|mur\.gov\.it/it/news/|interno\.gov\.it/it/notizie/|poliziadistato\.it/archivio/"
    r"|/portal/update_language"
    r"|lavoro\.gov\.it/(documenti-e-norme|ministro-e-ministero|pagine/osservatorio)"
    r"|lavoro\.gov\.it/temi-e-priorita/[^/]+/pagine/default"
    r"|//pninclusione|//www\.lavoro\.gov\.it/?$",
    re.IGNORECASE,
)


def excluded(url: str) -> bool:
    return bool(_EXCLUDED.search(url))


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._in_anchor = False
        self._href = ""
        self._text_parts: list[str] = []
        self.anchors: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "a":
            return
        self._in_anchor = True
        self._text_parts = []
        self._href = ""
        for name, value in attrs:
            if name == "href":
                self._href = value or ""
                break

    def handle_endtag(self, tag: str) -> None:
        if tag != "a" or not self._in_anchor:
            return
        self.anchors.append((self._href, "".join(self._text_parts)))
        self._in_anchor = False

    def handle_data(self, data: str) -> None:
        if self._in_anchor:
            self._text_parts.append(data)


def _keyword_match(absolute_url: str, link_text: str, keywords: list[str]) -> bool:
    url_folded = absolute_url.casefold()
    text_folded = link_text.casefold()
    for keyword in keywords:
        folded = keyword.casefold()
        if folded in url_folded or folded in text_folded:
            return True
    return False


def discover(html: str, page_url: str, source: SourceSpec, seen: set[str]) -> list[str]:
    if len(seen) >= source.max_pages:
        return []

    parser = _AnchorParser()
    parser.feed(html)

    found: list[str] = []
    included: set[str] = set()

    for href, text in parser.anchors:
        # A fragment points inside a page, so it must not make a second copy of it.
        absolute = urldefrag(urljoin(page_url, href)).url
        # some official pages still link to themselves over http: a citation should not
        if absolute.startswith("http://"):
            absolute = "https://" + absolute.removeprefix("http://")
        if absolute in seen or absolute in included:
            continue
        if FORBIDDEN_URL_SUBSTRING in absolute or excluded(absolute):
            continue
        if not host_allowed(absolute):
            continue
        # A law is read in full, so only the ones listed in the catalog are taken.
        if is_act_url(absolute):
            continue
        if not _keyword_match(absolute, text, source.keywords):
            continue
        found.append(absolute)
        included.add(absolute)

    return found