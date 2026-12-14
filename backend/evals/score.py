"""Scoring only: nothing here calls a service."""

import re
from urllib.parse import urlsplit

from app.agent.graph import stream_grounded_answer
from app.rag.language import detect_language
from app.rag.retrieve import retrieve_chunks, route_topic
from app.rag.topics import TOPICS
from evals.judge import build_messages, parse_verdict

# an address or a passage id that reached the reader
_LEAK = re.compile(r"https?://|\bwww\.|[0-9a-f]{8}[-‐-–][0-9a-f]{4}", re.IGNORECASE)


def from_host(url: str, host: str, topic: str) -> bool:
    """True for the expected site, or the official portal of the subject."""
    name = (urlsplit(url or "").hostname or "").lower()
    portal = urlsplit(TOPICS[topic].portal_url).hostname or ""
    return any(wanted and name.endswith(wanted.lower()) for wanted in (host, portal))


# the ways an answer says that the sources do not hold it, as the prompt asks it to
_DECLINED = re.compile(
    r"\b(?:pages?|sources?)\b[^.\n]{0,40}?\b(?:do(?:es)? not|do(?:es)?n[’\']t)\b"
    r"|\b(?:pagine|pagina|fonti)\b[^.\n]{0,40}?\bnon\b"
    r"|\b(?:not|non)\b[^.\n]{0,40}?\b(?:pages?|sources?|pagine|pagina|fonti)\b",
    re.IGNORECASE,
)


def on_page(chunk: dict, pages: list[str]) -> bool:
    """A page is part of an address; "|Art. 9" narrows a whole law to one article."""
    for page in pages:
        url, _, heading = page.partition("|")
        if url in (chunk.get("url") or "") and heading in ("", chunk.get("heading")):
            return True
    return False


def _first_place(chunks: list[dict], wanted) -> int | None:
    return next((place for place, chunk in enumerate(chunks, 1) if wanted(chunk)), None)


def _holds(text: str, wordings: list[str]) -> bool:
    """True when any of the ways the sources word the answer is in the text."""
    text = " ".join(text.split()).casefold()
    return any(item.casefold() in text for item in wordings)


def score_search(case: dict, embedder, profiles: list[dict], rpc) -> dict:
    question = case["question"]
    language, uncertain = detect_language(question)
    topic = route_topic(embedder.embed_query(question), profiles)
    chunks = retrieve_chunks(question, topic, embedder, rpc)
    pages = case.get("pages", [])
    # an answer can be published on two sites, so an expected page counts on either
    rank = _first_place(
        chunks,
        lambda chunk: from_host(chunk.get("url", ""), case["host"], case["topic"])
        or on_page(chunk, pages),
    )
    result = {
        "language": language == case["language"] and not uncertain,
        # "genel" searches every subject: it is a decision not to guess, not a wrong guess
        "topic": topic in (case["topic"], "genel"),
        "routed": topic,
        "rank": rank,
        "other_topics": sum(chunk.get("topic") != case["topic"] for chunk in chunks),
    }
    if case.get("pages"):
        result["page"] = _first_place(chunks, lambda chunk: on_page(chunk, case["pages"]))
    if case.get("expect"):
        # whether the passages given to the model hold the answer at all
        result["fact"] = any(_holds(chunk.get("content", ""), case["expect"]) for chunk in chunks)
    return result


def _ask(question: str, embedder, profiles, rpc, complete) -> tuple[str, list[dict]]:
    answer, citations = "", []
    for kind, payload in stream_grounded_answer(question, [], embedder, complete, profiles, rpc):
        if kind == "result":
            answer, citations = payload["answer"], payload["citations"]
    return answer, citations


def score_answer(case: dict, embedder, profiles: list[dict], rpc, complete, judge=None) -> dict:
    answer, citations = _ask(case["question"], embedder, profiles, rpc, complete)

    def expected(item: dict) -> bool:
        if case.get("pages"):
            return on_page(item, case["pages"])
        return from_host(item["url"], case["host"], case["topic"])

    result = {
        "cited": any(item["chunk_id"] and expected(item) for item in citations),
        "leak": bool(_LEAK.search(answer)),
        "answer": answer,
    }
    if judge:
        wordings = case.get("expect", [])
        messages = build_messages(case["question"], answer, citations, wordings)
        verdict = parse_verdict(judge(messages))
        result["supported"] = not verdict["unsupported"]
        result["claims"] = verdict["claims"]
        result["unsupported"] = verdict["unsupported"]
        if wordings:
            result["correct"] = verdict["correct"] is True
    return result


def score_unanswerable(case: dict, embedder, profiles: list[dict], rpc, complete) -> dict:
    """For a question the sources cannot answer: whether the reader is told so."""
    language, uncertain = detect_language(case["question"])
    answer, citations = _ask(case["question"], embedder, profiles, rpc, complete)
    # the reply made without the model, whose address is meant to be there
    portal_only = [item["chunk_id"] for item in citations] == [""]
    return {
        "language": language == case["language"] and not uncertain,
        "declined": bool(_DECLINED.search(answer)),
        "leak": not portal_only and bool(_LEAK.search(answer)),
        "answer": answer,
    }


def passed(result: dict) -> bool:
    return bool(
        result["language"]
        and result.get("topic", True)
        and result.get("rank", True)
        and result.get("page", True)
        and result.get("declined", True)
        and result.get("fact", True)
        and result.get("cited", True)
        and result.get("supported", True)
        and result.get("correct", True)
        and not result.get("leak", False)
    )


def summary(results: list[dict]) -> list[tuple[str, str]]:
    def share(key: str, good=bool) -> str:
        values = [result[key] for result in results if key in result]
        return f"{sum(good(value) for value in values)}/{len(values)}"

    rows = [("Passed", f"{sum(passed(result) for result in results)}/{len(results)}")]
    checks = [
        ("Not sent to a wrong subject", "topic", bool),
        ("Expected source found", "rank", bool),
        ("Expected source first", "rank", lambda rank: rank == 1),
        ("Expected page found", "page", bool),
        ("Passages hold the answer", "fact", bool),
        ("Expected page cited", "cited", bool),
        ("Answer supported by cited passages", "supported", bool),
        ("Answer states the expected fact", "correct", bool),
        ("Says it does not know", "declined", bool),
        ("Answers free of ids and links", "leak", lambda leak: not leak),
    ]
    rows += [
        (name, share(key, good))
        for name, key, good in checks
        if any(key in result for result in results)
    ]
    judged = [result for result in results if "claims" in result]
    if judged:
        total = sum(result["claims"] for result in judged)
        held = total - sum(len(result["unsupported"]) for result in judged)
        rows.append(("Claims supported", f"{held}/{total}"))
    return rows


def regressions(results: dict[str, dict], baseline: dict[str, dict]) -> list[str]:
    """Questions that passed in the baseline and no longer do, on the checks both runs made."""
    lost = []
    for question, result in results.items():
        before = baseline.get(question)
        if before is None:
            continue
        shared = {key: value for key, value in result.items() if key in before}
        if passed(before) and not passed(shared):
            lost.append(question)
    return lost
