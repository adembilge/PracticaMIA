"""Usage: python -m evals.latency FILE

FILE holds the server's output, such as lines copied from the host's logs.
"""

import json
import math
import sys
from collections import Counter
from pathlib import Path


def read_questions(text: str) -> list[dict]:
    questions = []
    for line in text.splitlines():
        start = line.find("{")  # a log viewer can put the time first
        if start < 0:
            continue
        try:
            entry, _end = json.JSONDecoder().raw_decode(line, start)
        except json.JSONDecodeError:
            continue  # the server's other output
        if entry.get("event") == "question":
            questions.append(entry)
    return questions


def percentile(values: list[int], share: int) -> int:
    """Nearest rank: the smallest value that at least `share` percent do not exceed."""
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * share / 100) - 1]


def report(questions: list[dict]) -> str:
    outcomes = Counter(row["outcome"] for row in questions)
    lines = [f"questions: {len(questions)}"]
    lines += [f"  {name}: {count}" for name, count in outcomes.most_common()]
    answered = [row for row in questions if row["outcome"] == "answered"]
    if answered:
        seconds = [row["duration_ms"] for row in answered]
        lines.append(
            f"response time: p50 {percentile(seconds, 50) / 1000:.1f} s, "
            f"p95 {percentile(seconds, 95) / 1000:.1f} s"
        )
    # replies made without the model would pull the token figures down
    tokens = [
        row["input_tokens"] + row["output_tokens"] for row in answered if row["model_calls"]
    ]
    if tokens:
        lines.append(
            f"tokens per answer: p50 {percentile(tokens, 50)}, p95 {percentile(tokens, 95)}"
        )
    errors = Counter(row["error"] for row in questions if row.get("error"))
    lines += [f"error {name}: {count}" for name, count in errors.most_common()]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__.strip())
        return 2
    # PowerShell's `>` can write a byte order mark
    data = Path(argv[0]).read_bytes()
    encoding = "utf-16" if data[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    print(report(read_questions(data.decode(encoding))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
