from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer
from pydantic import TypeAdapter
from rich.console import Console
from rich.table import Table

from deja.domain import Record, SupportRequest
from deja.generator import generate_dataset
from deja.generator.config import Split, WorldSize
from deja.meko.bank import RUNBOOK_MIN_SCORE, MekoBank
from deja.meko.client import MekoClient
from deja.settings import Settings
from deja.support.catalogue import FIXES_BY_ID
from deja.support.knowledge import Knowledge

FLOORS = (0.0, 0.001, 0.01, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 0.9)
OUTPUT = Path("runs/calibration")

app = typer.Typer(add_completion=False)
console = Console()


class Candidate(Record):
    fix_id: str
    score: float


class Lookup(Record):
    ticket_id: str
    message: str
    truth: str
    documented: bool
    local: str | None
    meko: tuple[Candidate, ...]


LOOKUPS = TypeAdapter(list[Lookup])


@app.command()
def main(
    seed: Annotated[int, typer.Option(help="Dev seed to calibrate on.")] = 7,
    refresh: Annotated[bool, typer.Option(help="Search Meko again instead of reusing.")] = False,
    yes: Annotated[bool, typer.Option("--yes", help="Allow spending search quota.")] = False,
) -> None:
    """Choose the knowledge-base score floor for runbooks on a dev world, never on eval."""
    path = OUTPUT / f"runbooks-dev-seed-{seed}.json"
    if refresh or not path.is_file():
        tickets = help_tickets(seed)
        if not yes:
            console.print(
                f"Calibrating searches Meko's knowledge base {tickets} times. "
                "Run again with --yes to spend them."
            )
            raise typer.Exit(code=1)
        lookups = asyncio.run(collect(seed))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(LOOKUPS.dump_json(lookups, indent=2) + b"\n")
        console.print(f"Saved {len(lookups)} lookups to [bold]{path}[/bold]")
    render(LOOKUPS.validate_json(path.read_bytes()), seed)


def help_tickets(seed: int) -> int:
    dataset = generate_dataset(WorldSize.FULL.config(seed, Split.DEV))
    return sum(ticket.request is SupportRequest.HELP for ticket in dataset.tickets)


async def collect(seed: int) -> list[Lookup]:
    dataset = generate_dataset(WorldSize.FULL.config(seed, Split.DEV))
    labels = {label.ticket_id: label for label in dataset.ticket_labels}
    knowledge = Knowledge()
    settings = Settings()
    lookups: list[Lookup] = []
    async with MekoClient(settings.meko_mcp_url, settings.secret("meko_api_key")) as meko:
        bank = await MekoBank.open(meko)
        for ticket in dataset.tickets:
            if ticket.request is not SupportRequest.HELP:
                continue
            truth = labels[ticket.ticket_id].fix_id or ""
            local = await knowledge.match(ticket.message)
            hits = await bank.search(ticket.message)
            lookups.append(
                Lookup(
                    ticket_id=ticket.ticket_id,
                    message=ticket.message,
                    truth=truth,
                    documented=FIXES_BY_ID[truth].documented,
                    local=local.fix_id if local else None,
                    meko=tuple(Candidate(fix_id=hit.fix.fix_id, score=hit.score) for hit in hits),
                )
            )
    return lookups


def shown(lookup: Lookup, floor: float) -> str | None:
    best = lookup.meko[0] if lookup.meko else None
    return best.fix_id if best is not None and best.score >= floor else None


def tally(lookups: list[Lookup], pick: dict[str, str | None]) -> tuple[int, int, int, int]:
    documented = [lookup for lookup in lookups if lookup.documented]
    undocumented = [lookup for lookup in lookups if not lookup.documented]
    right = sum(pick[lookup.ticket_id] == lookup.truth for lookup in documented)
    wrong = sum(pick[lookup.ticket_id] not in {None, lookup.truth} for lookup in documented)
    misleading = sum(pick[lookup.ticket_id] is not None for lookup in undocumented)
    return right, wrong, len(documented) - right - wrong, misleading


def render(lookups: list[Lookup], seed: int) -> None:
    documented = sum(lookup.documented for lookup in lookups)
    table = Table(
        title=(
            f"Runbook retrieval on dev seed {seed}: {documented} documented issues, "
            f"{len(lookups) - documented} without a runbook"
        )
    )
    for header in (
        "Method",
        "Right runbook",
        "Wrong runbook",
        "None shown",
        "Runbook on undocumented",
    ):
        table.add_column(header, justify="right")
    rows = [("Local TF-IDF", {lookup.ticket_id: lookup.local for lookup in lookups})]
    rows += [
        (
            f"Meko, floor {floor:g}" + (" (current)" if floor == RUNBOOK_MIN_SCORE else ""),
            {lookup.ticket_id: shown(lookup, floor) for lookup in lookups},
        )
        for floor in FLOORS
    ]
    for name, pick in rows:
        table.add_row(name, *(str(value) for value in tally(lookups, pick)))
    console.print(table)
    scores = sorted(
        (lookup.meko[0].score, lookup.meko[0].fix_id == lookup.truth)
        for lookup in lookups
        if lookup.meko
    )
    console.print(
        "Top-hit scores, right in green: "
        + " ".join(f"[{'green' if right else 'red'}]{score:.3f}[/]" for score, right in scores)
    )


if __name__ == "__main__":
    app()
