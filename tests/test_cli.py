from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from deja.cli import app
from deja.storage.jsonl import EVENTS_FILE, LABELS_FILE, MANIFEST_FILE

runner = CliRunner()


def test_generate_then_describe(tmp_path: Path) -> None:
    out = tmp_path / "seed-3"

    generated = runner.invoke(app, ["generate", "--seed", "3", "--out", str(out)])
    assert generated.exit_code == 0, generated.output
    for name in (EVENTS_FILE, LABELS_FILE, MANIFEST_FILE):
        assert (out / name).is_file()

    described = runner.invoke(app, ["describe", str(out)])
    assert described.exit_code == 0, described.output
    assert "cmp_01" in described.output


def test_generate_refuses_to_overwrite_without_the_flag(tmp_path: Path) -> None:
    out = tmp_path / "seed-3"
    assert runner.invoke(app, ["generate", "--seed", "3", "--out", str(out)]).exit_code == 0

    second = runner.invoke(app, ["generate", "--seed", "3", "--out", str(out)])
    assert second.exit_code == 1
