"""Scoring only: nothing here calls a service."""

import re
from urllib.parse import urlsplit

from app.agent.graph import stream_grounded_answer
from app.rag.language import detect_language
from app.rag.retrieve import retrieve_chunks, route_topic
from app.rag.topics import TOPICS

# an address or a passage id that reached the reader
_LEAK = re.compile(r"https?://|\bwww\.|[0-9a-f]{8}[-‐-–][0-9a-f]{4}", re.IGNORECASE)


def from_host(url: str, host: str, topic: str) -> bool:
    """True for the expected site, or the official portal of the subject."""
    name = (urlsplit(url or "").hostname or "").lower()
    portal = urlsplit(TOPICS[topic].portal_url).hostname or ""
    return any(wanted and name.endswith(wanted.lower()) for wanted in (host, portal))


def _holds(text: str, wordings: list[str]) -> bool:
    """True when any of the ways the sources word the answer is in the text."""
    text = " ".join(text.split()).casefold()
    return any(item.casefold() in text for item in wordings)


def score_search(case: dict, embedder, profiles: list[dict], rpc) -> dict:
    question = case["question"]
    language, uncertain = detect_language(question)
    topic = route_topic(embedder.embed_query(question), profiles)
    chunks = retrieve_chunks(question, topic, embedder, rpc)
    rank = next(
        (
            place
            for place, chunk in enumerate(chunks, 1)
            if from_host(chunk.get("url", ""), case["host"], case["topic"])
        ),
        None,
    )
    result = {
        "language": language == case["language"] and not uncertain,
        "topic": topic == case["topic"],
        "routed": topic,
        "rank": rank,
        "other_topics": sum(chunk.get("topic") != case["topic"] for chunk in chunks),
    }
    if case.get("expect"):
        # whether the passages given to the model hold the answer at all
        result["fact"] = any(_holds(chunk.get("content", ""), case["expect"]) for chunk in chunks)
    return result


def score_answer(case: dict, embedder, profiles: list[dict], rpc, complete) -> dict:
    answer, citations = "", []
    for kind, payload in stream_grounded_answer(
        case["question"], [], embedder, complete, profiles, rpc
    ):
        if kind == "result":
            answer, citations = payload["answer"], payload["citations"]
    return {
        "cited": any(
            item["chunk_id"] and from_host(item["url"], case["host"], case["topic"])
            for item in citations
        ),
        "leak": bool(_LEAK.search(answer)),
        "answer": answer,
    }


def passed(result: dict) -> bool:
    return bool(
        result["language"]
        and result["topic"]
        and result["rank"]
        and result.get("fact", True)
        and result.get("cited", True)
        and not result.get("leak", False)
    )


def summary(results: list[dict]) -> list[tuple[str, str]]:
    def share(key: str, good=bool) -> str:
        values = [result[key] for result in results if key in result]
        return f"{sum(good(value) for value in values)}/{len(values)}"

    rows = [
        ("Passed", f"{sum(passed(result) for result in results)}/{len(results)}"),
        ("Right subject", share("topic")),
        ("Expected source found", share("rank")),
        ("Expected source first", share("rank", lambda rank: rank == 1)),
    ]
    if any("fact" in result for result in results):
        rows.append(("Passages hold the answer", share("fact")))
    if any("cited" in result for result in results):
        rows.append(("Expected source cited", share("cited")))
        rows.append(("Answers free of ids and links", share("leak", lambda leak: not leak)))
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
