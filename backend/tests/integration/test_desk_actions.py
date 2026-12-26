"""A person of the team acts for the customer: book, correct, pay online, return, stop.

The clock says Monday 21 December 2026, ten in the morning in India, unless a test moves it.
"""

import asyncio
import csv
import io
import uuid
from collections.abc import AsyncIterator
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.desk_support import DESK, browser_of, code
from integration.engine_support import NEW_ADDRESS, TOMORROW, said
from integration.outbox_support import always
from integration.real_desk import Case, RealDesk, open_real_desk
from secondknock.contracts import Language
from secondknock.conversation import staff
from secondknock.conversation.engine import Engine
from secondknock.db.models import (
    Channel,
    ConfirmedDecision,
    NdrSource,
    OptOut,
    OutboxWrite,
    Role,
)
from tms_simulator.courier import WRITES, Refused
from tms_simulator.faults import Fault, Operation

WEDNESDAY = {"date": "2026-12-23", "slot": "morning"}
BOOKED_WEDNESDAY = said(("done_reattempt", WEDNESDAY))
RETURN = {"reason": "Customer does not want the parcel"}
WHOLE_ADDRESS = "Flat 12, Example Heights, MG Road, City Mall, 400021"


@pytest.fixture
async def desk(engine: AsyncEngine, database_url: str) -> AsyncIterator[RealDesk]:
    async with open_real_desk(engine, database_url) as desk:
        yield desk


# --- what works --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("op", "details", "sent", "told"),
    [
        ("reattempt", WEDNESDAY, WEDNESDAY, BOOKED_WEDNESDAY),
        # The afternoon begins at twelve, so at ten it can still be booked.
        (
            "reattempt",
            {"date": "2026-12-21", "slot": "afternoon"},
            {"date": "2026-12-21", "slot": "afternoon"},
            said(("done_reattempt", {"date": "2026-12-21", "slot": "afternoon"})),
        ),
        ("address", NEW_ADDRESS, NEW_ADDRESS, said(("done_address", {"address": WHOLE_ADDRESS}))),
        ("payment-mode", {}, {"mode": "prepaid"}, said("done_prepaid")),
        ("rto", {}, RETURN, said("done_return")),
    ],
)
async def test_each_action_reaches_the_courier_once_and_the_customer_reads_what_is_done(
    desk: RealDesk, op: str, details: dict[str, str], sent: dict[str, str], told: str
) -> None:
    case = await desk.case()
    answer = await case.act(op, **details)
    assert answer.status_code == 200, answer.text
    assert case.done == [(op, sent)]
    # One message with the new fact, although a person holds the conversation.
    assert await case.bot_texts() == [told]
    assert answer.json()["holder"] == "human"
    # Nothing is left for the worker.
    await desk.shop.worker(passes=2)
    assert case.done == [(op, sent)]
    assert await case.bot_texts() == [told]


async def test_the_receipt_and_the_timeline_say_that_a_person_decided_it(desk: RealDesk) -> None:
    case = await desk.case()
    answer = await case.act("reattempt", **WEDNESDAY, basis="our_mistake")
    detail = answer.json()
    [receipt] = detail["receipts"]
    login = detail["held_by"]["login"]
    assert receipt["staff"].pop("at")
    assert receipt["staff"] == {"login": login, "basis": "our_mistake"}
    # Never something that looks like a yes of the customer.
    assert receipt["customer_words"] is None
    assert receipt["customer_confirmed_at"] is None
    assert receipt["understood_by"] == "person"
    # The same proof as for the bot: the courier's own record, read after the write.
    assert receipt["state"] == "settled"
    assert receipt["courier_confirmed_at"]
    assert receipt["idempotency_key"]
    [event] = [e for e in detail["timeline"] if e["kind"] == "person_acted"]
    assert (event["actor"], event["data"]) == (
        "human",
        {"op": "reattempt", "basis": "our_mistake"},
    )
    [saved] = [e for e in await desk.shop.events(case.chat) if e.kind == "person_acted"]
    row = await desk.shop.row(case.chat)
    assert saved.user_id == row.held_by


async def test_a_wrong_booking_is_changed_to_the_right_day(desk: RealDesk) -> None:
    """The case of the runbook: the bot has booked Tuesday, and the customer meant Wednesday."""
    case = await desk.case(held=False)
    await desk.shop.chat(case.chat, "tomorrow evening")
    await desk.shop.chat(case.chat, "yes")
    await case.take_over()
    answer = await case.act("reattempt", **WEDNESDAY, basis="our_mistake")
    assert answer.status_code == 200
    assert case.done == [("reattempt", TOMORROW), ("reattempt", WEDNESDAY)]
    shipment = answer.json()["shipment"]
    assert (shipment["next_attempt_date"], shipment["next_attempt_slot"]) == (
        "2026-12-23",
        "morning",
    )
    assert (await case.bot_texts())[-1] == BOOKED_WEDNESDAY
    # It was our mistake, so it does not use up one of the customer's own changes.
    assert (await desk.shop.row(case.chat)).reschedules == 0
    await case.give_back()
    assert (await desk.shop.row(case.chat)).lifecycle == "done"
    # An answer always brings the news along that came since their last message.
    assert await desk.shop.chat(case.chat, "when does it come?") == [
        BOOKED_WEDNESDAY,
        said(("already_booked", WEDNESDAY)),
    ]


async def test_the_customer_reads_it_in_their_own_language(desk: RealDesk) -> None:
    case = await desk.case(held=False, language="hi")
    await desk.shop.chat(case.chat, "कल शाम")
    await case.take_over()
    await case.act("payment-mode")
    assert (await case.bot_texts())[-1] == said("done_prepaid", language=Language.HI)


async def test_after_a_new_address_the_bot_goes_on_and_asks_for_a_day(desk: RealDesk) -> None:
    case = await desk.case()
    await case.act("address", **NEW_ADDRESS)
    await case.give_back()
    assert (await case.bot_texts())[1:] == [said("ask_day_slot")]


async def test_a_brand_that_forbids_an_action_forbids_it_to_the_bot_only(desk: RealDesk) -> None:
    """What the bot may not do comes to the desk, so the desk must be able to do it."""
    admin = await desk.team.browser(Role.ADMIN)
    settings = {
        "tone": "neutral",
        "allowed_ops": ["address"],
        "languages": ["en"],
        "max_reschedules": 2,
        "max_pincode_failures": 3,
    }
    await admin.put(f"{DESK}/brands/{desk.team.brand_id}", json=settings)
    case = await desk.case()
    assert (await case.act("rto", basis="brand_decided")).status_code == 200
    # The courier gets the true reason, and nobody typed it.
    assert case.done == [("rto", {"reason": "The seller asked for the parcel back"})]


# --- STOP --------------------------------------------------------------------------------


async def test_a_stop_by_phone_is_written_down_and_the_customer_hears_nothing(
    desk: RealDesk,
) -> None:
    case = await desk.case()
    answer = await case.act("opt-out")
    assert answer.status_code == 200, answer.text
    assert case.done == [("opt-out", {})]
    assert await case.bot_texts() == []
    assert answer.json()["lifecycle"] == "opted_out"
    [event] = [e for e in await desk.shop.events(case.chat) if e.kind == "opted_out"]
    # The timeline must not say that the customer wrote STOP here.
    assert (event.actor, event.user_id) == ("human", (await desk.shop.row(case.chat)).held_by)
    message = {"text": "Hello", "client_message_id": str(uuid.uuid4())}
    refused = await case.browser.post(f"{case.path}/messages", json=message)
    assert code(refused) == (409, "opted_out")
    assert await desk.shop.chat(case.chat, "hello?") == []
    assert await desk.shop.count(OptOut, OptOut.conversation_id == case.chat) == 1


async def test_a_stop_counts_at_once_although_the_courier_is_down(desk: RealDesk) -> None:
    case = await desk.case(held=False)
    await desk.shop.chat(case.chat, "tomorrow evening")
    desk.shop.faults(always(Fault.ERROR_BEFORE, Operation.REATTEMPT, Operation.OPT_OUT))
    await desk.shop.chat(case.chat, "yes")
    await case.take_over()
    texts = await case.bot_texts()
    # A booking is still open, and any other action has to wait for it.
    assert code(await case.act("rto")) == (409, "still_writing")
    assert (await case.act("opt-out")).json()["lifecycle"] == "opted_out"
    desk.shop.faults()
    await desk.shop.worker(passes=3)
    assert case.done == [("reattempt", TOMORROW), ("opt-out", {})]
    assert await case.bot_texts() == texts


@pytest.mark.parametrize("op", ["reattempt", "rto", "payment-mode", "address", "opt-out"])
async def test_after_a_stop_nothing_can_be_arranged(desk: RealDesk, op: str) -> None:
    case = await desk.case()
    # The customer writes it while the person is choosing.
    await desk.shop.chat(case.chat, "STOP")
    details = {"reattempt": WEDNESDAY, "address": NEW_ADDRESS}.get(op, {})
    assert code(await case.act(op, **details)) == (409, "opted_out")
    assert case.done == [("opt-out", {})]


# --- what is refused ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("details", "refusal"),
    [
        ({"date": "2026-12-20", "slot": "evening"}, "day_past"),
        # It is ten o'clock, and the morning has begun at nine.
        ({"date": "2026-12-21", "slot": "morning"}, "slot_begun"),
        ({"date": "2026-12-25", "slot": "morning"}, "day_too_far"),
        ({"date": "2026-12-23"}, "incomplete"),
        ({"slot": "morning"}, "incomplete"),
        ({"date": "2026-12-23", "slot": "night"}, "invalid_request"),
        ({"date": "2026-12-23", "slot": "morning", "basis": "because"}, "invalid_request"),
    ],
)
async def test_a_day_that_cannot_be_booked(
    desk: RealDesk, details: dict[str, str], refusal: str
) -> None:
    case = await desk.case()
    assert code(await case.act("reattempt", **details)) == (422, refusal)
    await nothing_happened(case)


async def test_no_booking_on_a_sunday(desk: RealDesk) -> None:
    assert desk.shop.time
    desk.shop.time.clock.advance(4 * 24 * 3600)  # Friday
    case = await desk.case()
    sunday = {"date": "2026-12-27", "slot": "morning"}
    assert code(await case.act("reattempt", **sunday)) == (422, "day_closed")
    await nothing_happened(case)
    days = (await case.browser.get(f"{case.path}/choices")).json()["days"]
    assert [(day["date"], day["slots"]) for day in days] == [
        ("2026-12-25", ["afternoon", "evening"]),
        ("2026-12-26", ["morning", "afternoon", "evening"]),
        ("2026-12-27", []),
        ("2026-12-28", ["morning", "afternoon", "evening"]),
    ]


@pytest.mark.parametrize(
    ("changed", "refusal"),
    [
        ({"pincode": "110099"}, "pincode_not_served"),
        ({"pincode": "40002"}, "bad_pincode"),
        ({"pincode": "४०००२१"}, "bad_pincode"),
        ({"line1": "B-1"}, "bad_address"),
        ({"line1": "   "}, "bad_address"),
        ({"pincode": None}, "incomplete"),
        ({"line1": None}, "incomplete"),
    ],
)
async def test_an_address_that_the_courier_would_not_take(
    desk: RealDesk, changed: dict[str, Any], refusal: str
) -> None:
    case = await desk.case()
    assert code(await case.act("address", **NEW_ADDRESS | changed)) == (422, refusal)
    await nothing_happened(case)


async def test_only_who_has_taken_over_can_act(desk: RealDesk) -> None:
    case = await desk.case(held=False)
    assert code(await case.act("rto")) == (409, "not_yours")
    await case.take_over()
    other = Case(desk.shop, case.awb, case.chat, case.path, await desk.team.browser(Role.ADMIN))
    assert code(await other.act("rto")) == (409, "somebody_else")
    await nothing_happened(case)


async def test_who_has_not_seen_the_last_message_cannot_act(desk: RealDesk) -> None:
    case = await desk.case()
    seen = (await case.detail())["version"]
    await desk.shop.chat(case.chat, "no wait, Thursday is better")
    assert code(await case.act("reattempt", **WEDNESDAY, version=seen)) == (409, "changed")
    await nothing_happened(case)


async def test_a_replaced_conversation_can_do_nothing(desk: RealDesk) -> None:
    case = await desk.case()
    client = await desk.shop.engine.couriers.client_for(desk.team.tenant_id)
    assert client
    event = (await client.get_ndr(case.awb)).model_copy(update={"ndr_id": "NDRSIM2"})
    await desk.shop.engine.start(
        desk.team.tenant_id, event, channel=Channel.WEB_CHAT, source=NdrSource.POLL
    )
    assert code(await case.act("reattempt", **WEDNESDAY)) == (409, "replaced")
    await nothing_happened(case)


async def test_nothing_is_done_twice_or_after_a_return(desk: RealDesk) -> None:
    case = await desk.case()
    for op, details in (
        ("reattempt", WEDNESDAY),
        ("payment-mode", {}),
        ("address", NEW_ADDRESS),
        ("rto", {}),
    ):
        assert (await case.act(op, **details)).status_code == 200
        assert code(await case.act(op, **details)) == (409, "already_done"), op
    assert code(await case.act("reattempt", **TOMORROW)) == (409, "returning")
    assert [op for op, _ in case.done] == ["reattempt", "payment-mode", "address", "rto"]


async def test_the_address_that_the_courier_has_is_not_sent_again(desk: RealDesk) -> None:
    case = await desk.case()
    address = (await case.browser.get(f"{case.path}/choices")).json()["address"]
    assert address == {"line1": "Flat 1, Example Street", "landmark": None, "pincode": "560038"}
    assert code(await case.act("address", **address)) == (409, "already_done")
    await nothing_happened(case)


async def nothing_happened(case: Case) -> None:
    assert case.done == []
    assert await case.bot_texts() == []
    assert "person_acted" not in await case.kinds()
    mine = OutboxWrite.conversation_id == case.chat
    assert await case.shop.count(OutboxWrite, mine) == 0


# --- pressed twice -----------------------------------------------------------------------


async def test_a_double_click_is_one_action(desk: RealDesk) -> None:
    case = await desk.case()
    version = (await case.detail())["version"]
    press = {"version": version, "action_id": str(uuid.uuid4())}
    answers = await asyncio.gather(*(case.act("reattempt", **WEDNESDAY, **press) for _ in range(5)))
    assert [answer.status_code for answer in answers] == [200] * 5
    # Once more, long after: a browser that never got the answer.
    assert (await case.act("reattempt", **WEDNESDAY, **press)).status_code == 200
    assert case.done == [("reattempt", WEDNESDAY)]
    assert await case.bot_texts() == [BOOKED_WEDNESDAY]
    mine = ConfirmedDecision.conversation_id == case.chat
    assert await desk.shop.count(ConfirmedDecision, mine) == 1


async def test_a_click_that_is_saved_while_we_check_its_twin_is_no_conflict(
    desk: RealDesk, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The twin was told "still writing" about its own booking, once in many runs."""
    case = await desk.case()
    press = {"version": (await case.detail())["version"], "action_id": str(uuid.uuid4())}
    saved, may_send = asyncio.Event(), asyncio.Event()
    twins: list[asyncio.Task[Any]] = []
    check, finish = staff.check, Engine._finish_writes

    async def check_after_the_twin(*given: Any) -> Any:
        if twins:
            return await check(*given)
        twins.append(asyncio.create_task(case.act("reattempt", **WEDNESDAY, **press)))
        await saved.wait()
        try:
            return await check(*given)
        finally:
            may_send.set()

    async def finish_when_allowed(*given: Any) -> Any:
        saved.set()
        await may_send.wait()
        return await finish(*given)

    monkeypatch.setattr(staff, "check", check_after_the_twin)
    monkeypatch.setattr(Engine, "_finish_writes", finish_when_allowed)
    answers = [await case.act("reattempt", **WEDNESDAY, **press), await twins[0]]
    assert [answer.status_code for answer in answers] == [200, 200]
    assert case.done == [("reattempt", WEDNESDAY)]
    assert await case.bot_texts() == [BOOKED_WEDNESDAY]


async def test_two_open_tabs_make_one_booking(desk: RealDesk) -> None:
    case = await desk.case()
    version = (await case.detail())["version"]
    answers = await asyncio.gather(
        case.act("reattempt", **WEDNESDAY, version=version),
        case.act("reattempt", **TOMORROW, version=version),
    )
    assert sorted(answer.status_code for answer in answers) == [200, 409]
    [refused] = [answer for answer in answers if answer.status_code == 409]
    assert code(refused)[1] in ("changed", "still_writing")
    assert len(case.done) == 1
    assert len(await case.bot_texts()) == 1


async def test_two_people_and_only_one_of_them_holds_it(desk: RealDesk) -> None:
    case = await desk.case(held=False)
    version = (await case.detail())["version"]
    other = Case(desk.shop, case.awb, case.chat, case.path, await desk.team.browser())
    taken = await asyncio.gather(
        case.press("takeover", version=version), other.press("takeover", version=version)
    )
    assert sorted(answer.status_code for answer in taken) == [200, 409]
    acted = await asyncio.gather(
        case.act("reattempt", **WEDNESDAY), other.act("reattempt", **TOMORROW)
    )
    assert sorted(answer.status_code for answer in acted) == [200, 409]
    assert len(case.done) == 1


# --- the courier fails -------------------------------------------------------------------


@pytest.mark.parametrize("fault", [Fault.LOST_RESPONSE, Fault.ERROR_AFTER, Fault.MALFORMED])
async def test_a_lost_answer_is_proved_from_the_courier_s_record(
    desk: RealDesk, fault: Fault
) -> None:
    case = await desk.case()
    desk.shop.faults(always(fault, Operation.REATTEMPT))
    answer = await case.act("reattempt", **WEDNESDAY)
    [receipt] = answer.json()["receipts"]
    assert receipt["state"] == "settled"
    assert case.done == [("reattempt", WEDNESDAY)]
    assert await case.bot_texts() == [BOOKED_WEDNESDAY]


async def test_a_courier_that_is_down_gets_it_later_and_nobody_says_booked_before(
    desk: RealDesk,
) -> None:
    case = await desk.case()
    desk.shop.faults(always(Fault.ERROR_BEFORE))
    answer = await case.act("reattempt", **WEDNESDAY)
    assert answer.status_code == 200
    [receipt] = answer.json()["receipts"]
    assert receipt["state"] == "unknown"
    assert receipt["courier_confirmed_at"] is None
    assert await case.bot_texts() == []
    assert code(await case.act("rto")) == (409, "still_writing")
    # The person need not wait for it.
    await case.give_back()
    assert await case.bot_texts() == []
    desk.shop.faults()
    await desk.shop.worker(passes=2)
    assert case.done == [("reattempt", WEDNESDAY)]
    assert await case.bot_texts() == [BOOKED_WEDNESDAY]
    assert (await desk.shop.row(case.chat)).lifecycle == "done"


async def test_a_pincode_that_nobody_can_check_now(desk: RealDesk) -> None:
    case = await desk.case()
    desk.shop.faults(always(Fault.ERROR_BEFORE, Operation.PINCODE))
    assert code(await case.act("address", **NEW_ADDRESS)) == (503, "courier_busy")
    await nothing_happened(case)


@pytest.mark.parametrize("given_back", [False, True])
async def test_when_the_courier_refuses_the_person_sees_it_and_the_customer_is_not_asked(
    desk: RealDesk, monkeypatch: pytest.MonkeyPatch, given_back: bool
) -> None:
    """A holiday that our calendar does not know."""

    def refuse(*_: object) -> tuple[str, str]:
        raise Refused(422, "BAD_DATE", "holiday")

    case = await desk.case()
    monkeypatch.setitem(WRITES, Operation.REATTEMPT, refuse)
    if given_back:
        desk.shop.faults(always(Fault.ERROR_BEFORE))
    answer = await case.act("reattempt", **WEDNESDAY)
    if given_back:
        await case.give_back()
        desk.shop.faults()
        await desk.shop.worker(passes=2)
    detail = await case.detail()
    [receipt] = detail["receipts"]
    assert (receipt["state"], receipt["error_code"]) == ("rejected", "BAD_DATE")
    assert await case.bot_texts() == []
    # Somebody has to know. The person who did it does already.
    assert detail["handover_reason"] == ("courier_refused" if given_back else None)
    if not given_back:
        assert answer.json()["receipts"] == detail["receipts"]
        monkeypatch.undo()
        assert (await case.act("reattempt", **WEDNESDAY)).status_code == 200
        assert case.done == [("reattempt", WEDNESDAY)]


async def test_after_giving_back_the_customer_can_still_change_it(desk: RealDesk) -> None:
    """The booking of the person is still on its way when the customer writes."""
    case = await desk.case()
    desk.shop.faults(always(Fault.ERROR_BEFORE))
    await case.act("reattempt", **WEDNESDAY)
    await case.give_back()
    desk.shop.faults()
    [answer] = await desk.shop.chat(case.chat, "tomorrow evening please")
    assert answer.endswith(said(("detail_reattempt", TOMORROW), "confirm"))
    await desk.shop.chat(case.chat, "yes")
    assert case.done[-1] == ("reattempt", TOMORROW)
    await desk.shop.worker(passes=2)
    assert case.done[-1] == ("reattempt", TOMORROW)


# --- who may see and do what -------------------------------------------------------------


async def test_a_guest_can_do_none_of_it(desk: RealDesk) -> None:
    case = await desk.case()
    guest = await browser_of(desk.team.site, await desk.team.user(Role.VIEWER))
    body = {"action_id": str(uuid.uuid4()), "version": 1, "op": "rto", "basis": "our_mistake"}
    for button in ("actions", "number"):
        assert code(await guest.post(f"{case.path}/{button}", json=body)) == (403, "not_allowed")
    assert code(await guest.get(f"{case.path}/choices")) == (403, "not_allowed")
    await case.act("reattempt", **WEDNESDAY)
    [receipt] = (await guest.get(case.path)).json()["receipts"]
    # They see that a person did it, and not who.
    assert receipt["staff"]["login"].endswith("•••")


async def test_the_export_tells_a_person_from_a_customer(desk: RealDesk) -> None:
    case = await desk.case(held=False)
    await desk.shop.chat(case.chat, "tomorrow evening")
    await desk.shop.chat(case.chat, "yes")
    await case.take_over()
    await case.act("reattempt", **WEDNESDAY, basis="asked_in_chat")
    period = {"from": "2026-12-01", "to": "2027-11-30"}
    answer = await case.browser.get(f"{DESK}/export.csv", params=period)
    customer, person = csv.DictReader(io.StringIO(answer.text.removeprefix("\ufeff")))
    assert customer["customer_confirmed_at"]
    assert (customer["staff_basis"], customer["staff_decided_at"]) == ("", "")
    assert person["customer_confirmed_at"] == ""
    assert (person["understood_by"], person["staff_basis"]) == ("person", "asked_in_chat")
    assert person["staff_decided_at"]
