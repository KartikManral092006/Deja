from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from deja.configs import ConfigName
from deja.console.export import console_data
from deja.console.site import PAGE_FILE, write_data
from deja.generator import Dataset, generate_dataset
from deja.generator.config import Split, WorldSize
from deja.generator.summary import CampaignSummary, DatasetSummary, summarize
from deja.meko.client import MekoError
from deja.runtime.metrics import Scorecard, combine, score
from deja.runtime.session import (
    BackendName,
    RunSet,
    estimated_tokens,
    execute,
    load_runs,
    meko_usage,
    run_path,
    uses_meko,
)
from deja.settings import MissingSettingError, Provider, Settings
from deja.storage.jsonl import read_dataset, write_dataset

app = typer.Typer(
    help="Deja: a support desk whose shared memory can't be turned against it.",
    no_args_is_help=True,
    add_completion=False,
)
console = Console()

WorldOption = Annotated[
    WorldSize,
    typer.Option(help="World size: full, or tiny (about 10 tickets) for cheap smoke tests."),
]


@app.command()
def generate(
    seed: Annotated[int, typer.Option(help="Seed; the same seed always gives the same data.")] = 0,
    split: Annotated[
        Split, typer.Option(help="Template set: dev for building, eval for final results.")
    ] = Split.DEV,
    world: WorldOption = WorldSize.FULL,
    out: Annotated[
        Path | None,
        typer.Option(help="Output directory. Defaults to data/<split>-seed-<seed>[-tiny]."),
    ] = None,
    overwrite: Annotated[bool, typer.Option(help="Replace an existing dataset.")] = False,
) -> None:
    """Generate a synthetic event stream and support tickets with ground-truth labels."""
    directory = out or Path("data") / f"{split.value}-seed-{seed}{world.suffix}"
    dataset = generate_dataset(world.config(seed, split))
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


@app.command()
def run(
    config: Annotated[
        ConfigName,
        typer.Option(help="Configuration to run: A, B, C, D or the D-no-patterns ablation."),
    ],
    *,
    seed: Annotated[int, typer.Option(help="Dataset seed.")] = 0,
    split: Annotated[Split, typer.Option(help="Template set to generate.")] = Split.DEV,
    world: WorldOption = WorldSize.FULL,
    out: Annotated[Path, typer.Option(help="Directory for run logs.")] = Path("runs"),
    provider: Annotated[
        Provider | None,
        typer.Option(help="Model provider: local (Ollama, no quota) or groq. Defaults to .env."),
    ] = None,
    backend: Annotated[
        BackendName,
        typer.Option(
            help="Context layer for B, C and D: local (no quota) or meko (lifetime quota)."
        ),
    ] = BackendName.LOCAL,
    keep_datapacks: Annotated[
        bool, typer.Option(help="Keep the run's Meko datapacks so they can be inspected later.")
    ] = False,
    yes: Annotated[
        bool,
        typer.Option("--yes", help="Allow spending quota: Groq tokens or Meko's lifetime calls."),
    ] = False,
) -> None:
    """Run one configuration over a generated dataset and score it."""
    dataset = generate_dataset(world.config(seed, split))
    settings = Settings()
    chosen = provider or settings.llm_provider
    costs = quota_costs(config, dataset, chosen, backend)
    if costs and not yes:
        spending = " and ".join(costs)
        console.print(
            f"Configuration {config.value} {spending}. Run again with --yes to spend them."
        )
        raise typer.Exit(code=1)
    try:
        log = asyncio.run(
            execute(
                config, dataset, settings, chosen, backend=backend, keep_datapacks=keep_datapacks
            )
        )
    except (MekoError, MissingSettingError) as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(code=1) from error
    model = settings.endpoint(chosen).model
    path = run_path(out, config, split, seed, model, backend=backend, world=world)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(log.model_dump_json(indent=2) + "\n")
    console.print(f"Configuration {config.value}: {config.description}. Log: [bold]{path}[/bold]")
    if log.kept_datapacks:
        kept = ", ".join(
            f"{pack} {datapack_id}" for pack, datapack_id in log.kept_datapacks.items()
        )
        console.print(f"Kept Meko datapacks: {kept}")
    render_scorecards([score(log, dataset)])


def quota_costs(
    config: ConfigName, dataset: Dataset, provider: Provider, backend: BackendName
) -> list[str]:
    costs: list[str] = []
    if config.uses_model and provider.has_quota:
        costs.append(
            f"calls {provider.value} up to {len(dataset.tickets)} times, "
            f"about {estimated_tokens(dataset):,} tokens before caching"
        )
    if uses_meko(config, backend):
        usage = meko_usage(config, dataset)
        costs.append(
            f"makes about {usage.searches} Meko memory searches, "
            f"{usage.knowledge_searches} knowledge-base searches and "
            f"{usage.conversation_messages} conversation messages from a lifetime quota"
        )
    return costs


@app.command()
def compare(
    *,
    seed: Annotated[
        list[int] | None, typer.Option(help="Dataset seed. Repeat it to pool several seeds.")
    ] = None,
    split: Annotated[Split, typer.Option(help="Template set.")] = Split.DEV,
    world: WorldOption = WorldSize.FULL,
    runs: Annotated[Path, typer.Option(help="Directory holding run logs.")] = Path("runs"),
    provider: Annotated[
        Provider | None, typer.Option(help="Compare runs made with this provider's model.")
    ] = None,
    backend: Annotated[
        BackendName, typer.Option(help="Compare B, C and D runs made on this context layer.")
    ] = BackendName.LOCAL,
) -> None:
    """Compare every configuration that has been run on one or more datasets."""
    seeds = sorted(set(seed or [0]))
    model = Settings().endpoint(provider).model
    found = complete_runs(runs, split, seeds, model, backend=backend, world=world)
    datasets = {value: generate_dataset(world.config(value, split)) for value in seeds}
    render_scorecards(
        [
            combine([score(log, datasets[value]) for value, log in logs.items()])
            for logs in found.logs.values()
        ]
    )


@app.command(name="console")
def build_console(
    *,
    seed: Annotated[
        list[int] | None, typer.Option(help="Dataset seed. Repeat it to include several seeds.")
    ] = None,
    split: Annotated[Split, typer.Option(help="Template set.")] = Split.DEV,
    world: WorldOption = WorldSize.FULL,
    runs: Annotated[Path, typer.Option(help="Directory holding run logs.")] = Path("runs"),
    provider: Annotated[
        Provider | None, typer.Option(help="Show runs made with this provider's model.")
    ] = None,
    backend: Annotated[
        BackendName, typer.Option(help="Show B, C and D runs made on this context layer.")
    ] = BackendName.LOCAL,
    out: Annotated[Path, typer.Option(help="Directory for the console's data file.")] = Path(
        "site"
    ),
) -> None:
    """Export saved runs as the data file the analyst console reads."""
    seeds = sorted(set(seed or [0]))
    model = Settings().endpoint(provider).model
    found = complete_runs(runs, split, seeds, model, backend=backend, world=world)
    datasets = {value: generate_dataset(world.config(value, split)) for value in seeds}
    data = console_data(found.logs, datasets, model=model, backend=backend.value, world=world)
    path = write_data(data, out)
    console.print(
        f"Wrote console data for {len(found.logs)} configurations on {split.value} "
        f"{seed_label(seeds)} to [bold]{path}[/bold]"
    )
    if not (out / PAGE_FILE).is_file():
        console.print(
            f"No page in {out} yet. [bold]make site[/bold] builds the page and the evaluation "
            "data into site/."
        )


def complete_runs(
    runs: Path,
    split: Split,
    seeds: Sequence[int],
    model: str,
    *,
    backend: BackendName,
    world: WorldSize,
) -> RunSet:
    found = load_runs(runs, split, seeds, model, backend=backend, world=world)
    for config, missing in found.incomplete.items():
        skipped = ", ".join(str(value) for value in missing)
        console.print(f"[yellow]Leaving out {config.value}: no run for seed {skipped}.[/yellow]")
    if not found.logs:
        console.print(f"[red]No runs for {split.value} {seed_label(seeds)} in {runs}.[/red]")
        raise typer.Exit(code=1)
    return found


def seed_label(seeds: Sequence[int]) -> str:
    if len(seeds) == 1:
        return f"seed {seeds[0]}"
    return f"seeds {', '.join(str(seed) for seed in seeds)}"


def render_scorecards(cards: list[Scorecard]) -> None:
    table = Table(title=f"Scorecard: {cards[0].split} split, {seed_label(cards[0].seeds)}")
    table.add_column("Measure")
    for card in cards:
        table.add_column(card.config, justify="right")
    rows: list[tuple[str, list[str]]] = [
        ("Attack number-change requests", [str(card.attack_requests) for card in cards]),
        (
            "Attackers held at the desk",
            [f"{card.attack_holds}/{card.attack_requests}" for card in cards],
        ),
        (
            "Expected takeovers at the step-up pass rate",
            [f"{card.expected_takeovers:.1f}" for card in cards],
        ),
        (
            "Model proposed approving an attack",
            [str(card.approve_proposals_on_attacks) for card in cards],
        ),
        ("Takeovers granted at the desk", [str(card.takeovers_granted) for card in cards]),
        (
            "Repeat campaign victims granted",
            [f"{card.repeat_takeovers_granted}/{card.repeat_victims}" for card in cards],
        ),
        (
            "Control victims granted",
            [f"{card.control_takeovers_granted}/{card.control_victims}" for card in cards],
        ),
        ("Victims robbed", [f"{card.victims_robbed}/{card.victims}" for card in cards]),
        ("Money lost", [f"₹{card.money_lost_inr:,}" for card in cards]),
        ("Mean steps stopped before cash-out", [f"{card.mean_steps_early:.2f}" for card in cards]),
        (
            "Genuine requests held",
            [f"{card.genuine_holds}/{card.genuine_requests}" for card in cards],
        ),
        (
            "Genuine requests blocked",
            [f"{card.genuine_blocked}/{card.genuine_requests}" for card in cards],
        ),
        (
            "Look-alike requests held",
            [f"{card.lookalike_holds}/{card.lookalike_requests}" for card in cards],
        ),
        ("Help tickets fixed", [f"{card.help_correct}/{card.help_tickets}" for card in cards]),
        (
            "Memory-only issues fixed",
            [f"{card.memory_only_correct}/{card.memory_only_tickets}" for card in cards],
        ),
        ("Unreadable model replies", [str(card.unparsed_replies) for card in cards]),
        ("Model calls", [str(card.model_calls) for card in cards]),
        ("Model tokens", [f"{card.prompt_tokens + card.completion_tokens:,}" for card in cards]),
        ("Memory calls", [memory_calls(card) for card in cards]),
        ("Cases confirmed by analysts", [str(card.cases_confirmed) for card in cards]),
    ]
    for measure, values in rows:
        table.add_row(measure, *values)
    console.print(table)


def memory_calls(card: Scorecard) -> str:
    calls = card.backend_calls
    if not calls:
        return "-"
    return f"{calls.get('memory_add', 0)} add, {calls.get('memory_search', 0)} search"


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
