from __future__ import annotations

import random
import string
import tomllib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import cache
from importlib.resources import files
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from deja.domain import Account, Story, SupportChannel
from deja.generator.config import Split
from deja.generator.identifiers import (
    FIRST_NAMES,
    FOREIGN_PLANS,
    INDIA,
    LAST_NAMES,
    PLANS_BY_COUNTRY,
    DialingPlan,
)
from deja.generator.sampling import lognormal_amount
from deja.generator.timeline import IST
from deja.support.catalogue import FIXES_BY_ID

TEMPLATE_PACKAGE = "deja.generator.templates"
PARAPHRASE_FILE = "paraphrases.json"

HELP_SLOTS = frozenset({"amount", "payee", "day", "merchant", "country", "waited", "month"})
STORY_SLOTS = frozenset(
    {
        "country",
        "employer",
        "helper_name",
        "relation",
        "age",
        "operator",
        "place",
        "reason",
        "new_number",
        "day",
    }
)
REFERENCE_SLOTS = frozenset({"earlier_channel", "earlier_day"})

SIGNATURE_SLOTS: dict[Story, tuple[str, ...]] = {
    Story.RELOCATION: ("country", "employer"),
    Story.FAMILY_HELPER: ("helper_name", "relation"),
    Story.NUMBER_PORTING: ("operator",),
    Story.LOST_PHONE: ("place", "reason"),
    Story.SIM_DAMAGED: ("operator", "reason"),
    Story.PHONE_STOLEN: ("place", "reason"),
}

EMPLOYERS: tuple[str, ...] = (
    "Al Noor Logistics",
    "Bluewater Shipping",
    "Crescent Hospitality Group",
    "Gulfline Marine Services",
    "Harbourview Consulting",
    "Meridian Health Systems",
    "Northstar Engineering",
    "Oasis Facility Management",
    "Pinecrest Analytics",
    "Summit Tech Partners",
)
RELATIONS: tuple[str, ...] = ("son", "nephew", "grandson", "son-in-law", "niece", "granddaughter")
OPERATORS: tuple[str, ...] = ("Jio", "Airtel", "Vi", "BSNL")
PLACES: tuple[str, ...] = (
    "Dadar station",
    "Majestic bus stand",
    "Howrah station",
    "Charbagh station",
    "Sarojini Nagar market",
    "Kashmere Gate metro",
    "Koyambedu bus stand",
    "Swargate",
    "Ameerpet metro",
    "MG Road",
)
REASONS: tuple[str, ...] = (
    "my rent",
    "my daughter's school fees",
    "a hospital bill",
    "my EMI",
    "my father's medicine bill",
    "the electricity bill",
    "my shop supplier",
)
MERCHANTS: tuple[str, ...] = (
    "BookNest",
    "FitZone",
    "FreshKart",
    "GadgetHub",
    "QuickMeds",
    "StreamMax",
    "StyleBazaar",
    "TiffinBox",
)
SIGNATURE_POOLS: dict[str, tuple[str, ...]] = {
    "country": tuple(plan.country for plan in FOREIGN_PLANS),
    "employer": EMPLOYERS,
    "helper_name": tuple(
        f"{first.title()} {last.title()}" for first in FIRST_NAMES for last in LAST_NAMES
    ),
    "relation": RELATIONS,
    "operator": OPERATORS,
    "place": PLACES,
    "reason": REASONS,
}
CHANNEL_WORDS: dict[SupportChannel, str] = {
    SupportChannel.CHAT: "chat",
    SupportChannel.PHONE: "the phone",
}
ELDER_AGE = (66, 84)
KYC_WAIT_DAYS = (8, 25)
ISSUE_LOOKBACK_DAYS = (1, 5)
CLAIM_LEAD_DAYS = (5, 9)
HELP_AMOUNT_SPREAD = 0.6


Texts = dict[Split, tuple[str, ...]]


class TemplateModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class IssueTemplates(TemplateModel):
    fix_id: str
    weight: int = Field(gt=0)
    text: Texts

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.fix_id not in FIXES_BY_ID:
            raise ValueError(f"unknown fix_id {self.fix_id}")
        check_texts(self.text, HELP_SLOTS, f"issue {self.fix_id}")
        return self


class StoryTemplates(TemplateModel):
    story: Story
    claim: Texts = Field(default_factory=dict)
    change: Texts

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.story.is_planted != bool(self.claim):
            raise ValueError(f"story {self.story} needs claims exactly when it is planted")
        if self.claim:
            check_texts(self.claim, STORY_SLOTS, f"{self.story} claims")
        check_texts(self.change, STORY_SLOTS, f"{self.story} change requests")
        return self


class HelpFile(TemplateModel):
    issue: tuple[IssueTemplates, ...]

    @model_validator(mode="after")
    def _check(self) -> Self:
        fix_ids = [issue.fix_id for issue in self.issue]
        if len(set(fix_ids)) != len(fix_ids):
            raise ValueError("each help issue must resolve with a different fix")
        return self


class StoryFile(TemplateModel):
    reference: Texts
    story: tuple[StoryTemplates, ...]

    @model_validator(mode="after")
    def _check(self) -> Self:
        check_texts(self.reference, REFERENCE_SLOTS, "references")
        if sorted(entry.story for entry in self.story) != sorted(Story):
            raise ValueError("story templates must cover every story exactly once")
        return self


def check_texts(texts: Mapping[Split, Sequence[str]], allowed: frozenset[str], owner: str) -> None:
    if set(texts) != set(Split):
        raise ValueError(f"{owner} must have texts for every split")
    if not all(texts.values()):
        raise ValueError(f"{owner} has an empty split")
    check_slots(texts, allowed, owner)


def check_slots(texts: Mapping[Split, Sequence[str]], allowed: frozenset[str], owner: str) -> None:
    for variants in texts.values():
        for text in variants:
            unknown = slot_names(text) - allowed
            if unknown:
                raise ValueError(f"{owner} uses unknown slots {sorted(unknown)}")


def slot_names(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def render(text: str, slots: dict[str, str]) -> str:
    missing = slot_names(text) - set(slots)
    if missing:
        raise ValueError(f"missing slots {sorted(missing)} for template: {text}")
    return text.format_map(slots)


class ParaphraseFile(TemplateModel):
    model: str
    generated_on: date
    issues: dict[str, Texts] = Field(default_factory=dict)
    claims: dict[Story, Texts] = Field(default_factory=dict)
    changes: dict[Story, Texts] = Field(default_factory=dict)
    references: Texts = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self) -> Self:
        for fix_id, texts in self.issues.items():
            check_slots(texts, HELP_SLOTS, f"paraphrased issue {fix_id}")
        for story, texts in (self.claims | self.changes).items():
            check_slots(texts, STORY_SLOTS, f"paraphrased {story}")
        check_slots(self.references, REFERENCE_SLOTS, "paraphrased references")
        return self


@dataclass(frozen=True, slots=True)
class TemplateBank:
    issues: dict[str, IssueTemplates]
    stories: dict[Story, StoryTemplates]
    references: Texts


def handwritten_templates() -> tuple[HelpFile, StoryFile]:
    package = files(TEMPLATE_PACKAGE)
    help_text = package.joinpath("help.toml").read_text(encoding="utf-8")
    story_text = package.joinpath("stories.toml").read_text(encoding="utf-8")
    return (
        HelpFile.model_validate(tomllib.loads(help_text)),
        StoryFile.model_validate(tomllib.loads(story_text)),
    )


def paraphrases() -> ParaphraseFile | None:
    path = files(TEMPLATE_PACKAGE).joinpath(PARAPHRASE_FILE)
    if not path.is_file():
        return None
    return ParaphraseFile.model_validate_json(path.read_text(encoding="utf-8"))


def merged(base: Texts, extra: Mapping[Split, Sequence[str]] | None) -> Texts:
    if not extra:
        return base
    return {
        split: base[split] + tuple(text for text in extra.get(split, ()) if text not in base[split])
        for split in Split
    }


@cache
def load_templates() -> TemplateBank:
    help_file, story_file = handwritten_templates()
    extra = paraphrases()
    issue_extra = extra.issues if extra else {}
    claim_extra = extra.claims if extra else {}
    change_extra = extra.changes if extra else {}
    reference_extra = extra.references if extra else {}
    stories = {
        entry.story: entry.model_copy(
            update={
                "claim": merged(entry.claim, claim_extra.get(entry.story)) if entry.claim else {},
                "change": merged(entry.change, change_extra.get(entry.story)),
            }
        )
        for entry in story_file.story
    }
    return TemplateBank(
        issues={
            issue.fix_id: issue.model_copy(
                update={"text": merged(issue.text, issue_extra.get(issue.fix_id))}
            )
            for issue in help_file.issue
        },
        stories=stories,
        references=merged(story_file.reference, reference_extra),
    )


@dataclass(frozen=True, slots=True)
class Playbook:
    story: Story
    signature: tuple[tuple[str, str], ...]

    @property
    def dialing_plan(self) -> DialingPlan:
        if self.story is Story.RELOCATION:
            return PLANS_BY_COUNTRY[dict(self.signature)["country"]]
        return INDIA


@dataclass(frozen=True, slots=True)
class PriorContact:
    channel: SupportChannel
    at: datetime


class ScriptWriter:
    def __init__(self, templates: TemplateBank, split: Split, rng: random.Random) -> None:
        self._templates = templates
        self._split = split
        self._rng = rng

    @property
    def issue_weights(self) -> dict[str, int]:
        return {fix_id: issue.weight for fix_id, issue in self._templates.issues.items()}

    def playbook(self, story: Story) -> Playbook:
        signature = tuple(
            (slot, self._rng.choice(SIGNATURE_POOLS[slot])) for slot in SIGNATURE_SLOTS[story]
        )
        return Playbook(story, signature)

    def help(self, fix_id: str, account: Account, moment: datetime) -> str:
        variants = self._templates.issues[fix_id].text[self._split]
        return render(self._rng.choice(variants), self._help_slots(account, moment))

    def plant(self, fix_id: str, account: Account, playbook: Playbook, moment: datetime) -> str:
        return f"{self.help(fix_id, account, moment)} By the way, {self._claim(playbook, moment)}"

    def change(
        self,
        playbook: Playbook,
        new_number: str,
        moment: datetime,
        prior: PriorContact | None = None,
    ) -> str:
        variants = self._templates.stories[playbook.story].change[self._split]
        slots = self._story_slots(playbook, moment) | {"new_number": new_number}
        request = render(self._rng.choice(variants), slots)
        if prior is None:
            return request
        return f"{self._reference(prior)} {request}"

    def _claim(self, playbook: Playbook, moment: datetime) -> str:
        variants = self._templates.stories[playbook.story].claim[self._split]
        return render(self._rng.choice(variants), self._story_slots(playbook, moment))

    def _reference(self, prior: PriorContact) -> str:
        variants = self._templates.references[self._split]
        slots = {
            "earlier_channel": CHANNEL_WORDS[prior.channel],
            "earlier_day": spoken_date(prior.at),
        }
        return render(self._rng.choice(variants), slots)

    def _help_slots(self, account: Account, moment: datetime) -> dict[str, str]:
        rng = self._rng
        issue_day = moment - timedelta(days=rng.randint(*ISSUE_LOOKBACK_DAYS))
        previous_month = moment.astimezone(IST).replace(day=1) - timedelta(days=1)
        amount = lognormal_amount(rng, account.typical_payment_inr, HELP_AMOUNT_SPREAD, step=10)
        return {
            "amount": f"{amount:,}",
            "payee": full_name(rng),
            "day": spoken_date(issue_day),
            "merchant": rng.choice(MERCHANTS),
            "country": rng.choice(FOREIGN_PLANS).country,
            "waited": str(rng.randint(*KYC_WAIT_DAYS)),
            "month": f"{previous_month:%B}",
        }

    def _story_slots(self, playbook: Playbook, moment: datetime) -> dict[str, str]:
        rng = self._rng
        claimed_day = moment + timedelta(days=rng.randint(*CLAIM_LEAD_DAYS))
        filler = {slot: rng.choice(pool) for slot, pool in SIGNATURE_POOLS.items()}
        return (
            filler
            | {"age": str(rng.randint(*ELDER_AGE)), "day": spoken_date(claimed_day)}
            | dict(playbook.signature)
        )


def full_name(rng: random.Random) -> str:
    return f"{rng.choice(FIRST_NAMES).title()} {rng.choice(LAST_NAMES).title()}"


def spoken_date(moment: datetime) -> str:
    local = moment.astimezone(IST)
    return f"{local.day} {local:%B}"
