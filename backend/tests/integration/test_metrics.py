"""The numbers of the metrics page, on a few conversations that were counted by hand.

The page is asked for 19, 20 and 21 December. "Today" is Monday the 21st, and the tenant was
opened on the 20th. First messages in that period:

    who  reason         failed   first message  we sent  the courier confirmed         LLM
    A    address        10:00    10:10          3        reattempt at 10:50            0.40
    B    not reachable  10:00    10:30          2        return at 12:00               -
    C    address        10:00    10:20          1        address (reattempt refused)   0.60
    D    not reachable  unknown  11:00          2        opt-out at 11:05              -
    E    other          10:00    09:59          1        nothing: reattempt unknown    -
    I    cash           23:20    00:00          1        payment and reattempt, 00:20  -

E is a scripted customer whose failure we made ourselves, so its time is real. The courier's
clock was a minute ahead there, which counts as 0.
D belongs to a second brand. Its last message was written by a person.

    contacted            6: all of them
    answered             6: each of them wrote "hi"
    agreed               5: all but D, because a STOP is no agreement
    disputed             2: A and B say that nobody came
    resolved             4: A, B, D and I
    rescue booked        2: A and I, so the rate is 2/6. No return came after them
    fixed without slot   1: C. I was also fixed, but it has a slot
    first message        0, 10, 20, 30, 40 minutes, so the median is 20. D is unknown
    within 30 minutes    4 of these 5
    time to resolve      50 (A), 60 (I), 120 (B), so the median is 60. D is unknown
    LLM                  0.40 + 0.60 = 1.00
    messages             10 x 0.115 = 1.15
    hosting              2 days x 50 = 100. The tenant did not exist on the 19th
    cost per rescue      102.15 / 2 = 51.075

Not in the group: F (first message at 23:59 on the 18th), G (at 00:00 on the 22nd) and H (we
never wrote).
"""

import uuid
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any

import pytest

from integration.desk_support import DESK, NO_FACTS, Team, add_team, code
from integration.signing_in import Site, open_site
from secondknock.clock import IST
from secondknock.contracts import WriteOp
from secondknock.db.models import Brand, Conversation, Role

PERIOD = {"from": "2026-12-19", "to": "2026-12-21"}
NOTHING: dict[str, Any] = {
    "contacted": 0,
    "answered": 0,
    "agreed": 0,
    "resolved": 0,
    "rescue_booked": 0,
    "rescue_by_team": 0,
    "rescue_booked_rate": None,
    "fixed_without_slot": 0,
    "calls": 0,
    "calls_answered": 0,
    "disputed": 0,
    "median_minutes_to_first_message": None,
    "within_30_minutes_rate": None,
    "median_minutes_to_resolve": None,
    "cost_per_rescue_inr": None,
    "cost_parts": {"llm": None, "messages": None, "voice": None, "hosting": None},
    "by_reason": [],
    "by_language": [],
    "by_day": [],
    "includes_simulated": False,
}


def at(day: int, time: str) -> datetime:
    hour, minute = map(int, time.split(":"))
    return datetime(2026, 12, day, hour, minute, tzinfo=IST)


@pytest.fixture
async def site(database_url: str) -> AsyncIterator[Site]:
    async with open_site(database_url) as site:
        yield site


async def contact(
    team: Team, first: datetime, sent: int = 1, *, failed: datetime | None = None, **values: Any
) -> Conversation:
    """A conversation with `sent` messages of ours and one from the customer in between."""
    row = await team.conversation(attempted_at=failed, **values)
    await team.message(row, "bot", "Hello", created_at=first)
    await team.message(row, "customer", "hi", created_at=first)
    for _ in range(sent - 1):
        # Much later. Only the first one decides about the group.
        await team.message(row, "human", "Hello", created_at=at(23, "10:00"))
    return row


async def settled(team: Team, row: Conversation, op: WriteOp, when: datetime) -> None:
    await team.write(row, op, finished_at=when)


async def fill(team: Team) -> uuid.UUID:
    """The conversations from the table above. Returns the second brand."""
    other = Brand(
        id=uuid.uuid4(),
        tenant_id=team.tenant_id,
        name="Second Brand",
        tone="warm",
        allowed_ops=[],
        languages=["en"],
        max_reschedules=1,
        max_pincode_failures=1,
    )
    await team.add(other)
    failed = at(20, "10:00")

    # The customer talked about another day later. The failed attempt keeps its reason.
    a = await contact(
        team,
        at(20, "10:10"),
        3,
        failed=failed,
        reason="FUTURE_DELIVERY_REQUESTED",
        event_reason="ADDRESS_ISSUE",
        facts=NO_FACTS | {"attempt_disputed": True},
    )
    await settled(team, a, WriteOp.REATTEMPT, at(20, "10:50"))
    await settled(team, a, WriteOp.REATTEMPT, at(20, "18:00"))  # moved to another day
    await team.llm_call(a, "0.30")
    await team.llm_call(a, "0.10")

    b = await contact(
        team,
        at(20, "10:30"),
        2,
        failed=failed,
        reason="CUSTOMER_NOT_REACHABLE",
        language="hi",
        facts=NO_FACTS | {"attempt_disputed": True},
    )
    await settled(team, b, WriteOp.RTO, at(20, "12:00"))

    c = await contact(team, at(20, "10:20"), failed=failed, reason="ADDRESS_ISSUE")
    await settled(team, c, WriteOp.ADDRESS, at(20, "10:40"))
    await team.write(c, WriteOp.REATTEMPT, state="rejected", finished_at=at(20, "10:41"))
    await team.llm_call(c, "0.60")

    d = await contact(
        team,
        at(20, "11:00"),
        2,
        reason="CUSTOMER_NOT_REACHABLE",
        shipment={"brand_id": other.id},
    )
    await settled(team, d, WriteOp.OPT_OUT, at(20, "11:05"))

    e = await contact(team, at(20, "09:59"), failed=failed, simulated=True, source="sandbox")
    await team.write(e, WriteOp.REATTEMPT, state="unknown")

    i = await contact(
        team, at(19, "00:00"), failed=at(18, "23:20"), reason="COD_NOT_READY", language="ta"
    )
    await settled(team, i, WriteOp.PREPAID, at(19, "00:19"))
    await settled(team, i, WriteOp.REATTEMPT, at(19, "00:20"))

    f = await contact(team, at(18, "23:59"), 2, failed=at(18, "10:00"))
    await settled(team, f, WriteOp.REATTEMPT, at(20, "10:00"))
    await team.llm_call(f, "9.00")
    await contact(team, at(22, "00:00"), failed=at(21, "10:00"))
    h = await team.conversation(attempted_at=failed)
    await team.message(h, "customer", "hello?", created_at=at(20, "10:00"))
    return other.id


@pytest.fixture
async def team(site: Site) -> Team:
    team = await add_team(site, created_at=at(20, "09:00"))
    # The same things happened to two others. None of it may show up.
    await fill(await add_team(site))
    await fill(await add_team(site, "evaluation"))
    return team


async def ask(team: Team, **params: Any) -> dict[str, Any]:
    browser = await team.browser(Role.VIEWER)
    answer = await browser.get(f"{DESK}/metrics", params=PERIOD | params)
    assert answer.status_code == 200, answer.text
    numbers: dict[str, Any] = answer.json()
    return numbers


async def test_the_numbers_of_the_table(team: Team) -> None:
    await fill(team)
    assert await ask(team) == {
        "contacted": 6,
        "answered": 6,
        "agreed": 5,
        "resolved": 4,
        "rescue_booked": 2,
        "rescue_by_team": 0,
        "rescue_booked_rate": pytest.approx(1 / 3),
        "fixed_without_slot": 1,
        "calls": 0,
        "calls_answered": 0,
        "disputed": 2,
        "median_minutes_to_first_message": 20,
        # 0, 10, 20, 30 and 40 minutes. Exactly 30 is still in time.
        "within_30_minutes_rate": 0.8,
        "median_minutes_to_resolve": 60,
        "cost_per_rescue_inr": 51.075,
        "cost_parts": {"llm": 1.0, "messages": 1.15, "voice": 0.0, "hosting": 100.0},
        "by_reason": [
            {"reason": "ADDRESS_ISSUE", "contacted": 2, "rescue_booked": 1, "disputed": 1},
            {"reason": "CUSTOMER_NOT_REACHABLE", "contacted": 2, "rescue_booked": 0, "disputed": 1},
            {"reason": "COD_NOT_READY", "contacted": 1, "rescue_booked": 1, "disputed": 0},
            {"reason": "OTHER", "contacted": 1, "rescue_booked": 0, "disputed": 0},
        ],
        "by_language": [
            {"language": "en", "contacted": 4, "rescue_booked": 1},
            {"language": "hi", "contacted": 1, "rescue_booked": 0},
            {"language": "ta", "contacted": 1, "rescue_booked": 1},
        ],
        # I was contacted at midnight in India, which is still the 18th in London.
        "by_day": [
            {"day": "2026-12-19", "contacted": 1, "rescue_booked": 1},
            {"day": "2026-12-20", "contacted": 5, "rescue_booked": 1},
        ],
        "includes_simulated": True,
    }


async def test_nothing_to_count_gives_null_and_not_zero(team: Team) -> None:
    assert await ask(team) == NOTHING


@pytest.mark.parametrize(
    ("later", "booked", "resolved"),
    [
        ([], 1, 1),
        ([(WriteOp.REATTEMPT, "settled")], 1, 1),  # another day is still one rescue
        ([(WriteOp.RTO, "settled")], 0, 1),
        ([(WriteOp.RTO, "settled"), (WriteOp.REATTEMPT, "settled")], 1, 1),
        # The courier did not confirm the return, so the booking still stands.
        ([(WriteOp.RTO, "rejected")], 1, 1),
        ([(WriteOp.RTO, "unknown")], 1, 1),
        # The courier keeps a booking after each of these. Only a return cancels it.
        ([(WriteOp.OPT_OUT, "settled")], 1, 1),
        ([(WriteOp.ADDRESS, "settled")], 1, 1),
        ([(WriteOp.PREPAID, "settled")], 1, 1),
        ([(WriteOp.RTO, "settled"), (WriteOp.OPT_OUT, "settled")], 0, 1),
        ([(WriteOp.RTO, "settled"), (WriteOp.ADDRESS, "settled")], 0, 1),
    ],
)
async def test_a_booking_counts_until_the_courier_confirms_a_return(
    team: Team, later: list[tuple[WriteOp, str]], booked: int, resolved: int
) -> None:
    row = await contact(team, at(20, "10:00"))
    await settled(team, row, WriteOp.REATTEMPT, at(20, "10:10"))
    for op, state in later:
        await team.write(row, op, state=state, finished_at=at(20, "11:00"))
    numbers = await ask(team)
    assert (numbers["rescue_booked"], numbers["resolved"]) == (booked, resolved)
    # It had a slot once, so it is not a fix without one either.
    assert numbers["fixed_without_slot"] == 0


@pytest.mark.parametrize(
    ("op", "booked"), [(WriteOp.RTO, 0), (WriteOp.REATTEMPT, 1), (WriteOp.OPT_OUT, 1)]
)
async def test_two_conversations_about_one_shipment_are_at_most_one_rescue(
    team: Team, op: WriteOp, booked: int
) -> None:
    first = await contact(team, at(20, "10:00"))
    await settled(team, first, WriteOp.REATTEMPT, at(20, "10:10"))
    second = await contact(team, at(21, "09:00"), after=first)
    await settled(team, second, op, at(21, "09:10"))
    numbers = await ask(team)
    assert (numbers["contacted"], numbers["rescue_booked"]) == (2, booked)


async def test_what_the_team_booked_is_no_yes_of_the_customer(team: Team) -> None:
    person = (await team.user()).id
    by_phone = await contact(team, at(20, "10:00"))
    await team.write(by_phone, WriteOp.REATTEMPT, by=person, finished_at=at(20, "10:10"))
    # A yes to the assistant, and later another day by phone. The later booking is the team's.
    moved = await contact(team, at(20, "11:00"))
    await settled(team, moved, WriteOp.REATTEMPT, at(20, "11:10"))
    await team.write(moved, WriteOp.REATTEMPT, by=person, finished_at=at(20, "12:00"))
    # The other way round, and a return that is no rescue.
    back = await contact(team, at(20, "11:00"))
    await team.write(back, WriteOp.REATTEMPT, by=person, finished_at=at(20, "11:10"))
    await settled(team, back, WriteOp.REATTEMPT, at(20, "12:00"))
    returned = await contact(team, at(20, "11:00"))
    await team.write(returned, WriteOp.RTO, by=person, finished_at=at(20, "11:10"))

    numbers = await ask(team)
    names = ("contacted", "answered", "agreed", "resolved", "rescue_booked", "rescue_by_team")
    assert [numbers[name] for name in names] == [4, 4, 2, 4, 3, 2]


async def test_without_the_scripted_customers(team: Team) -> None:
    """Without E: medians of 10, 20, 30, 40 and of 50, 60, 120. Five of the six conversations
    carry 5/6 of the hosting: 83.3333. So (1 + 9 x 0.115 + 83.3333) / 2 = 42.6842."""
    await fill(team)
    numbers = await ask(team, simulated="false")
    assert numbers["includes_simulated"] is False
    assert (numbers["contacted"], numbers["rescue_booked"]) == (5, 2)
    assert numbers["rescue_booked_rate"] == 0.4
    assert numbers["median_minutes_to_first_message"] == 25
    assert numbers["within_30_minutes_rate"] == 0.75
    parts = {"llm": 1.0, "messages": 1.035, "voice": 0.0, "hosting": 83.3333}
    assert numbers["cost_parts"] == parts
    assert numbers["cost_per_rescue_inr"] == 42.6842
    assert "OTHER" not in {reason["reason"] for reason in numbers["by_reason"]}


async def test_only_the_scripted_customers(team: Team) -> None:
    """Only E: contacted and nothing confirmed. A rate of 0 is a real 0 here."""
    await fill(team)
    assert await ask(team, simulated="true") == NOTHING | {
        "contacted": 1,
        "rescue_booked_rate": 0.0,
        "median_minutes_to_first_message": 0.0,
        "within_30_minutes_rate": 1.0,
        "cost_parts": {"llm": 0.0, "messages": 0.115, "voice": 0.0, "hosting": 16.6667},
        "answered": 1,
        "agreed": 1,
        "by_reason": [{"reason": "OTHER", "contacted": 1, "rescue_booked": 0, "disputed": 0}],
        "by_language": [{"language": "en", "contacted": 1, "rescue_booked": 0}],
        "by_day": [{"day": "2026-12-20", "contacted": 1, "rescue_booked": 0}],
        "includes_simulated": True,
    }


async def test_a_time_that_the_sandbox_made_up_is_not_measured(team: Team) -> None:
    """A scripted customer plays a failure that came with the sandbox, two days old. It counts as
    contacted and rescued, but not in the times. A real one found by polling counts everywhere."""
    old = await contact(team, at(20, "10:00"), failed=at(18, "10:00"), simulated=True)
    await settled(team, old, WriteOp.REATTEMPT, at(20, "10:10"))
    numbers = await ask(team)
    assert (numbers["contacted"], numbers["resolved"], numbers["rescue_booked"]) == (1, 1, 1)
    assert numbers["median_minutes_to_first_message"] is None
    assert numbers["within_30_minutes_rate"] is None
    assert numbers["median_minutes_to_resolve"] is None

    real = await contact(team, at(20, "10:02"), failed=at(20, "10:00"))
    await settled(team, real, WriteOp.REATTEMPT, at(20, "10:12"))
    numbers = await ask(team)
    assert (numbers["contacted"], numbers["rescue_booked"]) == (2, 2)
    assert numbers["median_minutes_to_first_message"] == 2
    assert numbers["within_30_minutes_rate"] == 1
    assert numbers["median_minutes_to_resolve"] == 12


async def test_one_brand(team: Team) -> None:
    """Only D. An opt-out is a result, but not a rescue."""
    brand_id = await fill(team)
    assert await ask(team, brand_id=brand_id) == NOTHING | {
        "contacted": 1,
        "resolved": 1,
        "rescue_booked_rate": 0.0,
        "cost_parts": {"llm": 0.0, "messages": 0.23, "voice": 0.0, "hosting": 16.6667},
        "answered": 1,
        "by_reason": [
            {
                "reason": "CUSTOMER_NOT_REACHABLE",
                "contacted": 1,
                "rescue_booked": 0,
                "disputed": 0,
            }
        ],
        "by_language": [{"language": "en", "contacted": 1, "rescue_booked": 0}],
        "by_day": [{"day": "2026-12-20", "contacted": 1, "rescue_booked": 0}],
    }
    assert await ask(team, brand_id=uuid.uuid4()) == NOTHING


async def test_calls_and_what_they_cost(team: Team) -> None:
    """Two calls in the group, one answered: 0.03 + 0.05 for its two turns. What our voice said is
    no message on WhatsApp, so two messages count. With two days of hosting that makes
    (2 x 0.115 + 0.08 + 100) / 1 = 100.31."""
    booked = await contact(team, at(20, "10:00"))
    call = await team.call(booked, "0.03", "0.05", answered_at=at(20, "10:30"))
    await team.message(
        booked, "bot", "Is this correct?", created_at=at(20, "10:31"), call_id=call.id
    )
    await settled(team, booked, WriteOp.REATTEMPT, at(20, "10:32"))
    missed = await contact(team, at(20, "11:00"))
    await team.call(missed, outcome="missed")
    # First written to on the 22nd, so this one belongs to another period.
    later = await contact(team, at(22, "10:00"))
    await team.call(later, "7.00", answered_at=at(22, "10:30"))

    numbers = await ask(team)
    assert (numbers["contacted"], numbers["calls"], numbers["calls_answered"]) == (2, 2, 1)
    parts = {"llm": 0.0, "messages": 0.23, "voice": 0.08, "hosting": 100.0}
    assert numbers["cost_parts"] == parts
    assert numbers["cost_per_rescue_inr"] == 100.31


async def test_a_period_that_is_not_over_costs_only_the_days_so_far(team: Team) -> None:
    await fill(team)
    numbers = await ask(team, **{"from": "2026-12-21", "to": "2026-12-31"})
    # Only G, and only today: one day.
    assert numbers["contacted"] == 1
    assert numbers["cost_parts"]["hosting"] == 50.0


async def test_without_dates_the_last_seven_days(team: Team) -> None:
    await fill(team)
    browser = await team.browser(Role.VIEWER)
    answer = await browser.get(f"{DESK}/metrics")
    # F was contacted on the 18th.
    assert answer.json()["contacted"] == 7
    assert answer.json() == await ask(team, **{"from": "2026-12-15", "to": "2026-12-21"})


@pytest.mark.parametrize("path", ["metrics", "export.csv"])
async def test_a_period_must_make_sense(team: Team, path: str) -> None:
    browser = await team.browser()
    answer = await browser.get(f"{DESK}/{path}?from=2026-12-21&to=2026-12-20")
    assert code(answer) == (422, "bad_period")
    for wrong in ("from=0001-01-01", "to=9999-12-31", "from=yesterday"):
        answer = await browser.get(f"{DESK}/{path}?{wrong}")
        assert code(answer) == (422, "invalid_request")
