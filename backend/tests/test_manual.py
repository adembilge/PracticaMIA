from datetime import date
from pathlib import Path

import pytest

from ingest.__main__ import main
from ingest.chunk import chunk_text
from ingest.manual import (
    MANUAL_DIR,
    STALE_AFTER_DAYS,
    ManualPageError,
    indexed_text,
    load_pages,
    manual_source_ids,
    parse_page,
    run_manual,
    source_for,
)
from test_embed_prefix import FakeEmbedder
from test_ingest_run import MemoryIngestStore

URL = "https://www.salute.gov.it/new/it/faq/esempio/"
TODAY = date(2026, 12, 14)


def _header(**changes) -> str:
    fields = {
        "url": URL,
        "title": "FAQ di prova",
        "publisher": "Ministero della Salute",
        "topic": "sanita",
        "taken_on": "2026-12-01",
    }
    fields.update(changes)
    return "---\n" + "\n".join(f"{k}: {v}" for k, v in fields.items() if v is not None) + "\n---\n"


def _body(extra: str = "") -> str:
    filler = " ".join(["parola"] * 220)
    return (
        "# FAQ di prova\n\nIntroduzione. Aggiornato il 09/01/2025.\n\n"
        "## Soggiorno per studio. Ho diritto all'assistenza?\n\n"
        "Sì, puoi iscriverti volontariamente al SSN con un contributo di 700 euro.\n\n"
        "## Sono una lavoratrice alla pari. Ho diritto all'assistenza?\n\n"
        "Puoi iscriverti con un contributo di 1200 euro.\n\n"
        f"- {filler}\n{extra}"
    )


def _write(folder: Path, name: str = "pagina.md", header: str | None = None, body: str | None = None):
    path = folder / name
    path.write_text((header if header is not None else _header()) + (body or _body()), encoding="utf-8")
    return path


def test_a_complete_file_is_read(tmp_path):
    page = parse_page(_write(tmp_path), TODAY)
    assert page.url == URL
    assert page.topic == "sanita"
    assert page.taken_on == date(2026, 12, 1)
    assert page.title == "FAQ di prova"


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"url": None}, "url is missing"),
        ({"title": None}, "title is missing"),
        ({"publisher": None}, "publisher is missing"),
        ({"topic": None}, "topic is missing"),
        ({"taken_on": None}, "taken_on is missing"),
        ({"topic": "sport"}, "unknown topic"),
        ({"url": "http://www.salute.gov.it/x"}, "not an https address"),
        ({"url": "https://www.esempio-privato.com/x"}, "allowed official host"),
        ({"url": "https://salute.gov.it.example.com/x"}, "allowed official host"),
        ({"taken_on": "ieri"}, "must be a date"),
        ({"taken_on": "2027-01-01"}, "in the future"),
        ({"page_updated": "forse"}, "must be a date"),
    ],
)
def test_a_file_with_a_wrong_header_is_refused(tmp_path, changes, message):
    path = _write(tmp_path, header=_header(**changes))
    with pytest.raises(ManualPageError, match=message):
        parse_page(path, TODAY)


def test_a_file_without_a_header_or_with_a_short_text_is_refused(tmp_path):
    bare = tmp_path / "bare.md"
    bare.write_text("# Solo un titolo\n\nUn paragrafo.", encoding="utf-8")
    with pytest.raises(ManualPageError, match="must start with a header"):
        parse_page(bare, TODAY)
    short = _write(tmp_path, "short.md", body="# FAQ\n\n## Una domanda?\n\nUna risposta breve.")
    with pytest.raises(ManualPageError, match="too short"):
        parse_page(short, TODAY)


def test_two_files_for_one_page_are_refused(tmp_path):
    _write(tmp_path, "a.md")
    _write(tmp_path, "b.md")
    with pytest.raises(ManualPageError, match="same page"):
        load_pages(tmp_path, TODAY)


def test_a_missing_folder_means_no_pages(tmp_path):
    assert load_pages(tmp_path / "nothing", TODAY) == []


def test_each_question_becomes_a_passage_that_holds_the_question(tmp_path):
    page = parse_page(_write(tmp_path), TODAY)
    chunks = chunk_text(indexed_text(page))
    study = [c for c in chunks if c.heading.startswith("Soggiorno per studio")]
    assert len(study) == 1
    # a search matches the words of the passage, so the question has to be among them
    assert study[0].content.startswith("Soggiorno per studio. Ho diritto all'assistenza?")
    assert "700 euro" in study[0].content
    assert "1200 euro" not in study[0].content
    assert not any("# " in c.content for c in chunks)


def test_a_manual_page_is_stored_with_the_day_it_was_copied(tmp_path):
    page = parse_page(_write(tmp_path), TODAY)
    store = MemoryIngestStore()
    assert run_manual([page], FakeEmbedder(), store, TODAY) == 0
    stored = store.documents_by_url[URL]
    assert stored["fetched_at"].startswith("2026-12-01")
    assert stored["topic"] == "sanita"
    assert stored["source_id"] == "manual-salute-gov-it-sanita"
    assert store.sources["manual-salute-gov-it-sanita"]["name"] == "Ministero della Salute (copied by hand)"
    assert store.chunks_by_doc_id[stored["id"]]


def test_a_second_run_changes_nothing(tmp_path, capsys):
    page = parse_page(_write(tmp_path), TODAY)
    store = MemoryIngestStore()
    run_manual([page], FakeEmbedder(), store, TODAY)
    capsys.readouterr()
    run_manual([page], FakeEmbedder(), store, TODAY)
    assert "unchanged=1" in capsys.readouterr().out


def test_a_file_taken_out_of_the_folder_takes_its_page_out(tmp_path):
    first = parse_page(_write(tmp_path, "one.md"), TODAY)
    other_url = "https://www.salute.gov.it/new/it/tema/altro/"
    second = parse_page(
        _write(tmp_path, "two.md", header=_header(url=other_url), body=_body(" extra")), TODAY
    )
    store = MemoryIngestStore()
    run_manual([first, second], FakeEmbedder(), store, TODAY)
    assert set(store.documents_by_url) == {URL, other_url}
    run_manual([first], FakeEmbedder(), store, TODAY)
    assert set(store.documents_by_url) == {URL}


def test_pages_of_another_source_are_left_alone(tmp_path):
    page = parse_page(_write(tmp_path), TODAY)
    store = MemoryIngestStore()
    store.insert_document(
        source_id="sistema-ts",
        url="https://sistemats1.sanita.finanze.it/portale/x",
        title="x",
        topic="sanita",
        language="it",
        fetched_at="2026-11-01T00:00:00+00:00",
        content_hash="h",
    )
    run_manual([page], FakeEmbedder(), store, TODAY)
    assert "https://sistemats1.sanita.finanze.it/portale/x" in store.documents_by_url


def test_an_old_copy_is_flagged(tmp_path, capsys):
    page = parse_page(_write(tmp_path, header=_header(taken_on="2026-01-01")), TODAY)
    run_manual([page], FakeEmbedder(), MemoryIngestStore(), TODAY)
    assert (TODAY - page.taken_on).days > STALE_AFTER_DAYS
    assert "read the page again" in capsys.readouterr().out


def test_a_fresh_copy_is_not_flagged(tmp_path, capsys):
    page = parse_page(_write(tmp_path), TODAY)
    run_manual([page], FakeEmbedder(), MemoryIngestStore(), TODAY)
    assert "read the page again" not in capsys.readouterr().out


def test_pages_of_one_site_and_topic_share_a_source(tmp_path):
    a = parse_page(_write(tmp_path, "a.md"), TODAY)
    b = parse_page(
        _write(tmp_path, "b.md", header=_header(url="https://www.salute.gov.it/altra/"), body=_body(" x")),
        TODAY,
    )
    assert source_for(a).id == source_for(b).id
    other_topic = parse_page(
        _write(tmp_path, "c.md", header=_header(url="https://www.salute.gov.it/terza/", topic="immigrazione")),
        TODAY,
    )
    assert source_for(other_topic).id != source_for(a).id


def test_the_shipped_pages_are_valid_and_say_what_the_ministry_says():
    pages = load_pages(MANUAL_DIR)
    assert {page.url.split("/")[2] for page in pages} == {"www.salute.gov.it"}
    assert all(page.topic == "sanita" for page in pages)
    faq = next(page for page in pages if "/faq/" in page.url)
    chunks = chunk_text(indexed_text(faq))
    study = next(c for c in chunks if c.heading.startswith("Soggiorno regolarmente per studio"))
    assert "volontariamente" in study.content and "700 euro" in study.content
    au_pair = next(c for c in chunks if c.heading.startswith("Sono una lavoratrice domestica collocata alla pari"))
    assert "1200 euro" in au_pair.content and "700 euro" not in au_pair.content


def test_the_clean_up_of_old_sources_keeps_the_manual_ones(monkeypatch):
    class PruneStore(MemoryIngestStore):
        kept: set[str] | None = None

        def upsert_profile(self, *_args) -> None:
            pass

        def prune_sources(self, keep: set[str]) -> None:
            self.kept = keep

    store = PruneStore()
    monkeypatch.setattr("ingest.__main__.get_supabase", lambda: object())
    monkeypatch.setattr("ingest.__main__.SupabaseIngestStore", lambda _client: store)
    monkeypatch.setattr("ingest.__main__.Embedder", FakeEmbedder)
    monkeypatch.setattr("ingest.__main__.run_batch", lambda *_args: 0)

    assert main(["run", "--batch", "a"]) == 0
    assert store.kept is not None
    assert manual_source_ids() <= store.kept
    assert "manual-salute-gov-it-sanita" in store.kept
    assert "sistema-ts" in store.kept


def test_the_manual_command_loads_the_folder(monkeypatch, capsys):
    store = MemoryIngestStore()
    monkeypatch.setattr("ingest.__main__.get_supabase", lambda: object())
    monkeypatch.setattr("ingest.__main__.SupabaseIngestStore", lambda _client: store)
    monkeypatch.setattr("ingest.__main__.Embedder", FakeEmbedder)

    assert main(["manual"]) == 0
    assert len(store.documents_by_url) == len(load_pages())
    assert "chunk_count=" in capsys.readouterr().out


def test_the_manual_command_stops_on_a_bad_file(monkeypatch, capsys):
    def broken():
        raise ManualPageError("pagina.md: topic is missing from the header")

    monkeypatch.setattr("ingest.__main__.load_pages", broken)
    monkeypatch.setattr("ingest.__main__.get_supabase", lambda: pytest.fail("must not reach the database"))
    assert main(["manual"]) == 2
    assert "topic is missing" in capsys.readouterr().err
