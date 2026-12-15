from __future__ import annotations

import re
from typing import Literal

import langdetect
from langdetect import DetectorFactory, detect_langs

DetectorFactory.seed = 0

_THRESHOLD = 0.80

_ITALIAN_FUNCTION_WORDS = frozenset(
    {"il", "lo", "la", "di", "che", "per", "non", "sono", "come", "una"}
)
_ENGLISH_FUNCTION_WORDS = frozenset({"the", "and", "how", "what", "do", "is", "a", "to"})


# langdetect is often sure and wrong about a short question ("Cambio residenza" reads as
# Spanish), so words that tell the two languages apart are checked first. Words shared with
# Spanish, Portuguese or French are left out.
_ENGLISH_CLUES = frozenset(
    {"how", "what", "the", "where", "when", "which", "can", "does", "should", "my", "need", "lost", "for"}
)
_ITALIAN_CLUES = frozenset(
    {"come", "dove", "chi", "quali", "quanti", "quante", "sono", "serve", "servono", "gli",
     "della", "dello", "degli", "delle", "nella"}
)
# Italian terms also turn up in English questions, so they count only without English words.
_ITALIAN_TERMS = frozenset(
    {"residenza", "permesso", "soggiorno", "cittadinanza", "passaporto", "tassa", "scade",
     "badante", "colf", "bebè"}
)


# Words of a short English question that no other language here shares.
_ENGLISH_TERMS = frozenset(
    {"permit", "renewal", "residence", "citizenship", "marriage", "family", "reunification",
     "unemployment", "benefit", "benefits", "work", "health", "tax", "student", "appointment",
     "driving", "licence", "license"}
)


def _words(text: str) -> set[str]:
    return set(re.findall(r"\b\w+\b", text.lower()))


def _clue_language(text: str) -> Literal["en", "it"] | None:
    words = _words(text)
    english = len(words & _ENGLISH_CLUES)
    italian = len(words & _ITALIAN_CLUES)
    if english > italian:
        return "en"
    if italian > english:
        return "it"
    if not english and words & _ITALIAN_TERMS:
        return "it"
    if not italian and words & _ENGLISH_TERMS:
        return "en"
    return None


def _top_lang(text: str) -> tuple[str, float]:
    results = detect_langs(text)
    top = results[0]
    return top.lang, top.prob


def _word_count_branch(
    text: str, fallback: Literal["en", "it"] | None = None
) -> tuple[Literal["en", "it"], bool]:
    words = _words(text)
    italian = len(words & _ITALIAN_FUNCTION_WORDS)
    english = len(words & _ENGLISH_FUNCTION_WORDS)
    if italian > english:
        return ("it", False)
    if fallback and not english:
        return (fallback, False)
    return ("en", False)


def _is_a_few_latin_words(text: str) -> bool:
    """Too little for langdetect, which reads "Spid" or "Naspi domanda" as another language."""
    letters = [char for char in text if char.isalpha()]
    return len(re.findall(r"\w+", text)) <= 3 and all(char < "\u0250" for char in letters)


# only where it is said to us: "how should I reply in Italian?" asks about a letter. The runs of
# punctuation are bounded: unbounded, a message of 8,000 dots took six seconds to read.
_TO_US = r"(?:^|[.?!,;:\n])\W{0,20}(?:(?:please|can you|could you|per favore|puoi|potresti)\W{1,20})*"

_ASKED_FOR = (
    re.compile(
        _TO_US + r"(?:(?:answer|reply|respond|write|explain)(?:\s+\w+){0,2}\s+in\s+(english|italian)\b"
        r"|(?:rispondi|rispondimi|rispondere|scrivi|scrivimi|scrivere|spiega|spiegami|spiegalo"
        r"|spiegare|parla|parlami)(?:\s+\w+){0,2}\s+in\s+(inglese|italiano)\b)",
        re.IGNORECASE,
    ),
    # the whole message, as in "in English please"
    re.compile(
        r"^\W*(?:(?:please|per favore)\W+)?(?:in\s+)?(english|italian|inglese|italiano)"
        r"(?:\W+(?:please|per favore))?\W*$",
        re.IGNORECASE,
    ),
)


def requested_language(text: str) -> Literal["en", "it"] | None:
    """The language the person asked to be answered in, if they said so."""
    for pattern in _ASKED_FOR:
        found = pattern.search(text)
        if found:
            name = next(group for group in found.groups() if group).lower()
            return "en" if name in ("english", "inglese") else "it"
    return None


def detect_language(
    text: str, fallback: Literal["en", "it"] | None = None
) -> tuple[Literal["en", "it"], bool]:
    """Returns the language and whether it is unsupported.

    `fallback`, the language of the interface, decides when the text itself says too little.
    """
    clue = _clue_language(text)
    if clue:
        return (clue, False)

    few = _is_a_few_latin_words(text)
    if few and fallback:
        return (fallback, False)

    try:
        lang, prob = _top_lang(text)
    except langdetect.LangDetectException:
        return _word_count_branch(text, fallback)

    if prob >= _THRESHOLD:
        if lang == "en":
            return ("en", False)
        if lang == "it":
            return ("it", False)
        if not few:
            return ("en", True)

    return _word_count_branch(text, fallback)
