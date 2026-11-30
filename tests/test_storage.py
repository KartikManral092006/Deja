from __future__ import annotations

from pathlib import Path

import pytest

from deja.generator import Dataset
from deja.storage.jsonl import (
    EVENT_LABELS_FILE,
    EVENTS_FILE,
    TICKET_LABELS_FILE,
    TICKETS_FILE,
    read_dataset,
    write_dataset,
)

GROUND_TRUTH_KEYS = ('"is_fraud"', '"campaign_id"', '"scenario"', '"story"', '"step_up_passes"')


def test_dataset_round_trips_through_jsonl(dataset: Dataset, tmp_path: Path) -> None:
    write_dataset(dataset, tmp_path)
    assert read_dataset(tmp_path) == dataset


def test_labels_live_only_in_the_ground_truth_folder(dataset: Dataset, tmp_path: Path) -> None:
    write_dataset(dataset, tmp_path)
    for public_file in (EVENTS_FILE, TICKETS_FILE):
        text = (tmp_path / public_file).read_text()
        assert not any(key in text for key in GROUND_TRUTH_KEYS)
    assert (tmp_path / EVENT_LABELS_FILE).is_file()
    assert (tmp_path / TICKET_LABELS_FILE).is_file()


def test_write_refuses_a_non_empty_directory(dataset: Dataset, tmp_path: Path) -> None:
    write_dataset(dataset, tmp_path)
    with pytest.raises(FileExistsError):
        write_dataset(dataset, tmp_path)
    write_dataset(dataset, tmp_path, overwrite=True)
