import re
from typing import Literal

from app.rag.topics import GENERAL_PORTAL, TOPICS

TOPIC_COSINE_THRESHOLD = 0.45
# When the two nearest subjects are this close, the question does not clearly belong to the first, and
# a search over every subject finds the page more often than one limited to a wrong guess. Measured on
# the golden questions: the expected page came first in 84 of 93 searches, against 79 without it.
TOPIC_MARGIN = 0.03
PASSAGES = 4
# The same text is often published at several addresses, so fetch spares to replace repeats.
_POOL = 12
# An answer may be filed under another subject than the routed one: the law on health care for
# foreigners is part of the immigration act. A passage from elsewhere gets a place when it is nearly
# as close to the question as the best the routed subject has. A routed subject with many pages
# on one point (the same enrolment, worded for different people) would otherwise fill every place
# with near-copies. A wider margin let in passages that had nothing to do with the question: at 0.08 a
# page on the integration agreement took the place of the passage on converting a driving licence.
_OTHER_TOPIC_PASSAGES = 2
# Health care for foreigners is split over three articles of the immigration act (enrolment, the
# regional tariff of those not enrolled, care for those without a permit), so it needs one more place.
# A third place for every subject pushed a page of the routed subject out of an answer.
_OTHER_TOPIC_PASSAGES_HEALTH = 3
_OTHER_TOPIC_MARGIN = -0.07
# parts of one page (or of one article of a law) in an answer: a long page would take every place
PER_PAGE = 1

# Official pages use other words than people do, so a search for the everyday ones misses them.
_OFFICIAL_TERMS = tuple(
    (re.compile(everyday, re.IGNORECASE), official)
    for everyday, official in (
        (r"\b(?:badant[ei]|colf|baby[ -]?sitter)\b", "lavoratore domestico"),
        # "ditta" alone is often the employer, so only the one being closed
        (
            r"\b((?:chiud\w+|chiusura)(?: (?:la|della|una|mia)){0,2}) ditta\b",
            r"\1 impresa individuale",
        ),
        (
            r"(\bnaspi\b[^.?!\n]*?)"
            r"\b(?:tutta insieme|tutta in una volta|all at once|as a lump sum)\b",
            r"\1anticipata in un'unica soluzione",
        ),
        (
            r"\brinunciare (?:al mio |alla mia |al |alla )?"
            r"(?:passaporto|cittadinanza) (?:di |d['’])origine\b",
            "rinunciare o conservare la cittadinanza di origine (doppia cittadinanza)",
        ),
        # the record of what has been paid for someone is a statement ("estratto conto"); asked in
        # everyday words, the pages on pensions and on paying contributions take its place
        (
            r"\b((?:controll|verific|consult|ved)\w*\b[^.?!\n]{0,60}?\bcontributi)\b",
            r"\1 (estratto conto contributivo)",
        ),
        # the benefit goes by another name on the pages, and "unemployment" alone finds little
        (r"\b(unemployment benefit)\b", r"\1 (NASpI, indennità di disoccupazione)"),
        # a move is a change of residence for the register; the traffic code and the tenancy law
        # also speak of moves and communications, and take the places of the register's pages
        (
            r"(\bmi sono trasferit[oa]\b)",
            r"\1 (cambio di residenza, dichiarazione anagrafica)",
        ),
        # joining a relative who lives abroad is "family reunification" in the law
        (
            r"(\bbring (?:her|him|them|my (?:wife|husband|spouse|family|parents|children|son|daughter))"
            r" to italy\b|\b(?:far venire|portare) (?:mia moglie|mio marito|la mia famiglia"
            r"|i miei (?:figli|genitori))\b)",
            r"\1 (ricongiungimento familiare)",
        ),
        (
            r"(\bnon (?:è |e' |sono )?iscritt[oaie] (?:al )?(?:servizio sanitario nazionale|ssn)\b)",
            r"\1 (assistenza sanitaria per gli stranieri non iscritti)",
        ),
        # money held abroad is declared in the "quadro RW" of the tax return
        (
            r"(\b(?:conto(?: corrente| in banca)? (?:all['’]estero|estero)"
            r"|foreign bank account|bank account abroad)\b)",
            r"\1 (quadro RW, attività finanziarie detenute all'estero)",
        ),
        # the law never says "autocertificazione"; without its term only the ANPR help pages match
        (
            r"\b(autocertificazion[ei])\b",
            r"\1 (dichiarazione sostitutiva di certificazione)",
        ),
    )
)

# Someone whose permit has expired asks what to do. The rule that matters most to them, expulsion
# after sixty days without asking for renewal, is worded too differently to be found by that.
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
    scored = sorted(
        ((cosine(query_embedding, profile["embedding"]), profile["topic"]) for profile in profiles),
        reverse=True,
    )
    if not scored or scored[0][0] < TOPIC_COSINE_THRESHOLD:
        return "genel"
    if len(scored) > 1 and scored[0][0] - scored[1][0] < TOPIC_MARGIN:
        return "genel"
    return scored[0][1]


def _distinct(rows: list[dict]) -> dict[str, dict]:
    """The rows keyed by their text, the first of each text kept."""
    unique: dict[str, dict] = {}
    for row in rows:
        row["cosine_similarity"] = float(row["cosine_similarity"])
        unique.setdefault(" ".join(row.get("content", row.get("id", "")).split()), row)
    return unique


def _one_part_per_page(rows: list[dict]) -> list[dict]:
    """The rows in their order, a page (or an article of a law) kept at most PER_PAGE times."""
    seen: dict[tuple[str, str], int] = {}
    kept = []
    for row in rows:
        if not row.get("url"):
            kept.append(row)
            continue
        page = (row["url"], row.get("heading") or "")
        seen[page] = seen.get(page, 0) + 1
        if seen[page] <= PER_PAGE:
            kept.append(row)
    return kept


_EXPIRY_WORD = re.compile(r"scadut[oaie]|expired")
_PERMIT_NOUN = re.compile(r"permess[oi]|permits?|soggiorno")
_OTHER_NOUN = re.compile(
    r"passaport[oi]|passports?|patente|licen[cs]e|carta|card|ricevuta|receipts?|visto|visa"
    r"|documento|document"
)
# what may stand between a "not" and the expiry it denies
_BETWEEN = frozenset(
    "è e ancora yet been has is was mai sia stato stata già al momento actually quite even".split()
)
_ARTICLES = frozenset({"il", "la", "lo", "i", "gli", "le"})


def _negated(words: list[str], at: int) -> bool:
    for word in reversed(words[max(0, at - 3) : at]):
        if word in ("non", "not") or word.endswith("n't"):
            return True
        if word not in _BETWEEN:
            return False
    return False


def _what_expired(words: list[str], clauses: list[int], sentences: list[int], at: int) -> int | None:
    """Where the noun that the expiry word at `at` speaks of stands."""

    def is_noun(i: int) -> bool:
        return 0 <= i < len(words) and bool(
            _PERMIT_NOUN.fullmatch(words[i]) or _OTHER_NOUN.fullmatch(words[i])
        )

    # Italian often puts the subject after: "è scaduta la ricevuta"
    if at + 1 < len(words) and words[at + 1] in _ARTICLES and clauses[at + 1] == clauses[at]:
        for i in (at + 2, at + 3):
            if is_noun(i):
                return i
    near = [i for i in range(at - 8, at + 5) if is_noun(i)]
    if near:
        return min(near, key=lambda i: (abs(i - at), i))
    # a long description may part the subject from its verb
    earlier = [i for i in range(at) if sentences[i] == sentences[at] and is_noun(i)]
    return max(earlier, default=None)


def mentions_expired_permit(text: str) -> bool:
    """True when the text says that a residence permit has expired."""
    words: list[str] = []
    clauses: list[int] = []
    sentences: list[int] = []
    clause = sentence = 0
    for token in re.findall(r"\w+(?:'t\b)?|[,;:.?!\n]", text.lower().replace("’", "'")):
        if token in ",;:.?!\n":
            clause += 1
            sentence += token in ".?!\n"
            continue
        words.append(token)
        clauses.append(clause)
        sentences.append(sentence)
    for at, word in enumerate(words):
        if not _EXPIRY_WORD.fullmatch(word) or _negated(words, at):
            continue
        noun = _what_expired(words, clauses, sentences, at)
        if noun is None or not _PERMIT_NOUN.fullmatch(words[noun]):
            continue
        if words[noun + 1 : noun + 3] in (["di", "costruire"], ["di", "guida"], ["di", "parcheggio"]):
            continue
        if noun and words[noun - 1] in ("parking", "building", "driving", "fishing"):
            continue
        return True
    return False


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
    if not mentions_expired_permit(question):
        return None
    return next(
        (c for c in chunks if _EXPIRY_WORDING in " ".join(c.get("content", "").split())), None
    )


def _with_previous_part(chosen: list[dict], pool: list[dict], previous) -> list[dict]:
    """Gives the first passage the part that comes before it, when that part matched too.

    A list on a long page (the documents to bring, the fees) can begin in one part and end in the
    next, and only the end of it may be worded like the question.
    """
    if not chosen or previous is None:
        return chosen
    best = chosen[0]

    def page(row: dict) -> tuple:
        return row.get("url"), row.get("heading") or ""

    if not best.get("url") or sum(page(row) == page(best) for row in pool) < 2:
        return chosen
    try:
        before = previous(best["id"])
    except Exception:
        # the passages already found still answer
        return chosen
    # a part the search did not find would take the place of one that it did
    if not before or all(row["id"] != before["id"] for row in pool):
        return chosen
    # the part before the first one of an article belongs to another article
    if (before.get("heading") or "") != page(best)[1]:
        return chosen
    if any(row["id"] == before["id"] for row in chosen):
        return chosen
    part = {**best, "id": before["id"], "content": before["content"]}
    # in reading order; the last passage gives up its place
    return [part, *chosen][:PASSAGES]


def retrieve_chunks(
    query: str,
    topic: str,
    embedder,
    rpc,
    context: str = "",
    expired: bool | None = None,
    previous_parts: bool = True,
) -> list[dict]:
    """Keys: id, content, heading, url, title, topic, fetched_at, cosine_similarity.

    Raises what `rpc` raised when the search of the routed subject cannot be made.
    """
    if expired is None:
        expired = mentions_expired_permit(query)
    for everyday, official in _OFFICIAL_TERMS:
        query = everyday.sub(official, query)
    # context steers the vector search only: the full-text search wants every word to match
    embedding = embedder.embed_query(f"{query}\n{context}" if context else query)
    topic_filter = "" if topic == "genel" else topic

    def search(filt: str, required: bool = False) -> list[dict] | None:
        failure = None
        for text in (query, " ".join(query.split()[:12])):
            try:
                return rpc(embedding, text, filt, _POOL)
            except Exception as exc:
                failure = exc
        if required:
            raise failure
        return None

    routed = _distinct(search(topic_filter, required=True))
    chosen = _with_spare_parts(_one_part_per_page(list(routed.values())), list(routed.values()))
    if topic_filter:
        chosen = _with_other_topics(chosen, routed, topic, search)
    if expired:
        chosen = _with_expiry_rule(chosen, embedder, rpc)
    # last, so that no other addition cuts the two parts apart
    previous = getattr(rpc, "previous_part", None) if previous_parts else None
    return _with_previous_part(chosen, list(routed.values()), previous)


def _with_spare_parts(chosen: list[dict], pool: list[dict]) -> list[dict]:
    """Fills the places that too few pages leave empty with further parts of those pages.

    A long guide is one page: with a single part of it, the fact asked for is often left out.
    """
    taken = {row.get("id") for row in chosen}
    spare = [row for row in pool if row.get("id") not in taken]
    return [*chosen[:PASSAGES], *spare[: max(0, PASSAGES - len(chosen))]]


def _with_other_topics(chosen: list[dict], routed: dict, topic: str, search) -> list[dict]:

    best = max((row["cosine_similarity"] for row in chosen), default=0.0)
    others = _one_part_per_page(
        [
            row
            for text, row in _distinct(search("") or []).items()
            if text not in routed
            and row.get("topic") != topic
            and row["cosine_similarity"] >= best + _OTHER_TOPIC_MARGIN
        ]
    )
    room = _OTHER_TOPIC_PASSAGES_HEALTH if topic == "sanita" else _OTHER_TOPIC_PASSAGES
    others = others[: max(room, PASSAGES - len(chosen))]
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