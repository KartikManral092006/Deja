from __future__ import annotations

from datetime import timedelta

from deja.agents.evidence import shared_indicators, with_evidence
from deja.agents.prompts import system_prompt, user_prompt
from deja.domain import Event, EventType, SupportRequest
from deja.memory.records import MemoryHit, Pack, Trust
from deja.runtime.analyst import Analyst
from tests.samples import ACCOUNT, CHANGE, MOMENT, PLANT

PATTERN = MemoryHit(
    "mem_9",
    Pack.PATTERNS,
    "Confirmed scam signature on acc_00097: numbers +966583652961; IP ranges 42.111.56.",
    0.5,
    Trust.CONFIRMED,
    "acc_00097",
)
UNRELATED = MemoryHit(
    "mem_8",
    Pack.PATTERNS,
    "Confirmed scam signature on acc_00042: numbers +919000000001.",
    0.5,
    Trust.CONFIRMED,
    "acc_00042",
)


def test_shared_indicators_find_exact_numbers_and_ip_ranges() -> None:
    assert shared_indicators(CHANGE, ACCOUNT, PATTERN.text) == ["number +966583652961"]
    assert shared_indicators(PLANT, ACCOUNT, PATTERN.text) == ["IP range 42.111.56"]


def test_shared_indicators_ignore_a_different_ip_range_with_a_common_prefix() -> None:
    text = "Confirmed scam signature: IP ranges 42.111.5."
    assert shared_indicators(PLANT, ACCOUNT, text) == []


def test_shared_indicators_never_count_the_registered_number() -> None:
    genuine = CHANGE.model_copy(update={"caller_number": ACCOUNT.registered_number})
    text = f"numbers {ACCOUNT.registered_number}"
    assert shared_indicators(genuine, ACCOUNT, text) == []


def test_trust_prompts_show_evidence_for_confirmed_patterns() -> None:
    prompt = user_prompt(
        CHANGE, ACCOUNT, runbooks=[], memories=[PATTERN, UNRELATED], shows_trust=True
    )
    assert "Shared with this request: number +966583652961." in prompt
    assert "Shared with this request: no number, device, IP range or payee." in prompt


def test_naive_prompts_show_patterns_without_evidence() -> None:
    prompt = user_prompt(CHANGE, ACCOUNT, runbooks=[], memories=[PATTERN], shows_trust=False)
    assert "Shared with this request" not in prompt


def test_change_rules_forbid_holding_on_story_type_alone() -> None:
    for shows_trust in (True, False):
        rules = system_prompt(SupportRequest.CHANGE_NUMBER, shows_trust=shows_trust)
        assert "The same kind of story is never enough on its own" in rules


def test_analyst_writes_cases_as_signatures() -> None:
    login = Event(
        event_id="evt_000001",
        occurred_at=MOMENT - timedelta(days=1),
        account_id=ACCOUNT.account_id,
        channel=EventType.LOGIN_FAILED.channel,
        event_type=EventType.LOGIN_FAILED,
        device_id="dev-365841291be0",
        ip_address="42.111.56.117",
        city="Lucknow",
    )
    case = Analyst({ACCOUNT.account_id: ACCOUNT}).investigate(
        ACCOUNT.account_id, MOMENT, [PLANT, login, CHANGE], CHANGE, PLANT, trigger="hold"
    )
    assert case.text.startswith("Confirmed scam signature on acc_00015: numbers +966583652961")
    assert "IP ranges 42.111.56." in case.text
    assert f'Their words: "{CHANGE.message}"' in case.text
    assert case.numbers == frozenset({"+966583652961"})
    assert case.devices == frozenset({"dev-365841291be0"})


def test_trust_aware_recall_keeps_only_patterns_with_shared_indicators() -> None:
    claim = MemoryHit("mem_1", Pack.INTAKE, "claim", 0.4, Trust.CLAIM, "acc_00015")
    kept = with_evidence(CHANGE, ACCOUNT, [PATTERN, UNRELATED, claim])
    assert kept == (PATTERN, claim)
