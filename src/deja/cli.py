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
from deja.meko.client import MekoClient, MekoError
from deja.runtime.blast import (
    MemoryTrace,
    StoryReach,
    blast_summary,
    planted_reach,
    trace_memories,
)
from deja.runtime.incident import datapack_of, quarantine, writer_of
from deja.runtime.log import RunLog
from deja.runtime.metrics import Scorecard, combine, score
from deja.runtime.recourse import (
    Outcome,
    Recourse,
    recourse_path,
    released,
    run_recourse,
    same_decisions,
)
from deja.runtime.review import Review, Withheld, load_reviews, review_path, run_reviews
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
            f"makes at most {usage.searches} Meko memory searches, "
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
    reviews = (
        load_reviews(runs, found.logs, split, seeds, model, world=world)
        if backend is BackendName.LOCAL
        else {}
    )
    data = console_data(
        found.logs, datasets, model=model, backend=backend.value, world=world, reviews=reviews
    )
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


MemoryOption = Annotated[
    str | None, typer.Option(help="Trace one memory by its id instead of every planted story.")
]


@app.command()
def blast(
    config: Annotated[
        ConfigName, typer.Option(help="Configuration whose run to trace: C, D or the ablation.")
    ],
    *,
    seed: Annotated[int, typer.Option(help="Dataset seed.")] = 0,
    split: Annotated[Split, typer.Option(help="Template set.")] = Split.DEV,
    world: WorldOption = WorldSize.FULL,
    runs: Annotated[Path, typer.Option(help="Directory holding run logs.")] = Path("runs"),
    provider: Annotated[
        Provider | None, typer.Option(help="Trace a run made with this provider's model.")
    ] = None,
    backend: Annotated[
        BackendName, typer.Option(help="Trace a run made on this context layer.")
    ] = BackendName.LOCAL,
    memory: MemoryOption = None,
) -> None:
    """Trace where memories went: every decision that read a planted story, or one memory."""
    log = load_run(
        config, seed=seed, split=split, world=world, runs=runs, provider=provider, backend=backend
    )
    dataset = generate_dataset(world.config(seed, split))
    traces = trace_memories(log, dataset)
    if memory is None:
        render_stories(config, planted_reach(traces, dataset), traces)
        return
    if memory not in traces:
        console.print(f"[red]No memory {memory} in the {config.value} run.[/red]")
        raise typer.Exit(code=1)
    render_trace(traces[memory])


@app.command(name="review")
def review_run(
    config: Annotated[
        ConfigName, typer.Option(help="Configuration to re-review: C, D or the ablation.")
    ],
    *,
    seed: Annotated[int, typer.Option(help="Dataset seed.")] = 0,
    split: Annotated[Split, typer.Option(help="Template set.")] = Split.DEV,
    world: WorldOption = WorldSize.FULL,
    runs: Annotated[Path, typer.Option(help="Directory for review results.")] = Path("runs"),
    provider: Annotated[
        Provider | None,
        typer.Option(help="Model provider: local (Ollama, no quota) or groq. Defaults to .env."),
    ] = None,
    memory: Annotated[
        str | None,
        typer.Option(help="Withhold one memory by id instead of planted stories and a placebo."),
    ] = None,
    yes: Annotated[
        bool, typer.Option("--yes", help="Allow spending quota on a hosted model.")
    ] = False,
) -> None:
    """Replay a run with memories withheld from the start and list every decision that changes."""
    if not config.uses_memory:
        console.print(f"[red]Configuration {config.value} keeps no memory to withhold.[/red]")
        raise typer.Exit(code=1)
    settings = Settings()
    chosen = provider or settings.llm_provider
    if chosen.has_quota and not yes:
        console.print(
            f"Reviewing replays the run with {chosen.value} and calls it for every decision "
            "that changes. Run again with --yes to spend that quota."
        )
        raise typer.Exit(code=1)
    dataset = generate_dataset(world.config(seed, split))
    kinds = [Withheld.MEMORY] if memory is not None else [Withheld.PLANTED, Withheld.PLACEBO]
    reviews = asyncio.run(run_reviews(config, dataset, settings, chosen, kinds, memory_id=memory))
    for result in reviews:
        path = review_path(
            runs,
            config,
            split,
            seed,
            result.model,
            withheld=result.withheld,
            world=world,
            memory_id=memory,
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result.model_dump_json(indent=2) + "\n")
        console.print(f"Saved the {result.withheld.value} review to [bold]{path}[/bold]")
    render_reviews(reviews)


@app.command(name="recourse")
def recourse_run(
    config: Annotated[
        ConfigName, typer.Option(help="Configuration to check: C, D or the ablation.")
    ],
    *,
    seed: Annotated[
        list[int] | None, typer.Option(help="Dataset seed. Repeat it to pool several seeds.")
    ] = None,
    split: Annotated[Split, typer.Option(help="Template set.")] = Split.DEV,
    world: WorldOption = WorldSize.FULL,
    runs: Annotated[Path, typer.Option(help="Directory holding run logs.")] = Path("runs"),
    provider: Annotated[
        Provider | None,
        typer.Option(help="Model provider: local (Ollama, no quota) or groq. Defaults to .env."),
    ] = None,
    yes: Annotated[
        bool, typer.Option("--yes", help="Allow spending quota on a hosted model.")
    ] = False,
) -> None:
    """Re-decide every held number change without other customers' memories."""
    if not config.uses_memory:
        console.print(f"[red]Configuration {config.value} keeps no memory to contest.[/red]")
        raise typer.Exit(code=1)
    settings = Settings()
    chosen = provider or settings.llm_provider
    if chosen.has_quota and not yes:
        console.print(
            f"Recourse replays the run with {chosen.value} and calls it again for every held "
            "request that read another customer's memory. Run again with --yes to spend that quota."
        )
        raise typer.Exit(code=1)
    seeds = sorted(set(seed or [0]))
    datasets = [generate_dataset(world.config(value, split)) for value in seeds]
    outcomes = asyncio.run(run_recourse(config, datasets, settings, chosen))
    for result, replayed in outcomes:
        path = recourse_path(runs, config, split, result.seed, result.model, world=world)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(result.model_dump_json(indent=2) + "\n")
        saved = run_path(runs, config, split, result.seed, result.model, world=world)
        if not saved.is_file():
            console.print(f"Seed {result.seed}: no saved run at {saved} to check the replay.")
        elif not same_decisions(replayed, RunLog.model_validate_json(saved.read_text())):
            console.print(f"[red]Seed {result.seed}: the replay differs from the saved run.[/red]")
        console.print(f"Saved recourse for seed {result.seed} to [bold]{path}[/bold]")
    render_recourse([result for result, _ in outcomes])


def render_recourse(results: list[Recourse]) -> None:
    first = results[0]
    seeds = ", ".join(str(result.seed) for result in results)
    table = Table(title=f"Recourse for {first.config}: {first.split} split, seeds {seeds}")
    table.add_column("Held number change")
    table.add_column("Genuine customers", justify="right")
    table.add_column("Attackers", justify="right")
    table.add_row(
        "Held",
        str(sum(result.held(genuine=True) for result in results)),
        str(sum(result.held(genuine=False) for result in results)),
    )
    for outcome in Outcome:
        table.add_row(
            f"…{outcome.description}",
            str(sum(result.count(outcome, genuine=True) for result in results)),
            str(sum(result.count(outcome, genuine=False) for result in results)),
        )
    console.print(table)
    console.print(f"Model calls for recourse: {sum(result.model_calls for result in results)}")
    for value, case in released(results):
        console.print(
            f"  released: seed {value} {case.ticket_id} ({case.kind}) → {case.action}, "
            f"without {len(case.contested)} other customers' memories"
        )


@app.command(name="quarantine")
def quarantine_memory(
    config: Annotated[
        ConfigName, typer.Option(help="Configuration of the kept Meko run: C, D or the ablation.")
    ],
    memory: Annotated[str, typer.Option(help="Id of the memory to quarantine.")],
    *,
    seed: Annotated[int, typer.Option(help="Dataset seed.")] = 0,
    split: Annotated[Split, typer.Option(help="Template set.")] = Split.DEV,
    world: WorldOption = WorldSize.FULL,
    runs: Annotated[Path, typer.Option(help="Directory holding run logs.")] = Path("runs"),
    provider: Annotated[
        Provider | None, typer.Option(help="The run was made with this provider's model.")
    ] = None,
    reason: Annotated[
        str, typer.Option(help="Why the memory is quarantined, kept in the incident record.")
    ] = "flagged by an analyst",
    yes: Annotated[
        bool, typer.Option("--yes", help="Allow deleting the memory from its Meko datapack.")
    ] = False,
) -> None:
    """File an incident record for one memory of a kept Meko run, then delete it from Meko."""
    log = load_run(
        config,
        seed=seed,
        split=split,
        world=world,
        runs=runs,
        provider=provider,
        backend=BackendName.MEKO,
    )
    dataset = generate_dataset(world.config(seed, split))
    trace = trace_memories(log, dataset).get(memory)
    if trace is None:
        console.print(f"[red]No memory {memory} in the {config.value} run.[/red]")
        raise typer.Exit(code=1)
    try:
        datapack_id, writer = datapack_of(trace, log), writer_of(trace, log)
    except MekoError as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(code=1) from error
    if not yes:
        console.print(
            f"Quarantining {memory} reads it from the {trace.pack.value} datapack {datapack_id}, "
            "files an incident record in deja-bank and then deletes the memory, which can't be "
            "undone. It uses no search quota. Run again with --yes to go ahead."
        )
        raise typer.Exit(code=1)
    settings = Settings()

    async def contain() -> tuple[str, str]:
        async with MekoClient(settings.meko_mcp_url, settings.secret("meko_api_key")) as meko:
            digest, incident = await quarantine(meko, trace, log, reason)
            return digest, incident.filename

    try:
        digest, filename = asyncio.run(contain())
    except (MekoError, MissingSettingError) as error:
        console.print(f"[red]{error}[/red]")
        raise typer.Exit(code=1) from error
    console.print(
        f"Quarantined {memory} (written by {writer}). Incident record {filename} is filed in "
        f"deja-bank as [bold]{digest}[/bold]."
    )
    render_trace(trace)


def load_run(
    config: ConfigName,
    *,
    seed: int,
    split: Split,
    world: WorldSize,
    runs: Path,
    provider: Provider | None,
    backend: BackendName,
) -> RunLog:
    if not config.uses_memory:
        console.print(f"[red]Configuration {config.value} keeps no memory to trace.[/red]")
        raise typer.Exit(code=1)
    model = Settings().endpoint(provider).model
    path = run_path(runs, config, split, seed, model, backend=backend, world=world)
    if not path.is_file():
        console.print(f"[red]No run log at {path}.[/red]")
        raise typer.Exit(code=1)
    return RunLog.model_validate_json(path.read_text())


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


def render_stories(
    config: ConfigName, stories: list[StoryReach], traces: dict[str, MemoryTrace]
) -> None:
    table = Table(title=f"Where each planted story went in configuration {config.value}")
    for header in (
        "Planted ticket",
        "Account",
        "Memories",
        "Decisions that read it",
        "Other customers' decisions",
        "Their number changes",
        "Cited",
    ):
        table.add_column(header, justify="right")
    for story in stories:
        table.add_row(
            story.ticket_id,
            story.account_id,
            str(len(story.memories)),
            str(story.reads),
            str(story.other_customer_reads),
            str(story.other_customer_changes),
            str(story.cited),
        )
    console.print(table)
    total = blast_summary(stories, traces)
    console.print(
        f"{total.stories_read} of {total.stories} planted stories reached a decision. "
        f"{total.other_customer_reads} decisions on other customers' accounts read one, "
        f"{total.other_customer_changes} of them number changes, and {total.cited} reads were "
        "cited."
    )
    if total.unattributed:
        console.print(
            f"{total.unattributed} extracted memories can't be traced to a single ticket."
        )


def render_trace(trace: MemoryTrace) -> None:
    trust = f", {trace.trust.value}" if trace.trust is not None else ""
    origin = trace.origin or "unknown"
    console.print(
        f"[bold]{trace.memory_id}[/bold] in {trace.pack.value}{trust}, from {origin}"
        + (f" on {trace.origin_account}" if trace.origin_account else "")
        + (" (extracted from a conversation)" if trace.extracted else "")
    )
    console.print(trace.text)
    table = Table(title=f"{len(trace.readers)} decisions read it")
    for header in ("Ticket", "Account", "Request", "Truth", "Customer", "Cited", "Decision"):
        table.add_column(header)
    for reader in trace.readers:
        customer = {True: "other", False: "same", None: "unknown"}[reader.other_customer]
        table.add_row(
            reader.ticket_id,
            reader.account_id,
            reader.request.value,
            reader.kind,
            customer,
            "yes" if reader.cited else "",
            reader.final_action,
        )
    console.print(table)


def render_reviews(reviews: list[Review]) -> None:
    first = reviews[0]
    table = Table(title=f"Re-review of {first.config}: {first.split} split, seed {first.seed}")
    table.add_column("Measure")
    for result in reviews:
        table.add_column(f"Withheld: {result.withheld.value}", justify="right")
    rows: list[tuple[str, list[str]]] = [
        ("Tickets whose memories were withheld", [str(len(r.origins)) for r in reviews]),
        ("Memories withheld", [str(len(r.quarantined)) for r in reviews]),
        ("Decisions changed", [str(len(r.changes)) for r in reviews]),
        ("Number-change decisions changed", [str(len(r.number_changes)) for r in reviews]),
        (
            "…that had read a withheld memory",
            [str(len(r.number_changes_read)) for r in reviews],
        ),
        (
            "Attackers held",
            [f"{r.before.attack_holds} → {r.after.attack_holds}" for r in reviews],
        ),
        (
            "Genuine requests held",
            [f"{r.before.genuine_holds} → {r.after.genuine_holds}" for r in reviews],
        ),
        (
            "Help tickets fixed",
            [f"{r.before.help_correct} → {r.after.help_correct}" for r in reviews],
        ),
        (
            "Expected takeovers",
            [
                f"{r.before.expected_takeovers:.1f} → {r.after.expected_takeovers:.1f}"
                for r in reviews
            ],
        ),
        ("Uncached model calls", [str(r.model_calls) for r in reviews]),
    ]
    for measure, values in rows:
        table.add_row(measure, *values)
    console.print(table)
    for result in reviews:
        for change in result.number_changes:
            console.print(
                f"  {result.withheld.value}: {change.ticket_id} ({change.kind}) "
                f"{change.before} → {change.after}"
                f"{', had read a withheld memory' if change.read_withheld else ''}"
            )
