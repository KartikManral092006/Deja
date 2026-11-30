from __future__ import annotations

import math
import random
from datetime import timedelta


def derive_rng(seed: int, stream: str) -> random.Random:
    return random.Random(f"deja:{seed}:{stream}")


def minutes(rng: random.Random, low: float, high: float) -> timedelta:
    return timedelta(seconds=round(rng.uniform(low, high) * 60))


def rounded(value: float, step: int) -> int:
    return max(step, round(value / step) * step)


def lognormal_amount(rng: random.Random, median: float, spread: float, step: int) -> int:
    return rounded(rng.lognormvariate(math.log(median), spread), step)
