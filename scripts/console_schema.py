from __future__ import annotations

from rich.console import Console

from deja.console.site import SCHEMA_PATH, console_schema

console = Console()


def main() -> None:
    SCHEMA_PATH.write_text(console_schema(), encoding="utf-8")
    console.print(f"Wrote the console data schema to [bold]{SCHEMA_PATH}[/bold]")


if __name__ == "__main__":
    main()
