import pytest

from ingest.fetch import FetchResult
from ingest.normattiva import ActError, article_links, article_text, is_act_url, read_act

ACT_URL = "https://www.normattiva.it/uri-res/N2Ls?urn:nir:stato:legge:1992-02-05;91"

ACT_PAGE = """
<a onclick="showArticle('/atto/caricaArticolo?art.versione=2&amp;art.idArticolo=9&amp;x=1')">9</a>
<a onclick="showArticle('/atto/caricaArticolo?art.versione=1&amp;art.idArticolo=9&amp;art.imUpdate=true')">orig.</a>
<a onclick="showArticle('/atto/caricaArticolo?art.versione=3&amp;art.idArticolo=10&amp;x=1')">10</a>
"""


def _article(body: str) -> str:
    return (
        '<div class="vigore">Testo in vigore dal:</div>'
        f'<div class="bodyTesto"><h2>Art. 9-bis</h2><div><div>{body}</div></div></div>'
        '<div class="nav">articolo successivo</div>'
    )


def _fetch(body: bytes, status: int = 200):
    def fetch(url: str) -> FetchResult:
        return FetchResult(
            url=url,
            status=status,
            content_type="text/html",
            body=body,
            skipped_reason=None,
        )

    return fetch


def test_only_act_pages_are_read_as_acts():
    assert is_act_url(ACT_URL)
    assert not is_act_url("https://www.normattiva.it/")
    assert not is_act_url("https://example.com/uri-res/N2Ls?urn:nir:stato:legge:1992;91")


def test_article_links_keep_only_versions_in_force():
    assert article_links(ACT_PAGE) == [
        "/atto/caricaArticolo?art.versione=2&art.idArticolo=9&x=1",
        "/atto/caricaArticolo?art.versione=3&art.idArticolo=10&x=1",
    ]


def test_article_text_keeps_the_body_and_drops_amendment_notes():
    page = _article("1. ((Il testo)) vigente. ----------- AGGIORNAMENTO (3) Testo vecchio.")
    assert article_text(page) == "Art. 9-bis 1. Il testo vigente."


def test_read_act_gives_each_article_a_heading():
    text = read_act(ACT_URL, ACT_PAGE, "Legge 91/1992", _fetch(_article("1. Testo.").encode()))
    assert text.splitlines() == [
        "# Art. 9-bis",
        "Legge 91/1992. Art. 9-bis 1. Testo.",
    ] * 2


@pytest.mark.parametrize(
    "page,fetch",
    [
        ("<p>no links</p>", _fetch(b"")),
        (ACT_PAGE, _fetch(b"", status=500)),
        (ACT_PAGE, _fetch(b"<p>session expired</p>")),
    ],
)
def test_read_act_refuses_a_partial_act(page, fetch):
    with pytest.raises(ActError):
        read_act(ACT_URL, page, "Legge 91/1992", fetch)


def _numbered_fetch():
    def fetch(url: str) -> FetchResult:
        number = "9" if "idArticolo=9" in url else "10"
        body = (
            '<div class="bodyTesto"><h2>Art. %s</h2><div><div>Testo %s.</div></div></div>'
            % (number, number)
        )
        return FetchResult(
            url=url, status=200, content_type="text/html", body=body.encode(), skipped_reason=None
        )

    return fetch


def test_read_act_keeps_only_the_articles_asked_for():
    text = read_act(ACT_URL, ACT_PAGE, "Legge 91/1992", _numbered_fetch(), only=["10"])
    assert text.splitlines() == ["# Art. 10", "Legge 91/1992. Art. 10 Testo 10."]


def test_read_act_leaves_out_the_articles_to_skip():
    text = read_act(ACT_URL, ACT_PAGE, "Legge 91/1992", _numbered_fetch(), skip=["10"])
    assert text.splitlines() == ["# Art. 9", "Legge 91/1992. Art. 9 Testo 9."]


def test_read_act_refuses_when_no_article_is_left():
    with pytest.raises(ActError):
        read_act(ACT_URL, ACT_PAGE, "Legge 91/1992", _numbered_fetch(), only=["77"])
