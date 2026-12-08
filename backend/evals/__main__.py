"""Usage: python -m evals [--answers] [--only TEXT] [--baseline FILE] [--save FILE]"""

import argparse
import json
import sys
import time
from pathlib import Path

from app.api.messages import build_turn_context
from evals.score import passed, regressions, score_answer, score_search, summary

GOLDEN = Path(__file__).parent.parent / "tests" / "golden" / "questions.jsonl"


def _load_cases() -> list[dict]:
    return [json.loads(line) for line in GOLDEN.read_text(encoding="utf-8").splitlines() if line]


def _line(case: dict, result: dict) -> str:
    notes = []
    if not result["language"]:
        notes.append("language")
    if not result["topic"]:
        notes.append(f"routed to {result['routed']}")
    if not result["rank"]:
        notes.append("source not found")
    if result.get("fact") is False:
        notes.append("answer not in passages")
    if result.get("cited") is False:
        notes.append("source not cited")
    if result.get("leak"):
        notes.append("id or link shown")
    mark = "ok  " if passed(result) else "FAIL"
    detail = f"  ({', '.join(notes)})" if notes else ""
    return f"{mark} {case['question']}{detail}"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals")
    parser.add_argument(
        "--answers", action="store_true", help="also ask the model; uses the Groq allowance"
    )
    parser.add_argument("--pause", type=float, default=30.0, help="seconds between model calls")
    parser.add_argument("--only", help="only the questions containing this text")
    parser.add_argument("--baseline", type=Path, help="fail if a question that passed now fails")
    parser.add_argument("--save", type=Path, help="write the results, to use as a baseline")
    args = parser.parse_args(argv)

    context = build_turn_context()
    search = (context["embedder"], context["profiles"], context["rpc"])
    results: dict[str, dict] = {}
    broken = 0
    cases = [
        case
        for case in _load_cases()
        if not args.only or args.only.casefold() in case["question"].casefold()
    ]
    for number, case in enumerate(cases):
        try:
            result = score_search(case, *search)
            if args.answers:
                if number:
                    time.sleep(args.pause)
                result.update(score_answer(case, *search, context["complete"]))
        except Exception as error:
            # a rate limit or an outage says nothing about quality, so it is not scored
            print(f"ERR  {case['question']}  ({type(error).__name__})")
            broken += 1
            continue
        results[case["question"]] = result
        print(_line(case, result), flush=True)

    print()
    for name, value in summary(list(results.values())):
        print(f"{name}: {value}")

    if args.save:
        text = json.dumps(results, ensure_ascii=False, indent=2)
        args.save.write_text(text + "\n", encoding="utf-8", newline="\n")
    lost = []
    if args.baseline:
        lost = regressions(results, json.loads(args.baseline.read_text(encoding="utf-8")))
        print(f"\nWorse than the baseline: {len(lost)}")
        for question in lost:
            print(f"- {question}")
    if broken:
        print(f"\nNot scored: {broken}")
    return 1 if lost or broken else 0


if __name__ == "__main__":
    # questions carry accents, which a Windows console may not encode by default
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
