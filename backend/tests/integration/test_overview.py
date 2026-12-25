"""The overview of the desk, on twelve conversations that were counted by hand.

"Now" is Monday 21 December, 10:00 in India, so the week began on the 15th.

    who  first message  answered  said yes to          the courier     now              worth
    A    today          yes       a new attempt        confirmed       booked           499.00
    B    yesterday      yes       a new attempt        confirmed       booked, but the  300.50
                                                                       customer took it back
    C    yesterday      yes       a return             confirmed       returned         100.00
    D    today          yes       nothing              -               needs a person
    E    yesterday      no        nothing              -               needs a person
    F    yesterday      yes       online payment       confirmed       online payment
    G    today          yes       nothing: STOP        confirmed       stopped
    H    yesterday      no        nothing              -               closed
    I    today          no        nothing              -               open
    J    today          yes       a new attempt        has not said    open
    K    yesterday      yes       a new attempt        refused         needs a person
    L    on the 14th    yes       a new attempt        confirmed       not in the week
"""

from collections.abc import AsyncIterator
from datetime import datetime, timedelta
from typing import Any

import pytest

from integration.desk_support import DESK, NAME, NO_FACTS, Team, add_team
from integration.signing_in import Site, open_site
from integration.support import MONDAY
from secondknock.contracts import WriteOp
from secondknock.db.models import Conversation, Role

TODAY, YESTERDAY = MONDAY - timedelta(hours=1), MONDAY - timedelta(days=1)
BOOKED = {"on_date": "2026-12-22", "slot": "evening"}


@pytest.fixture
async def site(database_url: str) -> AsyncIterator[Site]:
    async with open_site(database_url) as site:
        yield site


@pytest.fixture
async def team(site: Site) -> Team:
    team = await add_team(site)
    # The same things happened to somebody else. None of it may show up.
    await fill(await add_team(site))
    return team


async def contact(team: Team, first: datetime, *said: str, **values: Any) -> Conversation:
    row = await team.conversation(**values)
    await team.message(row, "bot", "When may we come?", template_key="open", created_at=first)
    for text in said:
        await team.message(row, "customer", text, created_at=first)
    return row


async def fill(team: Team) -> dict[str, Conversation]:
    def worth(amount: str) -> dict[str, Any]:
        return {"shipment": {"cod_amount": amount}}

    late = MONDAY - timedelta(minutes=30)
    a = await contact(
        team, TODAY, "kal shaam", lifecycle="done", facts=NO_FACTS | BOOKED, **worth("499.00")
    )
    b = await contact(
        team,
        YESTERDAY,
        "tomorrow",
        lifecycle="handed_over",
        handover_reason="withdrawn_too_late",
        facts=NO_FACTS | BOOKED,
        **worth("300.50"),
    )
    await team.note(b, "handed_over", at=late)
    c = await contact(team, YESTERDAY, "cancel", lifecycle="done", **worth("100.00"))
    d = await contact(
        team, TODAY, "agent", lifecycle="handed_over", handover_reason="asked_for_human"
    )
    await team.note(d, "handed_over", at=late - timedelta(minutes=5))
    e = await contact(team, YESTERDAY, lifecycle="handed_over", handover_reason="no_reply")
    await team.note(e, "handed_over", at=late + timedelta(minutes=5))
    f = await contact(team, YESTERDAY, "online please", simulated=True)
    g = await contact(team, TODAY, "STOP", lifecycle="opted_out")
    h = await contact(team, YESTERDAY, lifecycle="closed")
    i = await contact(team, TODAY)
    j = await contact(team, TODAY, "tomorrow", lifecycle="writing")
    k = await contact(
        team, YESTERDAY, "tomorrow", lifecycle="handed_over", handover_reason="courier_refused"
    )
    old = await contact(team, MONDAY - timedelta(days=7), "tomorrow", lifecycle="done")

    settled = [
        *((a, WriteOp.REATTEMPT, 40), (b, WriteOp.REATTEMPT, 50), (c, WriteOp.RTO, 60)),
        *((f, WriteOp.PREPAID, 70), (g, WriteOp.OPT_OUT, 45), (old, WriteOp.REATTEMPT, 9_000)),
    ]
    for row, op, minutes in settled:
        yes = await team.message(row, "customer", "STOP" if op is WriteOp.OPT_OUT else "haan")
        await team.write(row, op, yes=yes, finished_at=MONDAY - timedelta(minutes=minutes))
    await team.write(j, WriteOp.REATTEMPT, state="in_flight")
    refused = await team.message(k, "customer", "yes")
    await team.write(k, WriteOp.REATTEMPT, yes=refused, state="rejected", finished_at=MONDAY)
    return {"A": a, "B": b, "C": c, "D": d, "E": e, "F": f} | {
        **{"G": g, "H": h, "I": i, "J": j, "K": k, "L": old}
    }


async def ask(team: Team, path: str = "overview", role: Role = Role.VIEWER, **params: Any) -> Any:
    answer = await (await team.browser(role)).get(f"{DESK}/{path}", params=params)
    assert answer.status_code == 200, answer.text
    return answer.json()


def flow(answer: dict[str, Any]) -> dict[str, Any]:
    """The ends in short: total, and of these agreed, only answered, silent."""
    ends = {
        end["outcome"]: (end["total"], end["agreed"], end["answered"], end["silent"])
        for end in answer["ends"]
    }
    return {**answer, "ends": ends}


async def test_the_flow_of_the_table(team: Team) -> None:
    await fill(team)
    answer = await ask(team)
    assert (answer["first"], answer["last"]) == ("2026-12-15", "2026-12-21")
    assert flow(answer["period"]) == {
        "contacted": 11,
        "answered": 8,
        "agreed": 6,
        "ends": {
            "booked": (2, 2, 0, 0),
            "returned": (1, 1, 0, 0),
            "needs_person": (3, 1, 1, 1),
            "online_payment": (1, 1, 0, 0),
            "stopped": (1, 0, 1, 0),
            "closed": (1, 0, 0, 1),
            "open": (2, 1, 0, 1),
        },
        "booked_inr": "799.50",
        "includes_simulated": True,
    }
    assert flow(answer["today"]) == {
        "contacted": 5,
        "answered": 4,
        "agreed": 2,
        "ends": {
            "booked": (1, 1, 0, 0),
            "returned": (0, 0, 0, 0),
            "needs_person": (1, 0, 1, 0),
            "online_payment": (0, 0, 0, 0),
            "stopped": (1, 0, 1, 0),
            "closed": (0, 0, 0, 0),
            "open": (2, 1, 0, 1),
        },
        "booked_inr": "499.00",
        "includes_simulated": False,
    }
    # B, D, E and K. D has waited since 9:25, and K has no entry that says since when.
    assert answer["waiting"] == {"count": 4, "longest_since": "2026-12-21T03:55:00Z"}


async def test_the_flow_and_the_metrics_count_the_same(team: Team) -> None:
    await fill(team)
    week = (await ask(team))["period"]
    numbers = await ask(team, "metrics")
    for name in ("contacted", "answered", "agreed"):
        assert week[name] == numbers[name], name
    assert flow(week)["ends"]["booked"][0] == numbers["rescue_booked"]


async def test_each_end_opens_exactly_its_conversations(team: Team) -> None:
    rows = await fill(team)

    async def names(**params: Any) -> str:
        items = (await ask(team, "conversations", **params))["items"]
        refs = {item["ref"]: item["outcome"] for item in items}
        if "outcome" in params:
            assert set(refs.values()) <= {params["outcome"]}
        return "".join(name for name, row in rows.items() if str(row.ref) in refs)

    week = {"from": "2026-12-15"}
    assert await names(outcome="booked", **week) == "AB"
    assert await names(outcome="booked") == "ABL"
    assert await names(outcome="returned", **week) == "C"
    assert await names(outcome="needs_person", **week) == "DEK"
    assert await names(outcome="online_payment", **week) == "F"
    assert await names(outcome="stopped", **week) == "G"
    assert await names(outcome="closed", **week) == "H"
    assert await names(outcome="open", **week) == "IJ"
    assert await names(**week) == "ABCDEFGHIJK"
    assert await names(outcome="booked", needs_human="true", **week) == "B"
    # Nobody was contacted in the future.
    assert await names(**{"from": "2026-12-22"}) == "ADGIJ"


async def test_the_disputed_ones(team: Team) -> None:
    disputed = await contact(
        team, TODAY, "nobody came", facts=NO_FACTS | {"attempt_disputed": True}
    )
    await contact(team, TODAY, "tomorrow")
    await contact(team, TODAY, "tomorrow", facts={})
    items = (await ask(team, "conversations", disputed="true"))["items"]
    assert [item["ref"] for item in items] == [str(disputed.ref)]


async def test_the_latest_decisions_from_the_wish_to_the_proof(team: Team) -> None:
    rows = await fill(team)
    decisions = (await ask(team))["decisions"]
    # The newest first. K was refused and J is still open, so they are not here.
    assert [d["ref"] for d in decisions] == [str(rows[name].ref) for name in "AGBCFL"]
    newest, stop = decisions[:2]
    assert (newest["asked"], newest["receipts"][0]["customer_words"]) == ("kal shaam", "haan")
    assert newest["receipts"][0]["courier_confirmed_at"] == "2026-12-21T03:50:00Z"
    # The STOP is the wish and the yes at the same time.
    assert (stop["asked"], stop["receipts"][0]["op"]) == (None, "opt-out")


async def test_a_decision_with_an_open_part_is_not_shown_yet(team: Team) -> None:
    row = await contact(team, TODAY, "to my new flat, tomorrow")
    yes = await team.message(row, "customer", "yes")
    done = await team.write(row, WriteOp.ADDRESS, yes=yes, finished_at=MONDAY)
    await team.write(
        row, WriteOp.REATTEMPT, decision_id=done.decision_id, position=1, state="unknown"
    )
    assert (await ask(team))["decisions"] == []


async def test_a_decision_that_was_taken_back_too_late_is_no_proof(team: Team) -> None:
    row = await contact(team, TODAY, "tomorrow evening")
    yes = await team.message(row, "customer", "yes")
    booked = await team.write(row, WriteOp.REATTEMPT, yes=yes, finished_at=MONDAY)
    assert len((await ask(team))["decisions"]) == 1
    booked.error_code = "WITHDRAWN"
    await team.add(booked)
    assert (await ask(team))["decisions"] == []


async def test_a_guest_reads_no_name_and_no_address(team: Team) -> None:
    row = await contact(team, TODAY)
    await team.message(row, "bot", "Where do you live?", template_key="ask_address")
    await team.message(row, "customer", "Marigold Lane 4, behind the bakery")
    yes = await team.message(row, "customer", f"yes, {NAME}")
    await team.write(row, WriteOp.ADDRESS, {"line1": "Marigold"}, yes=yes, finished_at=MONDAY)
    [seen] = (await ask(team))["decisions"]
    assert (seen["customer_name"], seen["asked"]) == ("R•••", "•••")
    assert seen["receipts"][0]["wanted"] == {"line1": "•••"}
    [seen] = (await ask(team, role=Role.AGENT))["decisions"]
    assert (seen["customer_name"], seen["asked"]) == (NAME, "Marigold Lane 4, behind the bakery")
    # A receipt is masked for everybody.
    assert seen["receipts"][0]["customer_words"] == "•••"


async def test_a_new_desk_has_nothing_to_show(team: Team) -> None:
    answer = await ask(team)
    assert answer["decisions"] == []
    assert answer["waiting"] == {"count": 0, "longest_since": None}
    for part in ("today", "period"):
        assert answer[part]["contacted"] == 0
        assert answer[part]["booked_inr"] is None
        assert {end["total"] for end in answer[part]["ends"]} == {0}
