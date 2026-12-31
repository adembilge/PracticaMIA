from pathlib import Path

import pytest

from ingest.catalog import load_sources
from ingest.discover import discover, excluded
from ingest.models import SourceSpec

SAMPLE_YAML = """\
sources:
  - id: one
    topic: immigrazione
    name: One
    batch: a
    portal_url: https://www.poliziadistato.it/articolo/225
    urls: ["https://www.poliziadistato.it/articolo/225"]
    keywords: [permesso]
  - id: two
    topic: anagrafe
    name: Two
    batch: a
    portal_url: https://www.anagrafenazionale.interno.it/area-cittadino/
    urls: ["https://www.anagrafenazionale.interno.it/area-cittadino/"]
    keywords: [residenza]
  - id: three
    topic: fisco
    name: Three
    batch: b
    portal_url: https://www.agenziaentrate.gov.it/
    urls: ["https://www.agenziaentrate.gov.it/"]
    keywords: [IMU]
"""


@pytest.fixture
def catalog_path(tmp_path):
    path = tmp_path / "sources.yaml"
    path.write_text(SAMPLE_YAML, encoding="utf-8")
    return path


def test_load_sources_batch_a_returns_two(catalog_path):
    sources = load_sources("a", catalog_path)
    assert len(sources) == 2
    assert all(isinstance(s, SourceSpec) for s in sources)
    assert {s.id for s in sources} == {"one", "two"}


def test_unknown_topic_raises_value_error():
    with pytest.raises(ValueError):
        SourceSpec(
            id="x",
            topic="spor",
            name="X",
            batch="a",
            portal_url="https://example.com",
            urls=["https://example.com"],
            keywords=[],
        )


def test_http_portal_url_raises_value_error():
    with pytest.raises(ValueError):
        SourceSpec(
            id="x",
            topic="immigrazione",
            name="X",
            batch="a",
            portal_url="http://example.com",
            urls=["https://example.com"],
            keywords=[],
        )


def test_load_sources_batch_a_official_catalog():
    sources = load_sources("a")
    assert len(sources) == 14
    # weekly, so that a new enrolment window is not a month late
    assert "unica-iscrizioni" in {s.id for s in sources}
    normattiva = [s for s in sources if s.id.startswith("normattiva-")]
    assert len(normattiva) == 5
    # The 1954 anagrafe law page holds under 200 words, so it never indexes.
    assert "normattiva-anagrafe-legge" not in {s.id for s in sources}
    assert all(s.portal_url == "https://www.normattiva.it/" for s in normattiva)


def test_load_sources_batch_b_official_catalog():
    expected_ids = {
        "agenzia-entrate",
        "inps",
        "inail",
        "sistema-ts",
        "lombardia-sanita-stranieri",
        "lombardia-ticket-esenzioni",
        "lombardia-ricette-prenotazioni",
        "agenzia-codice-fiscale",
        "lavoro-dimissioni",
        "normattiva-orario-lavoro",
        "inps-lavoro-domestico",
        "agenzia-forfetario",
        "agenzia-quadro-rw",
        "lombardia-cambio-medico",
        "lombardia-tessera-sanitaria",
        "agenzia-rimborsi",
        "agenzia-pagamenti-rimborsi",
        "agenzia-prima-casa",
        "agenzia-partita-iva",
    }
    sources = load_sources("b")
    assert len(sources) == 19
    assert {s.id for s in sources} == expected_ids
    assert all(s.batch == "b" for s in sources)


def test_load_sources_batch_c_official_catalog():
    expected_ids = {
        "giustizia",
        "inps-assegno-unico",
        "registro-imprese",
        "cimea",
        "mur",
        "automobilista",
        "locazione",
        "mit-patente",
        "universitaly",
        "inps-isee",
        "normattiva-locazioni-abitative",
        "normattiva-locazioni-urbane",
        "normattiva-codice-strada",
        "giustizia-matrimonio-misto",
        "inps-maternita",
        "inps-bonus-nido",
        "giustizia-carichi-pendenti",
        "mit-rinnovo-patente",
        "normattiva-stato-civile",
    }
    sources = load_sources("c")
    assert len(sources) == 19
    assert {s.id for s in sources} == expected_ids
    assert all(s.batch == "c" for s in sources)


def test_catalog_covers_every_topic():
    topics = {item.topic for item in load_sources("all")}
    assert topics == {
        "immigrazione",
        "cittadinanza",
        "anagrafe",
        "identita_digitale",
        "lavoro_previdenza",
        "fisco",
        "sanita",
        "giustizia",
        "famiglia",
        "impresa",
        "istruzione",
        "mobilita",
        "casa",
    }


def test_catalog_excludes_stale_brochure():
    path = Path(__file__).resolve().parents[1] / "ingest" / "sources.yaml"
    text = path.read_text(encoding="utf-8")
    assert "0554_initaliainregola" not in text


def _discover_source() -> SourceSpec:
    return SourceSpec(
        id="polizia-permesso",
        topic="immigrazione",
        name="polizia permesso",
        batch="a",
        portal_url="https://www.poliziadistato.it/articolo/225",
        urls=["https://www.poliziadistato.it/articolo/225"],
        keywords=["permesso", "soggiorno", "questura", "rinnovo"],
        max_pages=30,
    )


def test_discover_omits_stale_brochure_url():
    source = _discover_source()
    page_url = "https://www.poliziadistato.it/articolo/225"
    html = """
    <a href="/archivio/0554_initaliainregola/permesso">permesso</a>
    <a href="/foo/permesso">Rinnovo</a>
    """
    found = discover(html, page_url, source, set())
    assert found == ["https://www.poliziadistato.it/foo/permesso"]
    assert not any("0554_initaliainregola" in item for item in found)


def test_discover_returns_only_allowed_keyword_link():
    source = _discover_source()
    page_url = "https://www.poliziadistato.it/articolo/225"
    html = """
    <a href="/foo/permesso">Rinnovo</a>
    <a href="https://evil.example/permesso">permesso</a>
    """
    seen: set[str] = set()
    found = discover(html, page_url, source, seen)
    assert found == ["https://www.poliziadistato.it/foo/permesso"]


def test_discover_omits_urls_already_in_seen():
    source = _discover_source()
    page_url = "https://www.poliziadistato.it/articolo/225"
    url = "https://www.poliziadistato.it/foo/permesso"
    html = f'<a href="/foo/permesso">Rinnovo</a>'
    seen = {url}
    found = discover(html, page_url, source, seen)
    assert found == []


def test_discover_returns_empty_when_seen_reaches_max_pages():
    source = _discover_source()
    page_url = "https://www.poliziadistato.it/articolo/225"
    html = '<a href="/foo/permesso">permesso</a>'
    seen = {f"https://www.poliziadistato.it/p{i}" for i in range(30)}
    found = discover(html, page_url, source, seen)
    assert found == []
    assert len(seen) == 30


def test_discover_deduplicates_within_result():
    source = _discover_source()
    page_url = "https://www.poliziadistato.it/articolo/225"
    html = """
    <a href="/foo/permesso">one</a>
    <a href="/foo/permesso">two</a>
    """
    found = discover(html, page_url, source, set())
    assert found == ["https://www.poliziadistato.it/foo/permesso"]


def test_discover_keyword_match_is_case_insensitive():
    source = _discover_source()
    page_url = "https://www.poliziadistato.it/articolo/225"
    html = '<a href="https://www.poliziadistato.it/page">PERMESSO</a>'
    found = discover(html, page_url, source, set())
    assert found == ["https://www.poliziadistato.it/page"]


def test_discover_does_not_follow_links_to_laws():
    html = '<a href="https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:1992;91">permesso</a>'
    page_url = "https://www.poliziadistato.it/articolo/225"
    assert discover(html, page_url, _discover_source(), set()) == []


def test_pages_that_answer_nothing_are_not_followed():
    assert excluded("https://www.spid.gov.it/media-policy/")
    assert excluded("https://www.integrazionemigranti.gov.it/it-it/Ricerca-bandi")
    assert excluded("https://www.integrazionemigranti.gov.it/it-it/Ricerca-news/comune/101/Comuni")
    assert not excluded("https://www.registroimprese.it/ricerca-libera-e-acquisto")

def test_news_and_ministry_menus_are_not_indexed():
    work = "https://www.lavoro.gov.it"
    assert excluded("https://www.integrazionemigranti.gov.it/it-it/Ricerca-news/Dettaglio-news/id/1")
    assert excluded("https://www.mur.gov.it/it/news/venerdi-27112026/universita")
    assert excluded("https://www.interno.gov.it/it/notizie/viterbo-protocollo")
    # a list of the month's articles, stored as one passage of menus
    assert excluded("https://www.poliziadistato.it/archivio/keyword/213")
    assert not excluded("https://www.poliziadistato.it/articolo/225")
    # a language switch opens the same page as a half-empty translation
    assert excluded(
        "https://infoprecompilata.agenziaentrate.gov.it/portale/c/portal/update_language?languageId=de_DE"
    )
    assert excluded(f"{work}/temi-e-priorita/previdenza/Pagine/default")
    assert excluded(f"{work}/documenti-e-norme/interpelli/Pagine/default")
    assert not excluded(f"{work}/strumenti-e-servizi/Dimissioni-volontarie/Pagine/default")
    assert not excluded(
        f"{work}/temi-e-priorita/occupazione/focus-on/riconoscimento-delle-qualifiche/pagine/default"
    )


def test_discover_follows_an_http_link_over_https():
    html = '<a href="http://www.poliziadistato.it/foo/permesso">permesso</a>'
    page_url = "https://www.poliziadistato.it/articolo/225"
    found = discover(html, page_url, _discover_source(), set())
    assert found == ["https://www.poliziadistato.it/foo/permesso"]
