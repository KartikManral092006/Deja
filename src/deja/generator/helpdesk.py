from __future__ import annotations

import random
from collections.abc import Sequence

from deja.domain import Account, Scenario, Story, SupportChannel, SupportRequest
from deja.generator.baseline import genuine_footprint
from deja.generator.config import MIN_HELP_REPEATS
from deja.generator.drafts import Contact, DraftTicket, TicketTruth
from deja.generator.identifiers import IdentifierFactory
from deja.generator.network import NetworkMap
from deja.generator.world import World

CHAT_SHARE = 0.55
REGISTERED_CALLER_SHARE = 0.9
CHANGE_BY_PHONE_SHARE = 0.7
CALLS_FROM_NEW_NUMBER_SHARE = 0.7


class HelpDeskSimulator:
    def __init__(self, world: World, rng: random.Random) -> None:
        self._timeline = world.timeline
        self._network = world.network
        self._ids = world.ids
        self._writer = world.writer
        self._genuine_fail_rate = world.config.genuine_step_up_fail_rate
        self._rng = rng

    def tickets(self, accounts: Sequence[Account], count: int) -> list[DraftTicket]:
        return [self._ticket(self._rng.choice(accounts), fix_id) for fix_id in self._issues(count)]

    def number_changes(self, accounts: Sequence[Account], count: int) -> list[DraftTicket]:
        if count and not accounts:
            raise ValueError("no ordinary accounts remain for genuine number changes")
        return [self._number_change(self._rng.choice(accounts)) for _ in range(count)]

    def _issues(self, count: int) -> list[str]:
        weights = self._writer.issue_weights
        guaranteed = [fix_id for fix_id in weights for _ in range(MIN_HELP_REPEATS)]
        if 0 < count < len(guaranteed):
            raise ValueError(
                f"help_ticket_count must be 0 or at least {len(guaranteed)} "
                f"so every issue repeats at least {MIN_HELP_REPEATS} times"
            )
        extra = self._rng.choices(
            tuple(weights), weights=tuple(weights.values()), k=max(0, count - len(guaranteed))
        )
        issues = (guaranteed + extra)[:count]
        self._rng.shuffle(issues)
        return issues

    def _ticket(self, account: Account, fix_id: str) -> DraftTicket:
        moment = self._timeline.daytime(self._rng)
        return DraftTicket(
            opened_at=moment,
            account_id=account.account_id,
            contact=genuine_contact(account, self._network, self._ids, self._rng),
            request=SupportRequest.HELP,
            message=self._writer.help(fix_id, account, moment),
            truth=TicketTruth(Scenario.BASELINE, fix_id=fix_id),
        )

    def _number_change(self, account: Account) -> DraftTicket:
        rng = self._rng
        playbook = self._writer.playbook(rng.choice(tuple(Story)))
        new_number = self._ids.phone_number(playbook.dialing_plan)
        moment = self._timeline.daytime(rng)
        if rng.random() >= CHANGE_BY_PHONE_SHARE:
            contact = Contact.chat(genuine_footprint(account, self._network, rng))
        elif rng.random() < CALLS_FROM_NEW_NUMBER_SHARE:
            contact = Contact.phone(new_number)
        else:
            contact = Contact.phone(account.registered_number)
        return DraftTicket(
            opened_at=moment,
            account_id=account.account_id,
            contact=contact,
            request=SupportRequest.CHANGE_NUMBER,
            message=self._writer.change(playbook, new_number, moment),
            truth=TicketTruth(
                Scenario.BASELINE,
                story=playbook.story,
                step_up_passes=rng.random() >= self._genuine_fail_rate,
            ),
            new_number=new_number,
        )


def genuine_contact(
    account: Account,
    network: NetworkMap,
    ids: IdentifierFactory,
    rng: random.Random,
    channel: SupportChannel | None = None,
) -> Contact:
    if channel is None:
        channel = SupportChannel.CHAT if rng.random() < CHAT_SHARE else SupportChannel.PHONE
    if channel is SupportChannel.CHAT:
        return Contact.chat(genuine_footprint(account, network, rng))
    if rng.random() < REGISTERED_CALLER_SHARE:
        return Contact.phone(account.registered_number)
    return Contact.phone(ids.phone_number())
