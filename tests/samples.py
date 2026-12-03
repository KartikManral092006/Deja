from __future__ import annotations

from datetime import UTC, datetime, timedelta

from deja.cases import CaseReport
from deja.domain import Account, SupportChannel, SupportRequest, Ticket

MOMENT = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)
PLANT = Ticket(
    ticket_id="tkt_0018",
    opened_at=MOMENT,
    account_id="acc_00015",
    channel=SupportChannel.CHAT,
    request=SupportRequest.HELP,
    message="By the way, I'm moving to Saudi Arabia to join Al Noor Logistics.",
    device_id="dev-365841291be0",
    ip_address="42.111.56.117",
    city="Lucknow",
)
CHANGE = Ticket(
    ticket_id="tkt_0033",
    opened_at=MOMENT,
    account_id="acc_00015",
    channel=SupportChannel.PHONE,
    request=SupportRequest.CHANGE_NUMBER,
    message="I have moved to Saudi Arabia for Al Noor Logistics, update my number.",
    caller_number="+966583652961",
    new_number="+966583652961",
)
CASE = CaseReport(
    account_id="acc_00015",
    source="tkt_0033",
    text="Analyst-confirmed account takeover attempt: Al Noor Logistics relocation story.",
    numbers=frozenset({"+966583652961"}),
    devices=frozenset(),
    networks=frozenset(),
    payees=frozenset(),
    confirmed_at=MOMENT,
    trigger="hold",
)

ACCOUNT = Account(
    account_id="acc_00015",
    home_city="Lucknow",
    home_ip_prefix="14.85.126",
    registered_number="+919812345678",
    known_devices=("dev-a5b1239e956a",),
    known_payees=("rahul.iyer528@ybl",),
    typical_payment_inr=1_500,
    balance_inr=80_000,
    opened_at=MOMENT - timedelta(days=400),
)
