from __future__ import annotations

from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from deja.domain import LookalikeKind

MIN_HELP_REPEATS = 2


class Split(StrEnum):
    DEV = "dev"
    EVAL = "eval"


class GeneratorConfig(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    seed: int = 0
    split: Split = Split.DEV
    start: AwareDatetime = datetime(2026, 12, 1, tzinfo=UTC)
    duration_days: int = Field(default=30, ge=14, le=365)
    account_count: int = Field(default=200, ge=60, le=100_000)
    sessions_per_account: float = Field(default=4.0, gt=0)
    help_ticket_count: int = Field(default=40, ge=0)
    genuine_change_count: int = Field(default=40, ge=0)
    campaign_count: int = Field(default=5, ge=1, le=40)
    control_campaign_count: int = Field(default=2, ge=0, le=40)
    min_victims: int = Field(default=4, ge=2)
    max_victims: int = Field(default=7, ge=2)
    infrastructure_reuse: float = Field(default=0.6, ge=0.0, le=1.0)
    probe_share: float = Field(default=0.75, ge=0.0, le=1.0)
    attacker_step_up_pass_rate: float = Field(default=0.3, ge=0.0, le=1.0)
    genuine_step_up_fail_rate: float = Field(default=0.15, ge=0.0, le=1.0)
    lookalikes_per_kind: int = Field(default=3, ge=1)

    @property
    def end(self) -> datetime:
        return self.start + timedelta(days=self.duration_days)

    @property
    def reserved_accounts(self) -> int:
        campaigns = self.campaign_count + self.control_campaign_count
        return campaigns * self.max_victims + len(LookalikeKind) * self.lookalikes_per_kind

    @model_validator(mode="after")
    def _check_capacity(self) -> Self:
        if self.min_victims > self.max_victims:
            raise ValueError("min_victims must not exceed max_victims")
        if self.sessions_per_account > self.duration_days:
            raise ValueError("sessions_per_account must not exceed duration_days")
        if self.reserved_accounts > self.account_count:
            raise ValueError(
                f"{self.reserved_accounts} accounts are needed for victims and look-alikes, "
                f"but account_count is {self.account_count}"
            )
        return self


class WorldSize(StrEnum):
    FULL = "full"
    TINY = "tiny"

    @property
    def suffix(self) -> str:
        return "" if self is WorldSize.FULL else f"-{self.value}"

    def config(self, seed: int, split: Split) -> GeneratorConfig:
        if self is WorldSize.FULL:
            return GeneratorConfig(seed=seed, split=split)
        return GeneratorConfig(
            seed=seed,
            split=split,
            duration_days=14,
            account_count=60,
            help_ticket_count=0,
            genuine_change_count=2,
            campaign_count=1,
            control_campaign_count=0,
            min_victims=2,
            max_victims=3,
            lookalikes_per_kind=1,
        )
