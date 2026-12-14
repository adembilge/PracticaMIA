"""Italian numbers written in words, shown with their digits.

A model that reads "cinquantadue settimane" has been seen to write 42 every time. Putting the
digits next to the word takes the conversion away from it.
"""

import re

_TENS = {
    "venti": 20,
    "trenta": 30,
    "quaranta": 40,
    "cinquanta": 50,
    "sessanta": 60,
    "settanta": 70,
    "ottanta": 80,
    "novanta": 90,
}
_TEENS = {
    "undici": 11,
    "dodici": 12,
    "tredici": 13,
    "quattordici": 14,
    "quindici": 15,
    "sedici": 16,
    "diciassette": 17,
    "diciotto": 18,
    "diciannove": 19,
}
_UNITS = {
    "uno": 1,
    "due": 2,
    "tre": 3,
    "tré": 3,
    "quattro": 4,
    "cinque": 5,
    "sei": 6,
    "sette": 7,
    "otto": 8,
    "nove": 9,
}
_WORD = re.compile(r"\b(?:cento)?[a-zé]+\b", re.IGNORECASE)


def _below_hundred(word: str) -> int | None:
    if word in _TEENS:
        return _TEENS[word]
    for tens, value in _TENS.items():
        if word == tens:
            return value
        # "ventuno" and "ventotto" lose the vowel of the tens
        stem = tens[:-1]
        rest = word[len(tens) :] if word.startswith(tens) else None
        if rest is None and word.startswith(stem) and word[len(stem) :] in ("uno", "otto"):
            rest = word[len(stem) :]
        if rest in _UNITS:
            return value + _UNITS[rest]
    return None


def number_in_words(word: str) -> int | None:
    """The value of a written number from 11 to 199, or None for any other word."""
    word = word.casefold()
    hundreds = 0
    if word.startswith("cento"):
        hundreds, word = 100, word[len("cento") :]
        if not word:
            return 100
    value = _below_hundred(word)
    if value is None:
        return None
    return hundreds + value


def with_digits(text: str) -> str:
    def add(found: re.Match) -> str:
        value = number_in_words(found[0])
        return found[0] if value is None else f"{found[0]} ({value})"

    return _WORD.sub(add, text)
