from __future__ import annotations

from deja.llm.base import Completion
from deja.llm.groq import DEFAULT_RETRY_SECONDS, retry_delay


def test_retry_delay_reads_seconds_from_the_header() -> None:
    assert retry_delay("2.5") == 2.5


def test_retry_delay_falls_back_when_missing_or_malformed() -> None:
    assert retry_delay(None) == DEFAULT_RETRY_SECONDS
    assert retry_delay("soon") == DEFAULT_RETRY_SECONDS


def test_retry_delay_never_goes_negative() -> None:
    assert retry_delay("-3") == 0.0


def test_completion_totals_tokens() -> None:
    completion = Completion(
        "{}", prompt_tokens=480, completion_tokens=60, seconds=0.3, rate_limits={}
    )
    assert completion.total_tokens == 540
