import pytest

from app.agent.numbers import with_digits


@pytest.mark.parametrize(
    ("written", "shown"),
    [
        ("cumulabili per cinquantadue settimane", "cumulabili per cinquantadue (52) settimane"),
        ("entro venti giorni", "entro venti (20) giorni"),
        ("ventuno e ventotto", "ventuno (21) e ventotto (28)"),
        ("centoventi giorni", "centoventi (120) giorni"),
        ("trentatré mesi", "trentatré (33) mesi"),
        ("cento", "cento (100)"),
    ],
)
def test_a_number_in_words_is_shown_with_its_digits(written, shown):
    assert with_digits(written) == shown


@pytest.mark.parametrize("text", ["tre otto uno", "ventesimo", "1.040 ore", "venticinque12", "la tredicesima"])
def test_other_words_and_small_numbers_stay(text):
    assert with_digits(text) == text
