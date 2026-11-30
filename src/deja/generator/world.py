from __future__ import annotations

from dataclasses import dataclass

from deja.generator.config import GeneratorConfig
from deja.generator.identifiers import IdentifierFactory
from deja.generator.network import NetworkMap
from deja.generator.sampling import derive_rng
from deja.generator.scripts import ScriptWriter, load_templates
from deja.generator.timeline import Timeline


@dataclass(frozen=True, slots=True)
class World:
    config: GeneratorConfig
    timeline: Timeline
    network: NetworkMap
    ids: IdentifierFactory
    writer: ScriptWriter

    @classmethod
    def create(cls, config: GeneratorConfig) -> World:
        ids = IdentifierFactory(derive_rng(config.seed, "identifiers"))
        return cls(
            config=config,
            timeline=Timeline(config.start, config.end),
            network=NetworkMap(ids),
            ids=ids,
            writer=ScriptWriter(load_templates(), config.split, derive_rng(config.seed, "scripts")),
        )
