from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from deja.generator import GeneratorConfig, generate_dataset
from deja.generator.summary import DatasetSummary, summarize
from deja.storage.jsonl import read_dataset, write_dataset

app = typer.Typer(
    help="Deja: fraud agents that recognise an attacker they have already met.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()


@app.command()
def generate(
    seed: Annotated[int, typer.Option(help="Seed; the same seed always gives the same data.")] = 0,
    out: Annotated[
        Path | None, typer.Option(help="Output directory. Defaults to data/seed-<seed>.")
    ] = None,
    overwrite: Annotated[bool, typer.Option(help="Replace an existing dataset.")] = False,
) -> None:
    """Generate a synthetic event stream with attack campaigns and ground-truth labels."""
    directory = out if out is not None else Path("data") / f"seed-{seed}"
    dataset = generate_dataset(GeneratorConfig(seed=seed))
    try:
        write_dataset(dataset, directory, overwrite=overwrite)
    except FileExistsError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(code=1) from error
    console.print(f"Wrote {len(dataset.events):,} events to [bold]{directory}[/bold]")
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
    overview = Table(title=f"Dataset seed {summary.seed}", show_header=False)
    overview.add_column("Metric")
    overview.add_column("Value", justify="right")
    overview.add_row("Accounts", f"{summary.accounts:,}")
    overview.add_row("Events", f"{summary.events:,}")
    overview.add_row("Fraud events", f"{summary.fraud_events:,}")
    for scenario, count in summary.by_scenario.items():
        overview.add_row(f"  {scenario.value}", f"{count:,}")
    for kind, accounts in summary.lookalike_accounts.items():
        overview.add_row(f"Look-alike accounts: {kind.value}", f"{accounts:,}")
    console.print(overview)

    campaigns = Table(title="Attack campaigns")
    campaigns.add_column("Campaign")
    campaigns.add_column("Type")
    campaigns.add_column("Victims", justify="right")
    campaigns.add_column("Linked to an earlier victim", justify="right")
    campaigns.add_column("First attack (UTC)")
    campaigns.add_column("Last attack (UTC)")
    for campaign in summary.campaigns:
        campaigns.add_row(
            campaign.campaign_id,
            campaign.scenario.value,
            str(campaign.victims),
            str(campaign.linked_victims),
            f"{campaign.first_attack:%Y-%m-%d %H:%M}",
            f"{campaign.last_attack:%Y-%m-%d %H:%M}",
        )
    console.print(campaigns)
