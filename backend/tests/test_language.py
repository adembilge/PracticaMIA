import pytest

from app.rag.language import detect_language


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
