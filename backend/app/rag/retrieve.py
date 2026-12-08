import re
from typing import Literal

from app.rag.topics import GENERAL_PORTAL, TOPICS

TOPIC_COSINE_THRESHOLD = 0.45
PASSAGES = 4
# The same text is often published at several addresses, so fetch spares to replace repeats.
_POOL = 12
# An answer may be filed under another subject than the routed one. A passage from elsewhere
# gets a place when it is closer to the question than anything the routed subject has.
_OTHER_TOPIC_PASSAGES = 2
_OTHER_TOPIC_MARGIN = 0.01

# Official pages say "lavoratore domestico", so a search for the everyday word finds nothing.
_EVERYDAY_WORDS = re.compile(r"\b(?:badant[ei]|colf|baby[ -]?sitter)\b", re.IGNORECASE)
_OFFICIAL_TERM = "lavoratore domestico"

# Someone whose permit has expired asks what to do. The rule that matters most to them, expulsion
# after sixty days without asking for renewal, is worded too differently to be found by that.
_EXPIRED_PERMIT = re.compile(
    r"(?=.*\b(?:permesso|permit)\b)(?=.*\b(?:scadut[oa]|expired)\b)", re.IGNORECASE | re.DOTALL
)
_EXPIRY_RULE = "espulsione permesso di soggiorno scaduto da più di sessanta giorni"
_EXPIRY_WORDING = "scaduto da più di sessanta giorni"

_PORTAL_EN = (
    "The indexed official pages do not state this. Start from {portal_name}: {portal_url}"
)
_PORTAL_IT = (
    "Le pagine ufficiali indicizzate non lo riportano. Parti da {portal_name}: {portal_url}"
)


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(x * x for x in b) ** 0.5
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def route_topic(query_embedding: list[float], profiles: list[dict]) -> str:
    """Returns a topic id or 'genel'."""
    best_topic = "genel"
    best_score = -1.0
    for profile in profiles:
        score = cosine(query_embedding, profile["embedding"])
        if score > best_score:
            best_score = score
            best_topic = profile["topic"]
    if best_score < TOPIC_COSINE_THRESHOLD:
        return "genel"
    return best_topic


def _distinct(rows: list[dict]) -> dict[str, dict]:
    """The rows keyed by their text, the first of each text kept."""
    unique: dict[str, dict] = {}
    for row in rows:
        row["cosine_similarity"] = float(row["cosine_similarity"])
        unique.setdefault(" ".join(row.get("content", row.get("id", "")).split()), row)
    return unique


def _with_expiry_rule(chunks: list[dict], embedder, rpc) -> list[dict]:
    try:
        rows = rpc(embedder.embed_query(_EXPIRY_RULE), _EXPIRY_RULE, "immigrazione", 1)
    except Exception:
        return chunks
    found = list(_distinct(rows).values())[:1]
    if not found or any(chunk["id"] == found[0]["id"] for chunk in chunks):
        return chunks
    return (chunks[:1] + found + chunks[1:])[:PASSAGES]


def expiry_rule_passage(question: str, chunks: list[dict]) -> dict | None:
    """The passage stating the sixty-day rule, when the question is about an expired permit."""
    if not _EXPIRED_PERMIT.match(question):
        return None
    return next(
        (c for c in chunks if _EXPIRY_WORDING in " ".join(c.get("content", "").split())), None
    )


def retrieve_chunks(query: str, topic: str, embedder, rpc, context: str = "") -> list[dict]:
    """Keys: id, content, heading, url, title, topic, fetched_at, cosine_similarity."""
    query = _EVERYDAY_WORDS.sub(_OFFICIAL_TERM, query)
    # context steers the vector search only: the full-text search wants every word to match
    embedding = embedder.embed_query(f"{query}\n{context}" if context else query)
    topic_filter = "" if topic == "genel" else topic

    def search(filt: str) -> list[dict] | None:
        for text in (query, " ".join(query.split()[:12])):
            try:
                return rpc(embedding, text, filt, _POOL)
            except Exception:
                continue
        return None

    rows = search(topic_filter)
    if rows is None:
        return []
    routed = _distinct(rows)
    chosen = list(routed.values())[:PASSAGES]
    if topic_filter:
        chosen = _with_other_topics(chosen, routed, topic, search)
    if _EXPIRED_PERMIT.match(query):
        chosen = _with_expiry_rule(chosen, embedder, rpc)
    return chosen


def _with_other_topics(chosen: list[dict], routed: dict, topic: str, search) -> list[dict]:

    best = max((row["cosine_similarity"] for row in chosen), default=0.0)
    others = [
        row
        for text, row in _distinct(search("") or []).items()
        if text not in routed
        and row.get("topic") != topic
        and row["cosine_similarity"] >= best + _OTHER_TOPIC_MARGIN
    ]
    others = others[: max(_OTHER_TOPIC_PASSAGES, PASSAGES - len(chosen))]
    # second in line, so that they are not the first cut when a document leaves less room
    return (chosen[:1] + others + chosen[1 : PASSAGES - len(others)])[:PASSAGES]


def portal_reply(topic: str, language: Literal["en", "it"]) -> tuple[str, list[dict]]:
    """Citation chunk_id is ''."""
    profile = TOPICS.get(topic, GENERAL_PORTAL)
    template = _PORTAL_EN if language == "en" else _PORTAL_IT
    text = template.format(
        portal_name=profile.portal_name,
        portal_url=profile.portal_url,
    )
    cites = [
        {
            "chunk_id": "",
            "title": profile.portal_name,
            "url": profile.portal_url,
            "heading": "",
            "fetched_at": "",
        }
    ]
    return text, cites