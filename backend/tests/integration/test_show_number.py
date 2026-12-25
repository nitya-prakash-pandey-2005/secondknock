"""The phone number of a customer, for the person who has to call them."""

import logging
from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.desk_support import code
from integration.engine_support import dump
from integration.outbox_support import always
from integration.real_desk import Case, RealDesk, open_real_desk
from tms_simulator.faults import Fault, Operation

PHONE = "9000000037"


@pytest.fixture
async def desk(engine: AsyncEngine, database_url: str) -> AsyncIterator[RealDesk]:
    async with open_real_desk(engine, database_url) as desk:
        yield desk


async def test_the_person_who_holds_it_sees_the_number_and_the_timeline_says_so(
    desk: RealDesk, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    case = await desk.case(phone=PHONE)
    answer = await case.browser.post(f"{case.path}/number")
    assert answer.status_code == 200, answer.text
    assert answer.json() == {"phone": PHONE}
    assert answer.headers["Cache-Control"] == "no-store"
    [event] = [e for e in await desk.shop.events(case.chat) if e.kind == "number_viewed"]
    row = await desk.shop.row(case.chat)
    assert (event.actor, event.user_id, event.data) == ("human", row.held_by, {"outcome": "shown"})
    # Nowhere else: not in any table, any log line or any other answer.
    assert PHONE not in await dump(desk.shop.db)
    assert PHONE not in "\n".join(str(record.__dict__) for record in caplog.records)
    assert PHONE not in (await case.browser.get(case.path)).text
    assert await case.bot_texts() == []


async def test_a_courier_without_a_number(desk: RealDesk) -> None:
    case = await desk.case(phone="")
    assert (await case.browser.post(f"{case.path}/number")).json() == {"phone": None}
    [event] = [e for e in await desk.shop.events(case.chat) if e.kind == "number_viewed"]
    assert event.data == {"outcome": "none"}


async def test_it_is_read_at_that_moment_and_not_from_a_copy(desk: RealDesk) -> None:
    case = await desk.case(phone=PHONE)
    desk.shop.faults(always(Fault.ERROR_BEFORE, Operation.LIST_NDR))
    assert code(await case.browser.post(f"{case.path}/number")) == (503, "courier_busy")
    # They have not seen it, so the timeline does not say that they have.
    assert "number_viewed" not in await case.kinds()


async def test_only_for_the_one_who_has_taken_over(desk: RealDesk) -> None:
    case = await desk.case(held=False, phone=PHONE)
    assert code(await case.browser.post(f"{case.path}/number")) == (409, "not_yours")
    await case.take_over()
    other = Case(desk.shop, case.awb, case.chat, case.path, await desk.team.browser())
    assert code(await other.browser.post(f"{case.path}/number")) == (409, "somebody_else")
    await desk.shop.chat(case.chat, "STOP")
    assert code(await case.browser.post(f"{case.path}/number")) == (409, "opted_out")
    assert "number_viewed" not in await case.kinds()
