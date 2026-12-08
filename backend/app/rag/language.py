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
    {"how", "what", "the", "where", "when", "which", "can", "does", "should", "my", "need", "lost"}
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
    return None


def _top_lang(text: str) -> tuple[str, float]:
    results = detect_langs(text)
    top = results[0]
    return top.lang, top.prob


def _word_count_branch(text: str) -> tuple[Literal["en", "it"], bool]:
    words = _words(text)
    italian = len(words & _ITALIAN_FUNCTION_WORDS)
    english = len(words & _ENGLISH_FUNCTION_WORDS)
    if italian > english:
        return ("it", False)
    return ("en", False)


def detect_language(text: str) -> tuple[Literal["en", "it"], bool]:
    clue = _clue_language(text)
    if clue:
        return (clue, False)

    try:
        lang, prob = _top_lang(text)
    except langdetect.LangDetectException:
        return _word_count_branch(text)

    if prob >= _THRESHOLD:
        if lang == "en":
            return ("en", False)
        if lang == "it":
            return ("it", False)
        return ("en", True)

    return _word_count_branch(text)