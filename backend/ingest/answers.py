"""Usage: python -m ingest.answers draft | check

draft writes an unchecked answer for each pre-printed question that has none (it asks the model).
check lists the checked pages whose passages are no longer in the index.
"""

import json
import re
import sys
import time
import unicodedata
from pathlib import Path

from app.agent.graph import stream_grounded_answer
from app.answers import PAGES_DIR, checked_pages
from ingest.upsert import text_hash

_EXAMPLES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "examples.ts"
_LIST = re.compile(r"\b(en|it): \[(.*?)\]", re.DOTALL)


def preset_questions(source: str) -> list[tuple[str, str]]:
    """(language, question) for every pre-printed question, once each."""
    found = [
        (language, question)
        for language, items in _LIST.findall(source)
        for question in re.findall(r'"([^"]+)"', items)
    ]
    return list(dict.fromkeys(found))


def page_name(language: str, question: str) -> str:
    plain = unicodedata.normalize("NFKD", question).encode("ascii", "ignore").decode()
    return f"{language}-" + re.sub(r"[^a-z0-9]+", "-", plain.casefold()).strip("-")


def write_draft(directory: Path, language: str, question: str, answer: str, citations: list):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{page_name(language, question)}.md"
    sources = [
        {
            **item,
            "fetched_at": str(item["fetched_at"]),
            "passage_hash": text_hash(item["passage"]),
        }
        for item in citations
    ]
    text = json.dumps(sources, ensure_ascii=False, indent=2) + "\n"
    path.with_suffix(".sources.json").write_text(text, encoding="utf-8", newline="\n")
    header = f"---\nquestion: {question}\nlanguage: {language}\nchecked:\n---\n"
    path.write_text(f"{header}{answer.strip()}\n", encoding="utf-8", newline="\n")


def draft(context: dict, directory: Path = PAGES_DIR, pause: float = 30.0) -> int:
    questions = preset_questions(_EXAMPLES.read_text(encoding="utf-8"))
    failed = 0
    for language, question in questions:
        if (directory / f"{page_name(language, question)}.md").exists():
            continue
        try:
            events = stream_grounded_answer(
                question,
                [],
                context["embedder"],
                context["complete"],
                context["profiles"],
                context["rpc"],
            )
            result = next(payload for kind, payload in events if kind == "result")
            # without passages there is nothing to check the answer against
            if not all(item.get("passage") for item in result["citations"]) or not result[
                "citations"
            ]:
                print(f"SKIP {question}  (no cited passage)", flush=True)
                continue
            write_draft(directory, language, question, result["answer"], result["citations"])
            print(f"ok   {question}", flush=True)
        except Exception as error:
            print(f"ERR  {question}  ({type(error).__name__})", flush=True)
            failed += 1
        time.sleep(pause)
    return 1 if failed else 0


def stale_pages(pages: list[dict], indexed) -> list[str]:
    """`indexed` returns which of the given passage hashes the index still holds."""
    wanted = sorted({source["passage_hash"] for page in pages for source in page["sources"]})
    held = indexed(wanted)
    return [
        page["name"]
        for page in pages
        if any(source["passage_hash"] not in held for source in page["sources"])
    ]


def _indexed(hashes: list[str]) -> set[str]:
    from app.db import get_supabase

    client = get_supabase()
    held: set[str] = set()
    # the hashes go in the address, which has a length limit
    for start in range(0, len(hashes), 50):
        query = client.table("chunks").select("content_hash")
        rows = query.in_("content_hash", hashes[start : start + 50]).execute().data or []
        held |= {row["content_hash"] for row in rows}
    return held


def main(argv: list[str]) -> int:
    if argv == ["draft"]:
        from app.api.messages import build_turn_context

        return draft(build_turn_context())
    if argv == ["check"]:
        # an unchecked page is not served, so there is nothing to warn about
        stale = stale_pages(checked_pages(), _indexed)
        print(f"Pages to review: {len(stale)}")
        for name in stale:
            print(f"- {name}")
        return 1 if stale else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
