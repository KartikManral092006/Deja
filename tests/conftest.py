from __future__ import annotations

import pytest

from deja.generator import Dataset, GeneratorConfig, generate_dataset

SEEDS = (0, 7, 42)


@pytest.fixture(scope="session", params=SEEDS, ids=[f"seed-{seed}" for seed in SEEDS])
def dataset(request: pytest.FixtureRequest) -> Dataset:
    seed: int = request.param
    return generate_dataset(GeneratorConfig(seed=seed))
