from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from rich.console import Console
from rich.table import Table

from deja.generator.paraphrase import (
    SYSTEM_PROMPT,
    Group,
    Outcome,
    build_file,
    collect_groups,
    existing_texts,
    prompt_for,
    rejection,
)
from deja.generator.scripts import PARAPHRASE_FILE
from deja.llm.base import Message
from deja.llm.chat import ChatClient
from deja.settings import Provider, Settings

console = Console()
OUTPUT = Path(__file__).resolve().parents[1] / "src/deja/generator/templates" / PARAPHRASE_FILE
JSON_OBJECT = re.compile(r"\{.*\}", re.DOTALL)


async def paraphrase(client: ChatClient, groups: list[Group]) -> Outcome:
    outcome = Outcome()
    seen = existing_texts()
    for group in groups:
        completion = await client.complete(
            [Message("system", SYSTEM_PROMPT), Message("user", prompt_for(group))],
            temperature=0.8,
            max_tokens=900,
        )
        outcome.tokens += completion.total_tokens
        match = JSON_OBJECT.search(completion.content)
        try:
            versions = json.loads(match.group(0)) if match else {}
        except json.JSONDecodeError:
            versions = {}
        if not isinstance(versions, dict) or not versions:
            outcome.rejected["unreadable reply"] += 1
            continue
        for index, source in enumerate(group.templates, 1):
            candidates = versions.get(str(index), [])
            for candidate in candidates if isinstance(candidates, list) else []:
                if not isinstance(candidate, str):
                    outcome.rejected["not text"] += 1
                    continue
                text = candidate.strip()
                reason = rejection(text, source, group, seen)
                if reason is not None:
                    outcome.rejected[reason] += 1
                    continue
                seen.add(text.casefold())
                outcome.accepted[(group.kind, group.key, group.split)].append(text)
        console.print(f"  {group.label}: {completion.total_tokens} tokens")
    return outcome


def main() -> int:
    parser = argparse.ArgumentParser(description="Reword message templates with a language model.")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing file.")
    parser.add_argument(
        "--provider",
        type=Provider,
        choices=list(Provider),
        default=Provider.GROQ,
        help="Model provider used for rewording.",
    )
    arguments = parser.parse_args()
    if OUTPUT.exists() and not arguments.overwrite:
        console.print(f"[red]{OUTPUT} exists.[/red] Pass --overwrite to replace it.")
        return 1

    return asyncio.run(reword(arguments.provider))


async def reword(provider: Provider) -> int:
    settings = Settings()
    groups = collect_groups()
    async with ChatClient.for_endpoint(settings.endpoint(provider)) as client:
        if client.model not in await client.available_models():
            console.print(f"[red]{client.model} is not offered by Groq.[/red]")
            return 1
        console.print(f"Rewording {len(groups)} template groups with {client.model}")
        outcome = await paraphrase(client, groups)

    generated = build_file(client.model, datetime.now(UTC).date(), outcome)
    OUTPUT.write_text(generated.model_dump_json(indent=2) + "\n")
    report(outcome)
    return 0


def report(outcome: Outcome) -> None:
    table = Table(title="Accepted rewordings")
    for header in ("Group", "Split", "Accepted"):
        table.add_column(header)
    for (kind, key, split), texts in sorted(outcome.accepted.items()):
        table.add_row(f"{kind} {key}", split.value, str(len(texts)))
    console.print(table)
    accepted = sum(len(texts) for texts in outcome.accepted.values())
    rejected = sum(outcome.rejected.values())
    console.print(f"Accepted {accepted}, rejected {rejected}: {dict(outcome.rejected)}")
    console.print(f"Tokens used: {outcome.tokens:,}. Written to {OUTPUT}")


if __name__ == "__main__":
    sys.exit(main())
