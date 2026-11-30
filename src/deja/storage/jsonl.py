from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from pydantic import BaseModel

from deja.domain import Account, Event, Label, Record, Ticket, TicketLabel
from deja.generator.config import GeneratorConfig
from deja.generator.dataset import Dataset

FORMAT_VERSION = 2
MANIFEST_FILE = Path("manifest.json")
ACCOUNTS_FILE = Path("accounts.jsonl")
EVENTS_FILE = Path("events.jsonl")
TICKETS_FILE = Path("tickets.jsonl")
GROUND_TRUTH_DIR = Path("ground_truth")
EVENT_LABELS_FILE = GROUND_TRUTH_DIR / "event_labels.jsonl"
TICKET_LABELS_FILE = GROUND_TRUTH_DIR / "ticket_labels.jsonl"


class Manifest(Record):
    format_version: int
    config: GeneratorConfig
    account_count: int
    event_count: int
    ticket_count: int


def write_dataset(dataset: Dataset, directory: Path, *, overwrite: bool = False) -> None:
    if directory.exists() and any(directory.iterdir()) and not overwrite:
        raise FileExistsError(f"{directory} is not empty; pass overwrite to replace it")
    (directory / GROUND_TRUTH_DIR).mkdir(parents=True, exist_ok=True)
    _write_lines(directory / ACCOUNTS_FILE, dataset.accounts)
    _write_lines(directory / EVENTS_FILE, dataset.events)
    _write_lines(directory / TICKETS_FILE, dataset.tickets)
    _write_lines(directory / EVENT_LABELS_FILE, dataset.labels)
    _write_lines(directory / TICKET_LABELS_FILE, dataset.ticket_labels)
    manifest = Manifest(
        format_version=FORMAT_VERSION,
        config=dataset.config,
        account_count=len(dataset.accounts),
        event_count=len(dataset.events),
        ticket_count=len(dataset.tickets),
    )
    (directory / MANIFEST_FILE).write_text(manifest.model_dump_json(indent=2) + "\n")


def read_dataset(directory: Path) -> Dataset:
    manifest = Manifest.model_validate_json((directory / MANIFEST_FILE).read_text())
    if manifest.format_version != FORMAT_VERSION:
        raise ValueError(f"unsupported dataset format version {manifest.format_version}")
    dataset = Dataset(
        config=manifest.config,
        accounts=_read_lines(directory / ACCOUNTS_FILE, Account),
        events=_read_lines(directory / EVENTS_FILE, Event),
        labels=_read_lines(directory / EVENT_LABELS_FILE, Label),
        tickets=_read_lines(directory / TICKETS_FILE, Ticket),
        ticket_labels=_read_lines(directory / TICKET_LABELS_FILE, TicketLabel),
    )
    counts = (len(dataset.accounts), len(dataset.events), len(dataset.tickets))
    expected = (manifest.account_count, manifest.event_count, manifest.ticket_count)
    if counts != expected:
        raise ValueError(f"{directory} does not match its manifest counts")
    return dataset


def _write_lines(path: Path, records: Iterable[BaseModel]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(record.model_dump_json())
            handle.write("\n")


def _read_lines[RecordT: BaseModel](path: Path, model: type[RecordT]) -> tuple[RecordT, ...]:
    with path.open(encoding="utf-8") as handle:
        return tuple(model.model_validate_json(line) for line in handle if line.strip())
