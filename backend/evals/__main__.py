"""Usage: python -m evals [--answers | --judge] [--only TEXT] [--baseline FILE] [--save FILE]"""

import argparse
import json
import sys
import time
from pathlib import Path

from app.api.messages import build_turn_context
from evals.judge import JUDGE_MODEL, groq_judge
from ingest.answers import EXAMPLES, preset_questions
from evals.score import (
    passed,
    regressions,
    score_answer,
    score_search,
    score_unanswerable,
    summary,
)

_GOLDEN_DIR = Path(__file__).parent.parent / "tests" / "golden"
GOLDEN = _GOLDEN_DIR / "questions.jsonl"
# only a model answer can be judged on these, so they are asked with --answers
UNANSWERABLE = _GOLDEN_DIR / "unanswerable.jsonl"


def _load_cases(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _line(case: dict, result: dict) -> str:
    notes = []
    if not result["language"]:
        notes.append("language")
    if result.get("topic") is False:
        notes.append(f"routed to {result['routed']}")
    if "rank" in result and not result["rank"]:
        notes.append("source not found")
    if "page" in result and not result["page"]:
        notes.append("page not found")
    if result.get("fact") is False:
        notes.append("answer not in passages")
    if result.get("cited") is False:
        notes.append("page not cited")
    if result.get("supported") is False:
        notes.append(f"unsupported: {'; '.join(result['unsupported'])}")
    if result.get("correct") is False:
        notes.append("expected fact missing or contradicted")
    if result.get("declined") is False:
        notes.append("does not say it is unknown")
    if result.get("leak"):
        notes.append("id or link shown")
    mark = "ok  " if passed(result) else "FAIL"
    detail = f"  ({', '.join(notes)})" if notes else ""
    return f"{mark} {case['question']}{detail}"


def _write(path: Path, results: dict[str, dict]) -> None:
    text = json.dumps(results, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals")
    parser.add_argument(
        "--answers", action="store_true", help="also ask the model; uses what the app uses"
    )
    parser.add_argument(
        "--judge", action="store_true", help="--answers, and a second model checks each answer"
    )
    parser.add_argument("--judge-model", default=JUDGE_MODEL, help="the model that checks")
    parser.add_argument(
        "--resume", action="store_true", help="keep what --save already holds and ask the rest"
    )
    parser.add_argument("--pause", type=float, default=30.0, help="seconds between model calls")
    parser.add_argument("--only", help="only the questions containing this text")
    parser.add_argument(
        "--presets", action="store_true", help="only the questions pre-printed in the app"
    )
    parser.add_argument("--baseline", type=Path, help="fail if a question that passed now fails")
    parser.add_argument("--save", type=Path, help="write the results, to use as a baseline")
    args = parser.parse_args(argv)
    if args.resume and not args.save:
        parser.error("--resume needs --save")
    args.answers = args.answers or args.judge

    context = build_turn_context()
    search = (context["embedder"], context["profiles"], context["rpc"])
    judge = groq_judge(args.judge_model) if args.judge else None
    results: dict[str, dict] = {}
    if args.resume and args.save.exists():
        results = json.loads(args.save.read_text(encoding="utf-8"))
    broken = 0
    cases = _load_cases(GOLDEN)
    if args.answers:
        cases += _load_cases(UNANSWERABLE)
    if args.presets:
        shown = {question for _language, question in preset_questions(EXAMPLES.read_text("utf-8"))}
        cases = [case for case in cases if case["question"] in shown]
    cases = [
        case
        for case in cases
        if (not args.only or args.only.casefold() in case["question"].casefold())
        and case["question"] not in results
    ]
    for number, case in enumerate(cases):
        try:
            if args.answers and number:
                time.sleep(args.pause)
            if "host" not in case:
                result = score_unanswerable(case, *search, context["complete"])
            else:
                result = score_search(case, *search)
                if args.answers:
                    result.update(score_answer(case, *search, context["complete"], judge))
        except Exception as error:
            # a rate limit or an outage says nothing about quality, so it is not scored
            print(f"ERR  {case['question']}  ({type(error).__name__})")
            broken += 1
            continue
        results[case["question"]] = result
        print(_line(case, result), flush=True)
        # after each question: a run that the daily allowance cuts short can be resumed
        if args.save:
            _write(args.save, results)

    print()
    for name, value in summary(list(results.values())):
        print(f"{name}: {value}")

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
