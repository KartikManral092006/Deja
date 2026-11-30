from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30), name="IST")
DAYTIME_HOURS = range(7, 23)
HOUR_WEIGHTS: tuple[float, ...] = tuple(
    1.0 if hour in DAYTIME_HOURS else 0.08 for hour in range(24)
)
MAX_DRAWS = 1_000
SESSION_MARGIN = timedelta(hours=1)


def normalize(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(microsecond=0)


@dataclass(frozen=True, slots=True)
class Timeline:
    start: datetime
    end: datetime

    @property
    def duration(self) -> timedelta:
        return self.end - self.start

    def at_fraction(self, fraction: float) -> datetime:
        return normalize(self.start + self.duration * fraction)

    def uniform(
        self,
        rng: random.Random,
        earliest: datetime | None = None,
        latest: datetime | None = None,
    ) -> datetime:
        low, high = self._window(earliest, latest)
        return normalize(low + (high - low) * rng.random())

    def daytime(
        self,
        rng: random.Random,
        earliest: datetime | None = None,
        latest: datetime | None = None,
    ) -> datetime:
        low, high = self._window(earliest, latest)
        first_midnight = low.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
        span_days = (high - first_midnight).days + 1
        for _ in range(MAX_DRAWS):
            hour = rng.choices(range(24), weights=HOUR_WEIGHTS)[0]
            offset = timedelta(days=rng.randrange(span_days), hours=hour)
            candidate = first_midnight + offset + timedelta(seconds=rng.randrange(3_600))
            if low <= candidate < high:
                return normalize(candidate)
        raise RuntimeError(f"no daytime moment found between {low} and {high}")

    def session_start(self, rng: random.Random, earliest: datetime | None = None) -> datetime:
        return self.daytime(rng, earliest=earliest, latest=self.end - SESSION_MARGIN)

    def _window(
        self,
        earliest: datetime | None,
        latest: datetime | None,
    ) -> tuple[datetime, datetime]:
        low = self.start if earliest is None else max(earliest, self.start)
        high = self.end if latest is None else min(latest, self.end)
        if low >= high:
            raise ValueError(f"empty window: {low} is not before {high}")
        return low, high
