import re

from app.agent.notes import SERVER_NOTES
from app.rag.language import _clue_language, detect_language, requested_language

MAX_HISTORY_MESSAGES = 6
MAX_CONTENT_CHARS = 500
_QUESTION_CHARS = 200
# A longer message, or one that asks something, is taken as a new question.
_REPLY_WORDS = 10
# A message this short that names no subject of its own may be a follow-up: "and for my wife?"
_FOLLOW_UP_WORDS = 8
_FOLLOW_UP_CHARS = 300
_FOLLOW_UP = re.compile(
    r"\s*(?:"
    # a connector: "and for my wife?", "e per mia moglie?"
    r"(?:and|also|what about|how about|what if|same for|e(?!['’])|ed|anche|invece|e se|e per)\b"
    # a question about the answer just given: "how long does it take?", "quanto tempo ci vuole?"
    r"|(?:how long|how much|how many days|when|where|quanto tempo|quanto costa|quanto|quando|dove)\b"
    r"(?=[^?]{0,30}\b(?:it|that|this|takes?|ci vuole)\b)"
    r")",
    re.IGNORECASE,
)
# "quanto costa?" and "how much?" name nothing either
_BARE_QUESTION = re.compile(
    r"\s*(?:how long|how much|how many days|when|where|quanto tempo|quanto costa|quanto|quando|dove)\s*\??\s*$",
    re.IGNORECASE,
)


def _without_notes(content: str) -> str:
    """The answer as the model wrote it: a note would hide the question it ends with."""
    for note in SERVER_NOTES:
        content = content.replace(f"\n\n{note}", "")
    return content


def _asks(content: str) -> bool:
    return _without_notes(content).rstrip(" \n*_)\"").endswith("?")


def _changes_language(reply: str, asked: str) -> bool:
    """A whole sentence in the other language is a new question, not a reply."""
    if len(reply.split()) < 4 or requested_language(reply):
        return False
    language = _clue_language(reply)
    return language is not None and language != detect_language(asked)[0]


def _shorten(content: str) -> str:
    """Cuts a long message, keeping a question at its end: the next message may answer it."""
    if len(content) <= MAX_CONTENT_CHARS:
        return content
    if not _asks(content):
        return content[:MAX_CONTENT_CHARS]
    question = content.rstrip().splitlines()[-1][-_QUESTION_CHARS:]
    return f"{content[: MAX_CONTENT_CHARS - len(question) - 3]}\n…\n{question}"


def resolve_reply(question: str, history: list[dict]) -> tuple[str, str]:
    """Returns the question being answered and the details given for it since.

    A reply such as "non-EU" says too little to be searched or to tell its language by,
    so the question that led to it is used for both.
    """
    replies: list[str] = []
    earlier = list(history)
    while len(question.split()) <= _REPLY_WORDS and "?" not in question:
        if len(earlier) < 2:
            break
        asked, answer = earlier[-2], earlier[-1]
        if answer["role"] != "assistant" or not _asks(answer["content"]):
            break
        if asked["role"] != "user" or _changes_language(question, asked["content"]):
            break
        replies.insert(0, question)
        question = asked["content"]
        earlier = earlier[:-2]
    return question, "\n".join(replies)


def follow_up_context(question: str, history: list[dict]) -> str:
    """The user's earlier question, when this short message leans on it.

    "and for my wife?" or "how long does it take?" say nothing to search for, so the question
    they belong to steers the search. The match is on how the message opens, because the topic
    of a short message cannot tell a follow-up from a new question: "Come si fa l'ISEE?" scores
    like "e per mia moglie?".
    """
    if len(question.split()) > _FOLLOW_UP_WORDS or not (
        _FOLLOW_UP.match(question) or _BARE_QUESTION.match(question)
    ):
        return ""
    earlier = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
    return _without_notes(earlier)[:_FOLLOW_UP_CHARS]


def trim_history(messages: list[dict]) -> list[dict]:
    kept = messages[-MAX_HISTORY_MESSAGES:]
    out: list[dict] = []
    for msg in kept:
        new_msg = dict(msg)
        content = new_msg.get("content")
        if isinstance(content, str):
            if new_msg.get("role") == "assistant":
                content = _without_notes(content)
            new_msg["content"] = _shorten(content)
        out.append(new_msg)
    return out