import logging
from itertools import zip_longest
from typing import Callable

import httpx

from app.agent.gateway import GatewayError, gateway_stream
from app.agent.history import follow_up_context, resolve_reply
from app.agent.notes import CUT_SHORT, EXPIRED_TOO_LONG, PARTLY_READ
from app.agent.parse import parse_generation, validate_citations
from app.agent.prompt import build_prompt
from app.agent.split import is_long, parse_parts, split_messages
from app.agent.translate import parse_translation, translation_messages
from app.config import get_settings
from app.documents import CUT_MARK
from app.rag.language import detect_language, requested_language
from app.rag.retrieve import (
    PASSAGES,
    expiry_rule_passage,
    mentions_expired_permit,
    portal_reply,
    retrieve_chunks,
    route_topic,
)

logger = logging.getLogger(__name__)

# Given when a question in another language cannot be translated; in the language of the
# interface, since the question is in neither
_UNSUPPORTED_ANSWER = {
    "en": (
        "PracticaMIA answers in English and Italian. "
        "Ask your question again in one of those languages."
    ),
    "it": (
        "PracticaMIA risponde in inglese e in italiano. "
        "Fai di nuovo la domanda in una di queste lingue."
    ),
}

# A question about an attached letter rarely names its subject, so its opening joins the search.
_SEARCH_CONTEXT_CHARS = 1500
# Fewer and shorter passages make room for the document in the model request. Some pages
# (tables, indexes) pack over 10,000 characters into one passage.
_PASSAGES_WITH_DOCUMENT = 3
_PASSAGE_CHARS_WITH_DOCUMENT = 2500

# Groq's free tier refuses outright a request near 8,000 tokens. Pages full of tables run at little
# over 2 characters a token, so this leaves room for them.
_REQUEST_CHARS = 15000
_MIN_PASSAGES_CHARS = 4000
# When the question alone nearly fills the request, the passages and the document shrink further.
_LEAST_PASSAGES_CHARS = 1000
_LEAST_DOCUMENT_CHARS = 1000
# what the id, title, date and heading of the passages take
_PASSAGE_LABEL_CHARS = 1000


# a long question gets at most this many passages, so that the parts of it all have a place
_PASSAGES_FOR_PARTS = 7


def _question_parts(question: str, complete: Callable) -> list[str]:
    """The questions inside a long message, or none when the model cannot be asked."""
    if not is_long(question):
        return []
    try:
        return parse_parts("".join(iter_model_chunks(split_messages(question), complete, {})))
    except Exception as error:
        # the search of the whole question still stands
        logger.warning("splitting a long question failed (%s)", type(error).__name__)
        return []


class EmptyAnswer(RuntimeError):
    """The model wrote nothing to show: nothing should be saved or charged."""

def _interleave(first: list[dict], second: list[dict], limit: int) -> list[dict]:
    """Alternates the two result lists, starting with the first, without repeats."""
    pairs = zip_longest(first, second)
    unique = {chunk["id"]: chunk for pair in pairs for chunk in pair if chunk}
    return list(unique.values())[:limit]


def _interleave_all(lists: list[list[dict]], limit: int) -> list[dict]:
    """The first of each list, then the second of each, and so on, without repeats."""
    unique = {chunk["id"]: chunk for group in zip_longest(*lists) for chunk in group if chunk}
    return list(unique.values())[:limit]


def _fit(chunks: list[dict], room: int) -> list[dict]:
    """Cuts the longest passages until all of them together take `room` characters."""
    lengths = sorted(len(chunk["content"]) for chunk in chunks)
    for done, length in enumerate(lengths):
        share = room // (len(lengths) - done)
        if length > share:
            return [{**chunk, "content": chunk["content"][:share]} for chunk in chunks]
        room -= length
    return chunks


def _fit_after_best(chunks: list[dict], room: int) -> list[dict]:
    """Like `_fit`, but the best passage is cut last: a page often ends with its fees.

    It takes at most half of the room, so that a page full of tables does not starve the others.
    """
    if len(chunks) < 2 or sum(len(chunk["content"]) for chunk in chunks) <= room:
        return _fit(chunks, room)
    best = chunks[0]
    others = sum(len(chunk["content"]) for chunk in chunks[1:])
    # what the others do not need is the best passage's too
    share = min(len(best["content"]), max(room // 2, room - others))
    return [{**best, "content": best["content"][:share]}, *_fit(chunks[1:], room - share)]


def _bounded_prompt(state: dict) -> list[dict]:
    empty = [{**chunk, "content": ""} for chunk in state["chunks"]]
    rest = sum(len(message["content"]) for message in build_prompt({**state, "chunks": empty}))
    room = max(_LEAST_PASSAGES_CHARS, _REQUEST_CHARS - rest)
    return build_prompt({**state, "chunks": _fit_after_best(state["chunks"], room)})


def _within_budget(
    question: str, language: str, history: list[dict], document: str
) -> tuple[list[dict], str]:
    """Drops old messages, then the end of the document, to leave the passages their room."""

    def over() -> int:
        state = {"question": question, "language": language, "history": history}
        prompt = build_prompt({**state, "chunks": [], "document": document})
        taken = sum(len(message["content"]) for message in prompt)
        return taken + _PASSAGE_LABEL_CHARS + _MIN_PASSAGES_CHARS - _REQUEST_CHARS

    # the last exchange goes last: a short reply means nothing without it
    while len(history) > 2 and over() > 0:
        history = history[1:]
    excess = over()
    if document and excess > 0:
        text = document.removesuffix(CUT_MARK)
        keep = max(_LEAST_DOCUMENT_CHARS, len(text) - excess - len(CUT_MARK))
        if keep < len(text):
            document = text[:keep] + CUT_MARK
    while history and over() > 0:
        history = history[1:]
    return history, document


def _translation(text: str, complete: Callable) -> str:
    """The text in Italian, or "" when the model cannot give it."""
    try:
        reply = "".join(iter_model_chunks(translation_messages(text), complete, {}))
    except Exception as error:
        # the message is left out: a provider error can quote the question
        logger.warning("translation failed (%s)", type(error).__name__)
        return ""
    return parse_translation(reply)


def _groq_model():
    """The configured model, with a second one for when its rate limit is reached."""
    from groq import APIStatusError
    from langchain_groq import ChatGroq

    settings = get_settings()

    def build(name: str, **options):
        return ChatGroq(
            api_key=settings.groq_api_key,
            model_name=name,
            temperature=0.1,
            max_tokens=1600,
            timeout=60.0,
            **options,
        )

    model = build(settings.llm_model)
    # Groq counts each model's allowance separately
    if settings.llm_fallback_model in ("", settings.llm_model):
        return model
    # Reasoning counts against max_tokens, and the small gpt-oss model can spend all of it
    # there, leaving an answer cut short or empty.
    name = settings.llm_fallback_model
    options = {"reasoning_effort": "low"} if name.startswith("openai/gpt-oss") else {}
    return model.with_fallbacks([build(name, **options)], exceptions_to_handle=(APIStatusError,))


def groq_complete(messages: list[dict]) -> str:
    return str(_groq_model().invoke(messages).content)


def _piece_text(piece) -> str:
    if isinstance(piece, str):
        return piece
    content = getattr(piece, "content", "")
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                parts.append(str(item.get("text") or ""))
            else:
                text = getattr(item, "text", None)
                if text:
                    parts.append(str(text))
        return "".join(parts)
    return str(content)


def iter_model_chunks(messages: list[dict], complete: Callable, meta: dict):
    """Yield model text. A string return is one chunk; ChatGroq.stream is many.

    `meta` receives the reason the model gave for stopping.
    """
    result = complete(messages)
    if isinstance(result, str):
        if result:
            yield result
        return
    for piece in result:
        reason = (getattr(piece, "response_metadata", None) or {}).get("finish_reason")
        if reason:
            meta["finish_reason"] = reason
        text = _piece_text(piece)
        if text:
            yield text


def groq_stream(messages: list[dict]):
    return _groq_model().stream(messages)


def answer_stream(messages: list[dict]):
    """Vercel AI Gateway when it has a key; Groq itself without one, or when the gateway fails."""
    settings = get_settings()
    if not settings.ai_gateway_api_key:
        yield from groq_stream(messages)
        return
    started = False
    try:
        for piece in gateway_stream(messages, settings.ai_gateway_api_key, settings.llm_model):
            started = True
            yield piece
    except (httpx.HTTPError, GatewayError) as error:
        # part of an answer cannot be taken back and written again
        if started or not settings.groq_api_key:
            raise
        # the message is left out: a provider error can quote the question
        status = getattr(getattr(error, "response", None), "status_code", None)
        logger.warning("gateway failed (%s %s), asking Groq", type(error).__name__, status)
        yield from groq_stream(messages)


def stream_grounded_answer(
    question, history, embedder, complete, profiles, rpc, document="", ui_language=None
):
    asked, details = resolve_reply(question, history)
    if not details:
        details = follow_up_context(question, history)
    detected, unsupported_language = detect_language(asked, ui_language)
    requested = requested_language(question)
    language = requested or detected
    searched = f"{asked}\n{details}" if details else asked
    # the question as written, when it had to be translated
    original = ""
    if unsupported_language:
        interface = "it" if ui_language == "it" else "en"
        language = requested or interface
        translated = _translation(searched, complete)
        if not translated:
            reply = _UNSUPPORTED_ANSWER[interface]
            yield ("token", reply)
            # no answer was written, so the question is not counted
            yield ("result", {"answer": reply, "citations": [], "free": True})
            return
        original, asked, searched, details = searched, translated, translated, ""

    expired = mentions_expired_permit(searched)
    topic = route_topic(embedder.embed_query(searched), profiles)
    context = document[:_SEARCH_CONTEXT_CHARS]
    if document:
        document_topic = route_topic(embedder.embed_query(f"{searched}\n{context}"), profiles)
    history, document = _within_budget(question, language, history, document)
    # with a document the request has no room for more passages
    parts = [] if document else _question_parts(asked, complete)
    refined_query = None
    retrieval_round = 0
    expiry_rule = None
    first_draft = None

    while retrieval_round < 2:
        query = refined_query or asked
        extra = "" if refined_query else details
        split = bool(parts) and not refined_query
        # an earlier part of a page needs a place of its own and goes first: with a document or a
        # split question the places are few, and it would take them from the best passages
        whole = not document and not split and not original
        chunks = retrieve_chunks(
            query, topic, embedder, rpc, extra, expired=expired, previous_parts=whole
        )
        # Each search finds pages the other misses: the translation can lose what was asked, and
        # the words as written are compared with Italian pages only roughly.
        if original and not document and not refined_query:
            as_written = retrieve_chunks(
                original,
                route_topic(embedder.embed_query(original), profiles),
                embedder,
                rpc,
                expired=expired,
                previous_parts=False,
            )
            chunks = _interleave(chunks, as_written, PASSAGES)
        if split:
            found = [chunks]
            for part in parts:
                try:
                    part_topic = route_topic(embedder.embed_query(part), profiles)
                    found.append(
                        retrieve_chunks(
                            part, part_topic, embedder, rpc, expired=expired, previous_parts=False
                        )
                    )
                except Exception:
                    # a part that cannot be searched leaves the others
                    continue
            chunks = _interleave_all(found, _PASSAGES_FOR_PARTS)
        if document:
            # search the question alone too: it may be about something the document is not
            both = f"{extra}\n{context}" if extra else context
            related = retrieve_chunks(
                query, document_topic, embedder, rpc, both, expired=expired, previous_parts=False
            )
            chunks = [
                {**chunk, "content": chunk["content"][:_PASSAGE_CHARS_WITH_DOCUMENT]}
                for chunk in _interleave(chunks, related, _PASSAGES_WITH_DOCUMENT)
            ]
        # kept from the first search: a refined query can lead away from the rule
        expiry_rule = expiry_rule or expiry_rule_passage(searched, chunks)
        # with a document there is still something to explain, even without official passages
        if not chunks and not document:
            answer, citations = portal_reply(topic, language)
            if answer:
                yield ("token", answer)
            yield ("result", {"answer": answer, "citations": citations})
            return

        meta: dict = {}
        prompt = _bounded_prompt(
            {
                "question": question,
                "language": language,
                "history": history,
                "chunks": chunks,
                "document": document,
            }
        )
        # cleaned whole: an address or a source id can arrive split over several pieces
        raw = "".join(iter_model_chunks(prompt, complete, meta))
        answer, citation_ids, refine = parse_generation(raw, [chunk["id"] for chunk in chunks])
        citations = validate_citations(citation_ids, chunks)
        cut_short = meta.get("finish_reason") == "length"
        # a second round would send the document twice within the provider's per-minute limit
        if refine and retrieval_round == 0 and not document:
            if answer:
                first_draft = (answer, citations, cut_short)
            refined_query = refine
            retrieval_round = 1
            continue
        if not answer and first_draft:
            answer, citations, cut_short = first_draft
        if not answer:
            raise EmptyAnswer("the model wrote no answer")
        yield ("token", answer)
        notes = []
        if cut_short:
            notes.append(CUT_SHORT[language])
        if expiry_rule:
            notes.append(EXPIRED_TOO_LONG[language])
            if all(cite["chunk_id"] != expiry_rule["id"] for cite in citations):
                citations += validate_citations([expiry_rule["id"]], [expiry_rule])
        if document.endswith(CUT_MARK):
            notes.append(PARTLY_READ[language])
        for text in notes:
            note = f"\n\n{text}"
            yield ("token", note)
            answer += note
        yield ("result", {"answer": answer, "citations": citations})
        return
