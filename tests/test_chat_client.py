from __future__ import annotations

import pytest
from pydantic import SecretStr

from deja.llm.base import Completion
from deja.llm.chat import DEFAULT_RETRY_SECONDS, ChatClient, retry_delay
from deja.settings import MissingSettingError, Provider, Settings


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


def test_local_endpoint_needs_no_key_and_allows_slow_replies() -> None:
    endpoint = Settings(_env_file=None, llm_provider=Provider.LOCAL).endpoint()
    assert endpoint.provider is Provider.LOCAL
    assert endpoint.base_url.startswith("http://localhost")
    assert endpoint.timeout >= 120
    assert not endpoint.provider.has_quota


def test_groq_endpoint_requires_a_key() -> None:
    settings = Settings(_env_file=None, llm_provider=Provider.GROQ, groq_api_key=None)
    with pytest.raises(MissingSettingError, match="GROQ_API_KEY"):
        settings.endpoint()


def test_chat_client_is_built_from_an_endpoint() -> None:
    endpoint = Settings(_env_file=None).endpoint(Provider.LOCAL)
    assert ChatClient.for_endpoint(endpoint).model == endpoint.model


def test_local_endpoint_pauses_between_calls_and_groq_does_not() -> None:
    settings = Settings(_env_file=None, groq_api_key=SecretStr("key"))
    assert settings.endpoint(Provider.LOCAL).pause_seconds > 0
    assert settings.endpoint(Provider.GROQ).pause_seconds == 0
