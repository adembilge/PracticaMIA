import re
from pathlib import Path

from app import answers
from app.pages import build, to_html
from ingest.answers import page_name, preset_questions, stale_pages, write_draft
from ingest.upsert import text_hash

QUESTION = "Come rinnovo il permesso di soggiorno?"
CITATION = {
    "chunk_id": "1",
    "title": "Permesso",
    "url": "https://www.poliziadistato.it/x",
    "heading": "",
    "fetched_at": "2026-11-01",
    "passage": "Entro 60 giorni.",
}


def _draft(directory: Path) -> Path:
    write_draft(directory, "it", QUESTION, "Entro **60** giorni.", [CITATION])
    return directory / f"{page_name('it', QUESTION)}.md"


def _check(path: Path) -> None:
    text = path.read_text(encoding="utf-8").replace("checked:\n", "checked: 2026-12-08\n")
    path.write_text(text, encoding="utf-8")
    answers._by_question.cache_clear()


def test_an_unchecked_draft_is_neither_served_nor_published(monkeypatch, tmp_path: Path):
    _draft(tmp_path / "pages")
    monkeypatch.setattr(answers, "PAGES_DIR", tmp_path / "pages")
    answers._by_question.cache_clear()

    assert answers.stored_answer(QUESTION) is None
    assert build(tmp_path / "static", tmp_path / "pages") == 0
    assert not (tmp_path / "static" / "answers").exists()


def test_a_checked_page_is_served_and_published(monkeypatch, tmp_path: Path):
    path = _draft(tmp_path / "pages")
    _check(path)
    monkeypatch.setattr(answers, "PAGES_DIR", tmp_path / "pages")

    answer, citations = answers.stored_answer("  come rinnovo il permesso di soggiorno ")
    assert answer == "Entro **60** giorni."
    assert citations == [CITATION]

    assert build(tmp_path / "static", tmp_path / "pages") == 1
    page = (tmp_path / "static" / "answers" / path.stem / "index.html").read_text(encoding="utf-8")
    assert "<strong>60</strong>" in page
    assert CITATION["url"] in page
    assert f"/answers/{path.stem}</loc>" in (tmp_path / "static" / "sitemap.xml").read_text()


def test_markup_from_the_model_is_escaped():
    out = to_html("<script>x</script>\n\n- uno\n- due\n\n| a | b |\n|---|---|\n| 1 | 2 |")

    assert "<script>" not in out
    assert out.count("<li>") == 2
    assert "<td>2</td>" in out


def test_a_page_whose_passage_changed_is_flagged():
    pages = [{"name": "p", "sources": [{"passage_hash": text_hash("Entro 60 giorni.")}]}]

    assert stale_pages(pages, lambda _hashes: set()) == ["p"]
    assert stale_pages(pages, lambda hashes: set(hashes)) == []


def test_preset_questions_are_read_with_their_language():
    source = 'a: { en: ["How?", "Why?"], it: ["Come?"] }, b: { en: ["How?"], it: [] }'

    assert preset_questions(source) == [("en", "How?"), ("en", "Why?"), ("it", "Come?")]


def test_a_year_at_the_start_of_a_line_is_not_a_list():
    assert "<ol" not in to_html("La legge è del\n2024. Da allora vale così.")


def test_numbering_goes_on_after_a_paragraph():
    out = to_html("1. Primo\n\nDettaglio.\n\n1. Secondo")

    assert '<ol start="2">' in out


def test_an_indented_line_stays_in_its_item():
    out = to_html("1. Primo\n   ancora il primo\n2. Secondo")

    assert out.count("<ol") == 1
    assert "<li>Primo ancora il primo</li>" in out


def test_code_fences_and_breaks_are_not_shown():
    out = to_html("```\ncodice\n```\n\n| a | b |\n|---|---|\n| 1<br>2 | 3 |")

    assert "```" not in out
    assert "<td>1 2</td>" in out


def test_a_table_needs_no_outer_pipe():
    out = to_html("Voce | Costo\n--- | ---\nKit | 30\n\nFine")

    assert "<th>Voce</th>" in out
    assert "<td>30</td>" in out


def test_no_published_answer_has_a_space_before_punctuation():
    narrow = re.compile("[  ]+(?=[.,;:!?](?:\s|$))", re.MULTILINE)

    assert [page["name"] for page in answers.load_pages() if narrow.search(page["answer"])] == []


def test_a_list_introduced_anew_starts_at_one():
    from app.pages import to_html

    html = to_html("**Documenti:**\n\n1. Passaporto\n2. Foto\n\n**Passaggi:**\n\n1. Compila")

    assert html.count('<ol start="1">') == 2


def test_check_leaves_an_unchecked_page_alone(monkeypatch, capsys):
    from ingest import answers as ingest_answers

    monkeypatch.setattr(ingest_answers, "checked_pages", lambda: [])
    monkeypatch.setattr(ingest_answers, "_indexed", lambda _hashes: set())
    assert ingest_answers.main(["check"]) == 0
    assert "Pages to review: 0" in capsys.readouterr().out
