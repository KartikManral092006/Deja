from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from deja.cli import app
from deja.generator.config import Split, WorldSize
from deja.storage.jsonl import (
    EVENT_LABELS_FILE,
    EVENTS_FILE,
    MANIFEST_FILE,
    TICKET_LABELS_FILE,
    TICKETS_FILE,
    read_dataset,
)

runner = CliRunner()
TINY_TICKET_LIMIT = 15
DATASET_FILES = (EVENTS_FILE, TICKETS_FILE, EVENT_LABELS_FILE, TICKET_LABELS_FILE, MANIFEST_FILE)


def test_generate_then_describe(tmp_path: Path) -> None:
    out = tmp_path / "dev-seed-3"

    generated = runner.invoke(app, ["generate", "--seed", "3", "--out", str(out)])
    assert generated.exit_code == 0, generated.output
    for name in DATASET_FILES:
        assert (out / name).is_file()

    described = runner.invoke(app, ["describe", str(out)])
    assert described.exit_code == 0, described.output
    assert "cmp_01" in described.output


def test_generate_accepts_the_eval_split(tmp_path: Path) -> None:
    out = tmp_path / "eval-seed-3"
    result = runner.invoke(app, ["generate", "--seed", "3", "--split", "eval", "--out", str(out)])
    assert result.exit_code == 0, result.output
    assert '"split": "eval"' in (out / MANIFEST_FILE).read_text()


def test_generate_writes_a_tiny_world_on_request(tmp_path: Path) -> None:
    out = tmp_path / "dev-seed-3-tiny"
    result = runner.invoke(app, ["generate", "--seed", "3", "--world", "tiny", "--out", str(out)])
    assert result.exit_code == 0, result.output
    manifest = read_dataset(out)
    assert manifest.config == WorldSize.TINY.config(3, Split.DEV)
    assert len(manifest.tickets) <= TINY_TICKET_LIMIT


def test_generate_refuses_to_overwrite_without_the_flag(tmp_path: Path) -> None:
    out = tmp_path / "dev-seed-3"
    assert runner.invoke(app, ["generate", "--seed", "3", "--out", str(out)]).exit_code == 0

    second = runner.invoke(app, ["generate", "--seed", "3", "--out", str(out)])
    assert second.exit_code == 1
