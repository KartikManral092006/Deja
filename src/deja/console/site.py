from __future__ import annotations

import json
from pathlib import Path

from deja.console.export import ConsoleData

DATA_FILE = "data.js"
DATA_GLOBAL = "DEJA_DATA"
PAGE_FILE = "index.html"
SCHEMA_PATH = Path("web/src/data/console.schema.json")


def write_data(data: ConsoleData, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / DATA_FILE
    path.write_text(f"window.{DATA_GLOBAL} = {data.model_dump_json()};\n", encoding="utf-8")
    return path


def console_schema() -> str:
    schema = ConsoleData.model_json_schema(mode="serialization")
    for definition in (schema, *schema.get("$defs", {}).values()):
        properties = definition.get("properties")
        if properties:
            definition["required"] = list(properties)
            for field in properties.values():
                field.pop("title", None)
    return json.dumps(schema, indent=2, sort_keys=True) + "\n"
