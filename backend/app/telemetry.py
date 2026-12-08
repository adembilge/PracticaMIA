"""One log line per question: how long it took, what it cost and how it ended.

A line holds no question, answer, document or user and chat id.
"""

import json
import logging
import sys
import time
import traceback
from typing import Callable

logger = logging.getLogger("practicamia.question")
logger.setLevel(logging.INFO)
_handler = logging.StreamHandler(sys.stdout)
_handler.setFormatter(logging.Formatter("%(message)s"))
logger.addHandler(_handler)


def _error_details(exc: BaseException) -> dict:
    # The message is left out: a provider or database error can quote the question.
    details: dict = {
        "error": type(exc).__name__,
        "trace": [
            f"{frame.filename}:{frame.lineno} {frame.name}"
            for frame in traceback.extract_tb(exc.__traceback__)
        ],
    }
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        details["status"] = status
    return details


class QuestionLog:
    def __init__(self) -> None:
        self.started = time.monotonic()
        # stays so when the page is closed before the answer is ready
        self.outcome = "disconnected"
        self.model_calls = 0
        self.input_tokens = 0
        self.output_tokens = 0
        self.error: dict = {}

    def failed(self, exc: BaseException) -> None:
        self.outcome = "error"
        self.error = _error_details(exc)

    def counted(self, complete: Callable) -> Callable:
        """The same model call, with its calls and tokens added up."""

        def call(messages):
            self.model_calls += 1
            result = complete(messages)
            if isinstance(result, str):
                return result
            return self._count(result)

        return call

    def _count(self, pieces):
        for piece in pieces:
            used = getattr(piece, "usage_metadata", None) or {}
            self.input_tokens += used.get("input_tokens", 0)
            self.output_tokens += used.get("output_tokens", 0)
            yield piece

    def write(self) -> None:
        failed = self.outcome == "error"
        line = {
            "event": "question",
            "outcome": self.outcome,
            "duration_ms": round((time.monotonic() - self.started) * 1000),
            "model_calls": self.model_calls,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            **self.error,
        }
        logger.log(logging.ERROR if failed else logging.INFO, json.dumps(line))
