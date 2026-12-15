import json
import time
from pathlib import Path

import pytest

from app.rag.language import detect_language, requested_language


def test_english_question():
    assert detect_language("How do I renew a residence permit?") == ("en", False)


def test_italian_question():
    assert detect_language("Come rinnovo il permesso di soggiorno?") == ("it", False)


def test_turkish_question(monkeypatch):
    monkeypatch.setattr("app.rag.language._top_lang", lambda _text: ("tr", 0.99))
    assert detect_language("Oturum iznimi nasıl yenilerim?") == ("en", True)


def test_below_threshold_word_count_italian(monkeypatch):
    monkeypatch.setattr("app.rag.language._top_lang", lambda _text: ("en", 0.5))
    assert detect_language("come il che per non sono") == ("it", False)


def test_below_threshold_word_count_english(monkeypatch):
    monkeypatch.setattr("app.rag.language._top_lang", lambda _text: ("it", 0.5))
    assert detect_language("how do the and what is") == ("en", False)


def test_word_count_when_top_lang_raises(monkeypatch):
    import langdetect

    def _raise(_text: str):
        raise langdetect.LangDetectException(0, "langdetect failed")

    monkeypatch.setattr("app.rag.language._top_lang", _raise)
    assert detect_language("come il lo la") == ("it", False)


@pytest.mark.parametrize(
    "question",
    [
        "Come assumo una badante?",
        "Chi paga la tassa?",
        "Cambio residenza",
        "Bonus bebè?",
        "Quando scade la patente?",
    ],
)
def test_short_italian_question(question):
    assert detect_language(question) == ("it", False)


@pytest.mark.parametrize(
    "question",
    ["Do I need a codice fiscale?", "Lost my tessera sanitaria", "Where is the questura?"],
)
def test_english_question_with_italian_terms(question):
    assert detect_language(question) == ("en", False)


@pytest.mark.parametrize(
    "question",
    ["¿Cómo renuevo mi permiso de residencia?", "Como faço a minha residência?",
     "Où est-il possible de faire la demande ?", "Wie beantrage ich einen Reisepass?"],
)
def test_other_latin_languages_are_still_refused(question):
    assert detect_language(question) == ("en", True)


@pytest.mark.parametrize(
    "question",
    ["Spid", "SPID", "ISEE", "Naspi domanda", "Tessera sanitaria", "Bonus asilo nido",
     "ISEE scadenza", "730 precompilato", "carta d'identità"],
)
def test_a_few_words_are_never_refused_and_follow_the_interface(question):
    assert detect_language(question)[1] is False
    assert detect_language(question, "it") == ("it", False)
    assert detect_language(question, "en") == ("en", False)


@pytest.mark.parametrize(
    "question", ["student work hours", "VAT number opening", "Fee for citizenship", "Can I come?"]
)
def test_short_english_in_the_english_interface(question):
    assert detect_language(question, "en") == ("en", False)


def test_clue_words_beat_the_interface_language():
    assert detect_language("Is a visa required for Italy?", "it") == ("en", False)
    assert detect_language("Dove rinnovo?", "en") == ("it", False)


@pytest.mark.parametrize(
    "question",
    ["¿Cómo renuevo mi permiso de residencia?", "Comment renouveler mon titre de séjour ?",
     "Si ta rinovoj lejen e qëndrimit?", "كيف أجدد تصريح الإقامة؟", "如何更新居留许可？",
     "Як продовжити посвідку на проживання?", "Wie verlängere ich meine Aufenthaltserlaubnis?"],
)
def test_other_languages_stay_refused_with_an_interface_language(question):
    assert detect_language(question, "it") == ("en", True)


def test_golden_questions_keep_their_language():
    golden = Path(__file__).parent / "golden"
    cases = [
        json.loads(line)
        for name in ("questions.jsonl", "unanswerable.jsonl")
        for line in (golden / name).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    wrong = [
        c["question"] for c in cases if detect_language(c["question"]) != (c["language"], False)
    ]
    assert len(cases) >= 99 and wrong == []


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Please answer in English", "en"),
        ("in english please", "en"),
        ("Rispondimi in italiano", "it"),
        ("Can you explain it in Italian?", "it"),
        ("Rispondi in inglese", "en"),
        ("How do I say residence permit in Italian?", None),
        ("Is there a form in English?", None),
        ("non UE", None),
    ],
)
def test_requested_language(text, language):
    assert requested_language(text) == language


@pytest.mark.parametrize(
    "text",
    [
        "How do I write my name in Italian on the form?",
        "Do I need to write the application in Italian?",
        "How should I reply in Italian to a letter from the Questura?",
    ],
)
def test_a_question_about_a_language_does_not_ask_for_it(text):
    assert requested_language(text) is None


@pytest.mark.parametrize(
    "text",
    [
        "Residence permit renewal",
        "Work permit",
        "Citizenship by marriage",
        "Family reunification",
        "Unemployment benefit",
    ],
)
def test_a_short_english_question_stays_english_in_the_italian_interface(text):
    assert detect_language(text, "it") == ("en", False)


@pytest.mark.parametrize("text", ["." * 7999, "\n" * 7999, ", " * 3999])
def test_a_long_run_of_punctuation_is_read_quickly(text):
    started = time.monotonic()
    assert requested_language(text) is None
    assert time.monotonic() - started < 0.5
