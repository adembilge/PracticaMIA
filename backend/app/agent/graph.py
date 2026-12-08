import logging
from itertools import zip_longest
from typing import Callable, Literal

import httpx
from langgraph.graph import END, StateGraph

from app.agent.gateway import GatewayError, gateway_stream
from app.agent.history import resolve_reply
from app.agent.parse import (
    clean_answer,
    is_bare_marker,
    parse_generation,
    unwrap,
    validate_citations,
)
from app.agent.prompt import build_prompt
from app.agent.state import AgentState
from app.agent.stream import split_stream_chunk
from app.config import get_settings
from app.documents import CUT_MARK
from app.rag.language import detect_language
from app.rag.retrieve import expiry_rule_passage, portal_reply, retrieve_chunks, route_topic

logger = logging.getLogger(__name__)

_UNSUPPORTED_ANSWER = (
    "PracticaMIA answers in English and Italian. "
    "Ask your question again in one of those languages."
)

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

# said by the server, since the model does not reliably say it
_PARTLY_READ = {
    "en": "Only the first part of your document was read. Check the rest of it yourself.",
    "it": "È stata letta solo la prima parte del documento. Controlla tu il resto.",
}
# also said by the server: the model passes over this rule even when it is given the passage
_EXPIRED_TOO_LONG = {
    "en": (
        "Important: article 13 of the immigration law (D.lgs. 286/1998) provides for expulsion "
        "when a residence permit expired more than sixty days ago and its renewal was not "
        "requested. If you have not requested it yet, do not wait."
    ),
    "it": (
        "Importante: l'art. 13 del Testo unico immigrazione (D.lgs. 286/1998) prevede "
        "l'espulsione quando il permesso di soggiorno è scaduto da più di sessanta giorni e non "
        "ne è stato chiesto il rinnovo. Se non l'hai ancora chiesto, non aspettare."
    ),
}


def _interleave(first: list[dict], second: list[dict], limit: int) -> list[dict]:
    """Alternates the two result lists, starting with the first, without repeats."""
    pairs = zip_longest(first, second)
    unique = {chunk["id"]: chunk for pair in pairs for chunk in pair if chunk}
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


def _bounded_prompt(state: dict) -> list[dict]:
    empty = [{**chunk, "content": ""} for chunk in state["chunks"]]
    rest = sum(len(message["content"]) for message in build_prompt({**state, "chunks": empty}))
    room = max(_MIN_PASSAGES_CHARS, _REQUEST_CHARS - rest)
    return build_prompt({**state, "chunks": _fit(state["chunks"], room)})


_ROUTE_MAP = {
    "retrieve": "retrieve",
    "generate": "generate",
    "end": END,
}


def _route(state: AgentState) -> Literal["end", "retrieve", "generate"]:
    return state["route"]


def build_graph(embedder, complete: Callable[[list[dict]], str], profiles: list[dict], rpc):
    def prepare(state: AgentState) -> dict:
        language, unsupported_language = detect_language(state["question"])
        if unsupported_language:
            return {
                "language": language,
                "unsupported_language": True,
                "answer": _UNSUPPORTED_ANSWER,
                "insufficient": True,
                "citations": [],
                "route": "end",
            }

        embedding = embedder.embed_query(state["question"])
        topic = route_topic(embedding, profiles)
        return {
            "language": language,
            "unsupported_language": False,
            "topic": topic,
            "retrieval_round": 0,
            "refined_query": None,
            "chunks": [],
            "route": "retrieve",
        }

    def retrieve(state: AgentState) -> dict:
        query = state["refined_query"] or state["question"]
        chunks = retrieve_chunks(query, state["topic"], embedder, rpc)
        if not chunks:
            answer, citations = portal_reply(state["topic"], state["language"])
            return {
                "chunks": [],
                "answer": answer,
                "citations": citations,
                "insufficient": True,
                "route": "end",
            }
        return {
            "chunks": chunks,
            "route": "generate",
        }

    def generate(state: AgentState) -> dict:
        messages = build_prompt(state)
        raw = complete(messages)
        answer, citation_ids, refine = parse_generation(raw)
        citations = validate_citations(citation_ids, state["chunks"])
        result: dict = {
            "answer": answer,
            "citations": citations,
            "insufficient": False,
        }

        if state["retrieval_round"] == 1:
            result["refined_query"] = None
            result["route"] = "end"
            return result

        if refine:
            result["refined_query"] = refine
            result["retrieval_round"] = 1
            result["route"] = "retrieve"
            return result

        result["route"] = "end"
        return result

    graph = StateGraph(AgentState)
    graph.add_node("prepare", prepare)
    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate)
    graph.set_entry_point("prepare")
    graph.add_conditional_edges("prepare", _route, _ROUTE_MAP)
    graph.add_conditional_edges("retrieve", _route, _ROUTE_MAP)
    graph.add_conditional_edges("generate", _route, _ROUTE_MAP)
    return graph.compile()


def _groq_model():
    """The configured model, with a second one for when its rate limit is reached."""
    from groq import RateLimitError
    from langchain_groq import ChatGroq

    settings = get_settings()

    def build(name: str, **options):
        return ChatGroq(
            api_key=settings.groq_api_key,
            model_name=name,
            temperature=0.1,
            max_tokens=1600,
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
    return model.with_fallbacks([build(name, **options)], exceptions_to_handle=(RateLimitError,))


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


def iter_model_chunks(messages: list[dict], complete: Callable):
    """Yield model text. A string return is one chunk; ChatGroq.stream is many."""
    result = complete(messages)
    if isinstance(result, str):
        if result:
            yield result
        return
    for piece in result:
        text = _piece_text(piece)
        if text:
            yield text


def _visible_tail(held: str) -> str:
    if not held:
        return ""
    marker = unwrap(held)
    if is_bare_marker(marker.partition("\n")[0]):
        return ""
    if marker.startswith(("CITATIONS:", "REFINE:")):
        return ""
    if "CITATIONS:".startswith(marker) or "REFINE:".startswith(marker):
        return ""
    return held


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


def stream_grounded_answer(question, history, embedder, complete, profiles, rpc, document=""):
    asked, details = resolve_reply(question, history)
    language, unsupported_language = detect_language(asked)
    if unsupported_language:
        yield ("token", _UNSUPPORTED_ANSWER)
        yield ("result", {"answer": _UNSUPPORTED_ANSWER, "citations": []})
        return

    searched = f"{asked}\n{details}" if details else asked
    topic = route_topic(embedder.embed_query(searched), profiles)
    context = document[:_SEARCH_CONTEXT_CHARS]
    if document:
        document_topic = route_topic(embedder.embed_query(f"{searched}\n{context}"), profiles)
    refined_query = None
    retrieval_round = 0
    expiry_rule = None

    while retrieval_round < 2:
        query = refined_query or asked
        extra = "" if refined_query else details
        chunks = retrieve_chunks(query, topic, embedder, rpc, extra)
        if document:
            # search the question alone too: it may be about something the document is not
            both = f"{extra}\n{context}" if extra else context
            related = retrieve_chunks(query, document_topic, embedder, rpc, both)
            chunks = [
                {**chunk, "content": chunk["content"][:_PASSAGE_CHARS_WITH_DOCUMENT]}
                for chunk in _interleave(chunks, related, _PASSAGES_WITH_DOCUMENT)
            ]
        # kept from the first search: a refined query no longer says the permit has expired
        expiry_rule = expiry_rule or expiry_rule_passage(asked, chunks)
        # with a document there is still something to explain, even without official passages
        if not chunks and not document:
            answer, citations = portal_reply(topic, language)
            if answer:
                yield ("token", answer)
            yield ("result", {"answer": answer, "citations": citations})
            return

        raw_parts: list[str] = []
        held = ""
        visible_chunks: list[str] = []
        for piece in iter_model_chunks(
            _bounded_prompt(
                {
                    "question": question,
                    "language": language,
                    "history": history,
                    "chunks": chunks,
                    "document": document,
                }
            ),
            complete,
        ):
            raw_parts.append(piece)
            visible, held = split_stream_chunk(held, piece)
            if visible:
                visible_chunks.append(visible)
        tail = _visible_tail(held)
        if tail:
            visible_chunks.append(tail)

        raw = "".join(raw_parts)
        answer, citation_ids, refine = parse_generation(raw)
        citations = validate_citations(citation_ids, chunks)
        # a second round would send the document twice within the provider's per-minute limit
        if refine and retrieval_round == 0 and not document:
            refined_query = refine
            retrieval_round = 1
            continue
        # cleaned whole: an address or a source id can arrive split over several pieces
        shown = clean_answer("".join(visible_chunks))
        if shown:
            yield ("token", shown)
        if expiry_rule:
            note = f"\n\n{_EXPIRED_TOO_LONG[language]}"
            yield ("token", note)
            answer += note
            if all(cite["chunk_id"] != expiry_rule["id"] for cite in citations):
                citations += validate_citations([expiry_rule["id"]], [expiry_rule])
        if document.endswith(CUT_MARK):
            note = f"\n\n{_PARTLY_READ[language]}"
            yield ("token", note)
            answer += note
        yield ("result", {"answer": answer, "citations": citations})
        return