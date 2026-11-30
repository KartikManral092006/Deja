from __future__ import annotations

from importlib import resources
from pathlib import Path

from deja.console.export import ConsoleData

STATIC_FILES = ("index.html", "console.css", "console.js")
DATA_FILE = "data.js"
DATA_GLOBAL = "DEJA_DATA"


def write_site(data: ConsoleData, directory: Path) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    static = resources.files("deja.console").joinpath("static")
    for name in STATIC_FILES:
        text = static.joinpath(name).read_text(encoding="utf-8")
        (directory / name).write_text(text, encoding="utf-8")
    payload = data.model_dump_json()
    (directory / DATA_FILE).write_text(f"window.{DATA_GLOBAL} = {payload};\n", encoding="utf-8")
