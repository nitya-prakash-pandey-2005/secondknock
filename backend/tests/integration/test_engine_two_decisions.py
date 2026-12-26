"""A second wish while the first has no result yet, and promises that somebody must keep.

`shop.done` is the courier's own record. Faults stay on until the customer has said everything,
so both decisions wait in the queue together.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from functools import partial

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    ADDRESS_TEXT,
    BOOK_TOMORROW,
    BOOKED,
    NEW_ADDRESS,
    RECEIVED,
    TOMORROW,
    Shop,
    open_shop,
    said,
)
from integration.outbox_support import always
from secondknock.db.engine import session_factory
from secondknock.db.models import Brand, Channel, Conversation, NdrSource, OutboxWrite, Shipment
from secondknock.tms.models import NdrEvent
from tms_simulator.faults import Fault, FaultPlan, FaultRule, Operation

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
MORNING = {"date": "2026-12-22", "slot": "morning"}
ASK_TOMORROW = said(("detail_reattempt", TOMORROW), "confirm")
ASK_MORNING = said(("detail_reattempt", MORNING), "confirm")
HANDOVER = said("handover")
NOT_BOOKED = said("answer_not_booked")
UNSERVED_ADDRESS = ADDRESS_TEXT.replace("400021", "999999")
NO_PINCODE_CHECK = always(Fault.ERROR_BEFORE, Operation.PINCODE)


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url)


@pytest.fixture
async def shop(shops: OpenShop) -> AsyncIterator[Shop]:
    async with shops() as shop:
        yield shop


# --- a booking builds on the address before it ---------------------------------------------


async def address_then_day(shop: Shop, address: str, fault: Fault) -> str:
    """Both agreed, and the courier has confirmed neither."""
    shop.faults(NO_PINCODE_CHECK)
    conversation = await shop.start()
    await shop.say(conversation, address)
    shop.faults(always(fault))
    assert await shop.say(conversation, "yes") == [RECEIVED]
    [asked] = await shop.say(conversation, "tomorrow evening")
    assert asked == ASK_TOMORROW
    assert await shop.say(conversation, "yes") == [RECEIVED]
    assert await shop.count_open(conversation) == 2
    return conversation


async def test_no_van_goes_to_an_address_that_was_refused(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await address_then_day(shop, UNSERVED_ADDRESS, Fault.RATE_LIMIT)
        shop.faults()
        await shop.worker(passes=3)
        assert shop.done == []
        assert (await shop.bot_texts(conversation))[-2:] == [HANDOVER, NOT_BOOKED]
        row = await shop.row(conversation)
        assert (row.lifecycle, row.handover_reason) == ("handed_over", "courier_refused")
        assert (row.facts["on_date"], row.pending) == (None, None)


async def test_a_good_address_and_the_day_after_it_are_both_written(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await address_then_day(shop, ADDRESS_TEXT, Fault.RATE_LIMIT)
        shop.faults()
        await shop.worker(passes=3)
        assert shop.done == [("address", NEW_ADDRESS), BOOK_TOMORROW]
        assert (await shop.bot_texts(conversation))[-1] == BOOKED


async def test_no_van_goes_out_while_nobody_knows_the_address(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await address_then_day(shop, ADDRESS_TEXT, Fault.ERROR_BEFORE)
        shop.faults(always(Fault.ERROR_BEFORE, Operation.ADDRESS))
        await shop.worker(passes=16)
        assert shop.done == []
        texts = await shop.bot_texts(conversation)
        assert texts[-2:] == [said("courier_unclear"), NOT_BOOKED]
        assert (await shop.row(conversation)).handover_reason == "courier_unclear"


async def test_the_day_is_forgotten_when_they_have_moved_on_since(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await address_then_day(shop, UNSERVED_ADDRESS, Fault.RATE_LIMIT)
        await shop.say(conversation, "I will pay online")
        shop.faults()
        await shop.worker(passes=3)
        assert shop.done == []
        row = await shop.row(conversation)
        assert (row.lifecycle, row.facts["on_date"], row.facts["slot"]) == (
            "handed_over",
            None,
            None,
        )


async def test_a_corrected_address_keeps_its_own_day(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        shop.faults(NO_PINCODE_CHECK)
        conversation = await shop.start()
        await shop.say(conversation, UNSERVED_ADDRESS)
        shop.faults(always(Fault.LOST_RESPONSE))
        await shop.say(conversation, "yes")
        await shop.say(conversation, f"wrong address, it is {ADDRESS_TEXT}")
        await shop.say(conversation, "tomorrow evening")
        await shop.say(conversation, "yes")
        shop.faults()
        await shop.worker(passes=4)
        assert shop.done == [("address", NEW_ADDRESS), BOOK_TOMORROW]


# --- back to what was done after all --------------------------------------------------------


@pytest.mark.parametrize("change", ["make it the morning", "don't book it"])
async def test_the_same_day_again_is_not_booked_twice(shop: Shop, change: str) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.LOST_RESPONSE))
    await shop.say(conversation, "yes")
    await shop.say(conversation, change)
    assert (await shop.say(conversation, "ok, tomorrow evening"))[-1] == ASK_TOMORROW
    await shop.say(conversation, "yes")
    shop.faults()
    await shop.worker(passes=3)
    assert shop.done == [BOOK_TOMORROW]
    assert (await shop.bot_texts(conversation)).count(BOOKED) == 1
    row = await shop.row(conversation)
    assert (row.lifecycle, row.facts["slot"], row.reschedules) == ("done", "evening", 0)
    mine = OutboxWrite.conversation_id == conversation
    assert await shop.count(OutboxWrite, mine, OutboxWrite.state == "settled") == 2


async def test_the_same_day_is_written_if_the_courier_no_longer_shows_it(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.LOST_RESPONSE))
    await shop.say(conversation, "yes")
    await shop.say(conversation, "make it the morning")
    await shop.say(conversation, "no, tomorrow evening")
    await shop.say(conversation, "yes")
    # We learn that the first one was done. Before the second goes out, somebody at the courier
    # changes the booking.
    reads = 0

    def change(method: str, body: dict[str, object]) -> dict[str, object]:
        nonlocal reads
        if method == "GET" and "next_attempt" in body:
            reads += 1
            if reads == 2:
                return body | {"next_attempt": {"date": "2026-12-23", "slot": "morning"}}
        return body

    shop.faults()
    shop.road.change = change
    await shop.worker(passes=3)
    assert shop.done == [BOOK_TOMORROW, BOOK_TOMORROW]


# --- nothing is claimed before the result ---------------------------------------------------


async def test_online_payment_is_not_claimed_before_the_courier_has_it(shops: OpenShop) -> None:
    async with shops(reason_code="COD_NOT_READY") as shop:
        conversation = await shop.start()
        await shop.say(conversation, "I will pay online")
        shop.faults(always(Fault.RATE_LIMIT))
        assert await shop.say(conversation, "yes") == [RECEIVED]
        await shop.say(conversation, "tomorrow evening")
        for asks in ("How much do I have to pay?", "where is the link"):
            [answer] = await shop.say(conversation, asks)
            assert answer == f"{RECEIVED}\n{ASK_TOMORROW}"
        shop.faults()
        await shop.worker(passes=2)
        answers = await shop.say(conversation, "How much do I have to pay?")
        assert answers[-1].startswith(said("answer_amount_online"))
        [answer] = await shop.say(conversation, "where is the link")
        assert answer.startswith(said("done_prepaid"))
        assert [op for op, _ in shop.done] == ["payment-mode"]


async def test_no_booking_is_denied_while_one_is_in_doubt(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.LOST_RESPONSE))
    await shop.say(conversation, "yes")
    assert await shop.say(conversation, "make it the morning") == [ASK_MORNING]
    await shop.say(conversation, "no")
    answers = await shop.say(conversation, "is it booked?")
    assert await shop.count_open(conversation) == 1
    assert shop.done == [BOOK_TOMORROW]
    assert not any(NOT_BOOKED in text for text in answers)
    assert RECEIVED in answers[0]


# --- a person was asked for -------------------------------------------------------------------


async def test_silence_does_not_hide_that_they_asked_for_a_person(shop: Shop) -> None:
    chat = await shop.open_chat(await shop.our_tenant())
    assert await shop.chat(chat, "talk to agent") == [HANDOVER]
    assert await shop.chat(chat, "tomorrow evening") == [ASK_TOMORROW]
    assert await shop.engine.remind(chat, (await shop.row(chat)).version)
    assert await shop.engine.hand_over(chat, (await shop.row(chat)).version)
    assert (await shop.row(chat)).handover_reason == "asked_for_human"
    assert (await shop.events(chat))[-1].data == {"reason": "no_reply"}
    await shop.chat(chat, "tomorrow evening")
    assert await shop.chat(chat, "yes") == [BOOKED]
    row = await shop.row(chat)
    assert (row.lifecycle, row.handover_reason) == ("done", "asked_for_human")


# --- "we will confirm it here" ----------------------------------------------------------------


async def held_while_writing(shop: Shop, fault: Fault) -> tuple[str, uuid.UUID]:
    """The write ends while a person holds the chat, and the person says nothing."""
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    await shop.chat(chat, "tomorrow evening")
    shop.faults(always(fault))
    assert await shop.chat(chat, "yes") == [RECEIVED]
    assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    return chat, user


async def give_back(shop: Shop, chat: str, user: uuid.UUID) -> list[str]:
    before = await shop.bot_texts(chat)
    assert await shop.engine.give_back(chat, user, (await shop.row(chat)).version)
    return (await shop.bot_texts(chat))[len(before) :]


async def test_a_result_that_came_during_a_takeover_is_told_after_it(shop: Shop) -> None:
    held = await held_while_writing(shop, Fault.RATE_LIMIT)
    shop.faults()
    await shop.worker(passes=2)
    assert await give_back(shop, *held) == [said(("already_booked", TOMORROW))]


async def test_a_refusal_during_a_takeover_is_told_after_it(shop: Shop) -> None:
    assert shop.time
    held = await held_while_writing(shop, Fault.RATE_LIMIT)
    shop.time.clock.advance(5 * 86_400)
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == []
    assert await give_back(shop, *held) == [said("answer_not_booked", "ask_day_slot")]


async def test_we_do_not_guess_after_an_unclear_answer(shop: Shop) -> None:
    held = await held_while_writing(shop, Fault.LOST_RESPONSE)
    await shop.worker(passes=15)
    assert await give_back(shop, *held) == [said("ask_day_slot")]


async def test_an_address_that_was_written_is_known_when_the_day_is_unclear(
    shops: OpenShop,
) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await shop.start()
        await shop.say(conversation, ADDRESS_TEXT + ", tomorrow evening")
        shop.faults(
            FaultPlan(
                script=[
                    FaultRule(Fault.LOST_RESPONSE, Operation.REATTEMPT),
                    FaultRule(Fault.ERROR_BEFORE, Operation.SHIPMENT),
                ]
            )
        )
        await shop.say(conversation, "yes")
        await shop.worker(passes=15)
        row = await shop.row(conversation)
        assert row.handover_reason == "courier_unclear"
        assert (row.facts["pincode"], row.facts["on_date"]) == (NEW_ADDRESS["pincode"], None)


# --- a new start --------------------------------------------------------------------------------


async def test_a_start_never_builds_on_a_shipment_that_was_booked_meanwhile(
    shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    client = await shop.engine.couriers.client_for((await shop.row(conversation)).tenant_id)
    assert client
    read, is_first = type(client).get_shipment, True

    async def slow_read(self: object, *args: object, **options: object) -> object:
        """The answer is on its way to us while the customer says yes in the old conversation."""
        nonlocal is_first
        state = await read(self, *args, **options)  # type: ignore[arg-type]
        if is_first:
            is_first = False
            assert await asyncio.create_task(shop.say(conversation, "yes")) == [BOOKED]
        return state

    monkeypatch.setattr(type(client), "get_shipment", slow_read)
    second = await shop.start()
    assert second != conversation
    assert shop.done == [BOOK_TOMORROW]
    copy = await shop.shipment(second)
    assert (copy.status, copy.next_attempt_slot) == ("REATTEMPT_SCHEDULED", "evening")


@pytest.mark.parametrize("late", ["the first again", "one we never saw", "without a time"])
async def test_late_news_never_closes_the_conversation_about_a_newer_attempt(
    shop: Shop, late: str
) -> None:
    tenant = await shop.our_tenant()
    client = await shop.engine.couriers.client_for(tenant)
    assert client
    first = await client.get_ndr(shop.awb)
    assert first.attempted_at

    async def start(event: NdrEvent) -> str:
        started = await shop.engine.start(
            tenant, event, channel=Channel.WEB_CHAT, source=NdrSource.POLL
        )
        return started.conversation_id

    old = await start(first)
    after = first.attempted_at + timedelta(hours=5)
    new = await start(first.model_copy(update={"ndr_id": "NDR-NEW", "attempted_at": after}))
    assert new != old

    news = {
        "the first again": first,
        "one we never saw": first.model_copy(update={"ndr_id": "NDR-BETWEEN"}),
        "without a time": first.model_copy(update={"attempted_at": None}),
    }
    assert await start(news[late]) == (old if late == "without a time" else new)
    assert (await shop.row(new)).closed_at is None
    assert await shop.count(Conversation, Conversation.tenant_id == tenant) == 2


@pytest.mark.parametrize(
    ("brands", "expected"),
    [
        (["Our Shop"], "Our Shop"),
        (["Our Shop", "Test Brand"], "Test Brand"),
        (["Our Shop", "Second Shop"], None),
        ([], None),
    ],
)
async def test_the_rules_of_the_only_brand_count_whatever_the_courier_calls_it(
    shop: Shop, brands: list[str], expected: str | None
) -> None:
    tenant = await shop.our_tenant()
    async with session_factory(shop.db).begin() as session:
        for name in brands:
            brand = Brand(tenant_id=tenant, name=name, tone="warm", allowed_ops=["reattempt"])
            brand.languages, brand.max_reschedules, brand.max_pincode_failures = ["en"], 2, 3
            session.add(brand)
    shipment: Shipment = await shop.shipment(await shop.open_chat(tenant))
    async with session_factory(shop.db)() as session:
        found = await session.get(Brand, shipment.brand_id) if shipment.brand_id else None
    assert (found.name if found else None) == expected
