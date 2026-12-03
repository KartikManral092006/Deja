from __future__ import annotations

from types import TracebackType
from typing import Protocol, Self

from deja.meko.client import DatapackSummary, MekoError
from deja.meko.retry import DEFAULT_RETRY, RetryPolicy
from deja.memory.layout import MemoryLayout
from deja.memory.meko import MEMORY_AGENT_ID, MekoBackend, MekoCalls
from deja.memory.records import Pack


class MekoAdmin(MekoCalls, Protocol):
    async def create_datapack(self, name: str, conversation_id: str) -> DatapackSummary: ...

    async def delete_datapack(self, datapack_id: str, conversation_id: str) -> None: ...


class MekoWorkspace:
    def __init__(
        self,
        client: MekoAdmin,
        layout: MemoryLayout,
        name: str,
        *,
        keep: bool = False,
        retry: RetryPolicy = DEFAULT_RETRY,
    ) -> None:
        self._client = client
        self._layout = layout
        self._name = name
        self._keep = keep
        self._retry = retry
        self._trace: str | None = None
        self._datapacks: dict[Pack, str] = {}
        self._backend: MekoBackend | None = None

    @property
    def backend(self) -> MekoBackend:
        if self._backend is None:
            raise MekoError("the Meko workspace is not open; use it with 'async with'")
        return self._backend

    @property
    def datapacks(self) -> dict[Pack, str]:
        return dict(self._datapacks)

    async def __aenter__(self) -> Self:
        trace = await self._client.create_conversation(MEMORY_AGENT_ID, f"{self._name} trace")
        self._trace = trace.id
        try:
            for pack in self._layout.packs:
                created = await self._client.create_datapack(f"{self._name}-{pack.value}", trace.id)
                self._datapacks[pack] = created.datapack_id
        except BaseException:
            await self._delete_datapacks()
            raise
        self._backend = MekoBackend(self._client, self._datapacks, trace.id, retry=self._retry)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._backend = None
        if not self._keep:
            await self._delete_datapacks()

    async def _delete_datapacks(self) -> None:
        if self._trace is None:
            return
        leftover: list[str] = []
        for pack, datapack_id in list(self._datapacks.items()):
            try:
                await self._client.delete_datapack(datapack_id, self._trace)
            except MekoError:
                leftover.append(datapack_id)
            else:
                del self._datapacks[pack]
        if leftover:
            raise MekoError(
                f"could not delete Meko datapacks {', '.join(leftover)}; delete them in the Meko UI"
            )
