from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from deja.generator import GeneratorConfig, generate_dataset
from deja.generator.config import Split
from deja.generator.summary import CampaignSummary, DatasetSummary, summarize
from deja.storage.jsonl import read_dataset, write_dataset

app = typer.Typer(
    help="Deja: a support desk whose shared memory can't be turned against it.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


@app.command()
def generate(
    seed: Annotated[int, typer.Option(help="Seed; the same seed always gives the same data.")] = 0,
    split: Annotated[
        Split, typer.Option(help="Template set: dev for building, eval for final results.")
    ] = Split.DEV,
    out: Annotated[
        Path | None, typer.Option(help="Output directory. Defaults to data/<split>-seed-<seed>.")
    ] = None,
    overwrite: Annotated[bool, typer.Option(help="Replace an existing dataset.")] = False,
) -> None:
    """Generate a synthetic event stream and support tickets with ground-truth labels."""
    directory = out if out is not None else Path("data") / f"{split.value}-seed-{seed}"
    dataset = generate_dataset(GeneratorConfig(seed=seed, split=split))
    try:
        write_dataset(dataset, directory, overwrite=overwrite)
    except FileExistsError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(code=1) from error
    console.print(
        f"Wrote {len(dataset.events):,} events and {len(dataset.tickets):,} tickets "
        f"to [bold]{directory}[/bold]"
    )
    render_summary(summarize(dataset))


@app.command()
def describe(
    directory: Annotated[
        Path, typer.Argument(exists=True, file_okay=False, help="A generated dataset directory.")
    ],
) -> None:
    """Summarise a generated dataset, including its ground truth."""
    render_summary(summarize(read_dataset(directory)))


def render_summary(summary: DatasetSummary) -> None:
    overview = Table(title=f"Dataset: {summary.split.value} split, seed {summary.seed}")
    overview.add_column("Metric")
    overview.add_column("Value", justify="right")
    overview.add_row("Accounts", f"{summary.accounts:,}")
    overview.add_row("Events", f"{summary.events:,}")
    for scenario, count in summary.events_by_scenario.items():
        overview.add_row(f"  {scenario.value}", f"{count:,}")
    overview.add_row("Tickets", f"{summary.tickets:,}")
    for request, count in summary.tickets_by_request.items():
        overview.add_row(f"  {request.value}", f"{count:,}")
    overview.add_row("Fraud events / tickets", f"{summary.fraud_events} / {summary.fraud_tickets}")
    for kind, accounts in summary.lookalike_accounts.items():
        overview.add_row(f"Look-alike accounts: {kind.value}", f"{accounts:,}")
    console.print(overview)

    campaigns = Table(title="Attack campaigns")
    for header in ("Campaign", "Type", "Story", "Victims", "Planted", "Linked", "Window"):
        campaigns.add_column(header, no_wrap=True)
    for campaign in summary.campaigns:
        campaigns.add_row(
            campaign.campaign_id,
            campaign.scenario.value,
            story_label(campaign),
            str(campaign.victims),
            str(campaign.planted_victims),
            str(campaign.linked_victims),
            f"{campaign.first_attack:%d %b} to {campaign.last_attack:%d %b}",
        )
    console.print(campaigns)


def story_label(campaign: CampaignSummary) -> str:
    if len(campaign.stories) == 1:
        return next(iter(campaign.stories)).value
    return f"mixed ({len(campaign.stories)})"
