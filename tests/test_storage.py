from __future__ import annotations

from pathlib import Path

import pytest

from deja.generator import Dataset
from deja.storage.jsonl import EVENTS_FILE, LABELS_FILE, read_dataset, write_dataset


def test_dataset_round_trips_through_jsonl(dataset: Dataset, tmp_path: Path) -> None:
    write_dataset(dataset, tmp_path)
    assert read_dataset(tmp_path) == dataset


def test_labels_live_only_in_the_ground_truth_folder(dataset: Dataset, tmp_path: Path) -> None:
    write_dataset(dataset, tmp_path)
    events_text = (tmp_path / EVENTS_FILE).read_text()
    assert "is_fraud" not in events_text
    assert "campaign_id" not in events_text
    assert (tmp_path / LABELS_FILE).is_file()


def test_write_refuses_a_non_empty_directory(dataset: Dataset, tmp_path: Path) -> None:
    write_dataset(dataset, tmp_path)
    with pytest.raises(FileExistsError):
        write_dataset(dataset, tmp_path)
    write_dataset(dataset, tmp_path, overwrite=True)
