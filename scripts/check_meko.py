from __future__ import annotations

import asyncio

from rich.console import Console

from deja.meko.client import MekoClient
from deja.settings import Settings

console = Console()


async def main() -> None:
    settings = Settings()
    async with MekoClient(settings.meko_mcp_url, settings.secret("meko_api_key")) as meko:
        tools = await meko.tool_names()
        conversation = await meko.create_conversation(
            "deja:connectivity", "Python connectivity check"
        )
        datapacks = await meko.list_datapacks(conversation.id)
    console.print(f"Connected to Meko from Python: {len(tools)} tools available.")
    for datapack in datapacks:
        console.print(f"  {datapack.datapack_name}  {datapack.datapack_id}")


if __name__ == "__main__":
    asyncio.run(main())
