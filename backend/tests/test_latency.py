import json

from evals.latency import percentile, read_questions, report


def _logged(outcome, duration_ms, **more) -> dict:
    return {
        "event": "question",
        "outcome": outcome,
        "duration_ms": duration_ms,
        "model_calls": 1,
        "input_tokens": 10,
        "output_tokens": 5,
        **more,
    }


def test_percentiles_use_the_nearest_rank():
    values = list(range(1, 101))
    assert percentile(values, 50) == 50
    assert percentile(values, 95) == 95
    assert percentile([7], 95) == 7


def test_report_reads_the_question_lines_among_the_server_output():
    rows = [
        _logged("answered", 2000),
        _logged("answered", 4000),
        _logged("error", 90000, error="TimeoutError"),
    ]
    copied = [
        "INFO: started",
        "{not json}",
        json.dumps(rows[0]),
        # a log viewer puts the time before each line
        f"2026-12-08T12:00:00Z  {json.dumps(rows[1])}",
        json.dumps(rows[2]),
    ]

    assert read_questions("\n".join(copied)) == rows
    text = report(rows)
    assert "questions: 3" in text
    assert "response time: p50 2.0 s, p95 4.0 s" in text
    assert "tokens per answer: p50 15, p95 15" in text
    assert "error TimeoutError: 1" in text
