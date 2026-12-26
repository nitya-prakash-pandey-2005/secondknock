"""The customer takes a yes back, or replaces it, before the courier has confirmed it.

What was surely never sent must not be done. What may have been sent is found out, and then the
customer hears the truth. `shop.done` is the courier's own record.
"""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from functools import partial

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    ADDRESS_TEXT,
    BOOK_TOMORROW,
    BOOKED,
    NEW_ADDRESS,
    RECEIVED,
    STOPPED,
    TOMORROW,
    Shop,
    open_shop,
    said,
)
from integration.outbox_support import always, failing
from secondknock.contracts import Language
from tms_simulator.faults import Fault, FaultPlan, FaultRule, Operation

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
ASK_TOMORROW = said(("detail_reattempt", TOMORROW), "confirm")
MORNING = {"date": "2026-12-22", "slot": "morning"}
ASK_MORNING = said(("detail_reattempt", MORNING), "confirm")
BOOKED_MORNING = said(("done_reattempt", MORNING))
NOT_BOOKED = said("request_stopped", "slot_later")
TOO_LATE = said(("done_reattempt", TOMORROW), "handover")


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url)


@pytest.fixture
async def shop(shops: OpenShop) -> AsyncIterator[Shop]:
    async with shops() as shop:
        yield shop


async def said_yes(shop: Shop, fault: Fault, wish: str = "tomorrow evening") -> str:
    """The courier does not confirm. After RATE_LIMIT we know that nothing has been written."""
    conversation = await shop.start()
    await shop.say(conversation, wish)
    shop.faults(always(fault))
    assert await shop.say(conversation, "yes") == [RECEIVED]
    return conversation


# --- never sent --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "words",
    [
        "no, don't come, I am travelling",
        "don't book it",
        "Do not send it!",
        "no",
        "please don't come tomorrow evening",
    ],
)
async def test_a_booking_that_was_never_sent_is_dropped(shop: Shop, words: str) -> None:
    conversation = await said_yes(shop, Fault.RATE_LIMIT)
    assert await shop.say(conversation, words) == [NOT_BOOKED]
    shop.faults()
    await shop.worker(passes=3)
    assert shop.done == []
    assert await shop.bot_texts(conversation) == [ASK_TOMORROW, RECEIVED, NOT_BOOKED]
    # And the conversation goes on as if nothing had been agreed.
    assert await shop.say(conversation, "tomorrow evening") == [ASK_TOMORROW]
    assert await shop.say(conversation, "yes") == [BOOKED]
    assert shop.done == [BOOK_TOMORROW]


async def test_the_answer_comes_in_the_language_of_the_refusal(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.RATE_LIMIT)
    stopped = said("request_stopped", "slot_later", language=Language.HINGLISH)
    assert await shop.say(conversation, "nahi, mat bhejo") == [stopped]
    assert shop.done == []


async def test_a_limit_that_is_waited_out_does_not_send_what_was_taken_back(
    shops: OpenShop,
) -> None:
    """The write has a claim and waits for the courier's limit when they change their mind."""
    async with shops(real_time=True) as shop:
        conversation = await shop.start()
        await shop.say(conversation, "tomorrow evening")
        rule = FaultRule(Fault.RATE_LIMIT, Operation.REATTEMPT, nth=1)
        shop.faults(FaultPlan(script=[rule], retry_after_seconds=2))
        yes = asyncio.create_task(shop.say(conversation, "yes"))
        while not shop.road.writes:
            await asyncio.sleep(0.02)
        await asyncio.sleep(0.2)
        assert await shop.say(conversation, "don't book it") == [NOT_BOOKED]
        assert await yes == []
        assert shop.done == []
        assert len(shop.road.writes) == 1


async def test_a_new_day_replaces_the_old_one_before_it_is_booked(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.RATE_LIMIT)
    assert await shop.say(conversation, "make it the morning") == [ASK_MORNING]
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == []
    assert await shop.say(conversation, "yes") == [BOOKED_MORNING]
    assert shop.done == [("reattempt", MORNING)]


async def test_an_agreed_return_can_be_taken_back(shops: OpenShop) -> None:
    async with shops(reason_code="CUSTOMER_REFUSED") as shop:
        conversation = await said_yes(shop, Fault.RATE_LIMIT, "cancel it, I never ordered this")
        assert await shop.say(conversation, "no") == [said("request_stopped", "ask_day_slot")]
        shop.faults()
        await shop.worker(passes=2)
        assert shop.done == []


async def test_a_day_instead_of_a_return_that_was_never_sent(shops: OpenShop) -> None:
    async with shops(reason_code="CUSTOMER_REFUSED") as shop:
        conversation = await said_yes(shop, Fault.RATE_LIMIT, "cancel it, I never ordered this")
        assert await shop.say(conversation, "bring it tomorrow evening") == [ASK_TOMORROW]
        shop.faults()
        assert await shop.say(conversation, "yes") == [BOOKED]
        assert shop.done == [BOOK_TOMORROW]


async def test_a_return_instead_of_a_booking(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.RATE_LIMIT)
    assert await shop.say(conversation, "cancel the order") == [said("detail_return", "confirm")]
    shop.faults()
    assert await shop.say(conversation, "yes") == [said("done_return")]
    assert [op for op, _ in shop.done] == ["rto"]


async def test_an_earlier_booking_still_stands(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow morning")
    assert await shop.say(conversation, "yes") == [BOOKED_MORNING]
    await shop.say(conversation, "make it the evening")
    shop.faults(always(Fault.RATE_LIMIT))
    assert await shop.say(conversation, "yes") == [RECEIVED]
    still = said("request_stopped", ("already_booked", MORNING))
    assert await shop.say(conversation, "don't book it") == [still]
    assert shop.done == [("reattempt", MORNING)]


async def test_what_was_done_before_the_no_is_not_denied(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await shop.start()
        await shop.say(conversation, ADDRESS_TEXT)
        await shop.say(conversation, "tomorrow evening")
        shop.faults(always(Fault.RATE_LIMIT, Operation.REATTEMPT))
        assert await shop.say(conversation, "yes") == [RECEIVED]
        address = ("done_address", {"address": ", ".join(NEW_ADDRESS.values())})
        assert await shop.say(conversation, "don't come") == [said(address, "slot_later")]
        shop.faults()
        await shop.worker(passes=2)
        assert shop.done == [("address", NEW_ADDRESS)]


async def test_another_address_also_holds_back_the_day(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await shop.start()
        await shop.say(conversation, ADDRESS_TEXT)
        await shop.say(conversation, "tomorrow evening")
        shop.faults(always(Fault.RATE_LIMIT, Operation.ADDRESS, Operation.REATTEMPT))
        assert await shop.say(conversation, "yes") == [RECEIVED]
        [asked] = await shop.say(conversation, ADDRESS_TEXT.replace("Flat 12", "Flat 14"))
        assert "Flat 14" in asked
        shop.faults()
        await shop.worker(passes=2)
        assert shop.done == []
        await shop.say(conversation, "yes")
        fixed = NEW_ADDRESS | {"line1": NEW_ADDRESS["line1"].replace("Flat 12", "Flat 14")}
        assert shop.done == [("address", fixed), BOOK_TOMORROW]


@pytest.mark.parametrize("words", ["ok", "don't cancel it", "thanks", "I will be at home"])
async def test_other_words_do_not_stop_a_booking(shop: Shop, words: str) -> None:
    conversation = await said_yes(shop, Fault.RATE_LIMIT)
    assert await shop.say(conversation, words) == [RECEIVED]
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == [BOOK_TOMORROW]


async def test_no_and_stop_in_one_message_ends_both(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.RATE_LIMIT)
    assert await shop.say(conversation, "no. STOP") == [STOPPED]
    shop.faults()
    await shop.worker(passes=3)
    assert shop.done == [("opt-out", {})]
    assert await shop.bot_texts(conversation) == [ASK_TOMORROW, RECEIVED, STOPPED]


async def test_a_refusal_after_the_stop_still_counts_in_silence(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.RATE_LIMIT))
    closing = said("received_before_stop", "opted_out")
    assert await shop.say(conversation, "yes. STOP") == [closing]
    assert await shop.say(conversation, "don't come") == []
    shop.faults()
    await shop.worker(passes=3)
    assert shop.done == [("opt-out", {})]
    assert await shop.bot_texts(conversation) == [ASK_TOMORROW, closing]


async def test_a_refusal_while_waiting_for_a_person(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.RATE_LIMIT)
    assert await shop.say(conversation, "talk to agent") == [said("handover")]
    assert await shop.say(conversation, "don't book it") == [said("request_stopped")]
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == []
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "asked_for_human")


async def test_a_refusal_to_a_person_stops_the_write_too(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    await shop.chat(chat, "tomorrow evening")
    shop.faults(always(Fault.RATE_LIMIT))
    assert await shop.chat(chat, "yes") == [RECEIVED]
    assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    # This no may answer the person, so it stops nothing. The next words are clear.
    assert await shop.chat(chat, "no") == []
    assert await shop.count_open(chat) == 1
    assert await shop.chat(chat, "don't book it") == []
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == []


# --- maybe sent --------------------------------------------------------------------------


async def test_a_doubtful_booking_is_looked_up_and_never_sent_again(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.ERROR_BEFORE)
    sent = len(shop.road.writes)
    # We do not know yet, so we may not say "stopped".
    assert await shop.say(conversation, "don't book it") == [RECEIVED]
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == []
    assert len(shop.road.writes) == sent
    texts = await shop.bot_texts(conversation)
    assert texts == [ASK_TOMORROW, RECEIVED, RECEIVED, NOT_BOOKED]


async def test_a_doubtful_booking_that_did_not_happen_is_told_at_once(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.ERROR_BEFORE)
    shop.faults()
    assert await shop.say(conversation, "don't book it") == [NOT_BOOKED]
    assert shop.done == []


async def test_a_no_that_came_too_late_goes_to_a_person_with_the_truth(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.LOST_RESPONSE)
    shop.faults()
    assert await shop.say(conversation, "don't book it") == [TOO_LATE]
    await shop.worker(passes=2)
    assert shop.done == [BOOK_TOMORROW]
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "withdrawn_too_late")
    assert (row.facts["on_date"], row.facts["slot"]) == ("2026-12-22", "evening")


@pytest.mark.parametrize(
    "words",
    [
        "wait, don't send it",
        "please don't come",
        "please don't come tomorrow evening",
        "ruko, mat bhejo",
        "मत भेजो",
    ],
)
async def test_a_no_after_the_courier_has_confirmed_goes_to_a_person_too(
    shop: Shop, words: str
) -> None:
    """Nobody can undo it here, and a van would come to someone who said no."""
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    assert await shop.say(conversation, "yes") == [BOOKED]
    await shop.say(conversation, words)
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "withdrawn_too_late")
    in_their_language = [
        said(("done_reattempt", TOMORROW), "handover", language=language) for language in Language
    ]
    assert (await shop.bot_texts(conversation))[-1] in in_their_language
    assert shop.done == [BOOK_TOMORROW]


async def test_a_no_before_anything_is_booked_is_understood(shop: Shop) -> None:
    """It was answered with "sorry, I did not understand" on the live site."""
    either = {said("ask_deliver_or_return", language=language) for language in Language}
    for words in ("ruko, mat bhejo", "wait, don't send it", "मत भेजो"):
        conversation = await shop.start()
        await shop.say(conversation, "tomorrow evening")
        [answer] = await shop.say(conversation, words)
        assert answer in either, words
        # An "ok" to that is no yes to the day that they have refused.
        await shop.say(conversation, "ok")
        assert shop.done == []
    await shop.say(conversation, "tomorrow evening")
    await shop.say(conversation, "yes")
    assert shop.done == [BOOK_TOMORROW]


async def test_another_day_after_the_booking_is_still_a_change(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    await shop.say(conversation, "yes")
    answer = await shop.say(conversation, "don't come in the evening, come tomorrow morning")
    assert answer == [ASK_MORNING]


async def test_a_no_while_the_courier_is_doing_it(shops: OpenShop) -> None:
    async with shops(real_time=True) as shop:
        conversation = await shop.start()
        [asked] = await shop.say(conversation, "tomorrow evening")
        shop.faults(FaultPlan(script=always(Fault.SLOW).script, slow_seconds=1.0))
        yes = asyncio.create_task(shop.say(conversation, "yes"))
        while not shop.road.writes:
            await asyncio.sleep(0.02)
        answer = await shop.say(conversation, "don't book it")
        assert await yes == []
        [(op, booking)] = shop.done
        assert op == "reattempt"
        assert answer == [said(("done_reattempt", booking), "handover")]
        assert await shop.bot_texts(conversation) == [asked, *answer]


@pytest.mark.parametrize("fault", [Fault.ERROR_BEFORE, Fault.LOST_RESPONSE])
async def test_when_nobody_can_find_out_a_person_gets_it(shop: Shop, fault: Fault) -> None:
    conversation = await said_yes(shop, fault)
    assert await shop.say(conversation, "don't book it") == [RECEIVED]
    await shop.worker(passes=15)
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "courier_unclear")
    assert (await shop.bot_texts(conversation))[-1] == said("courier_unclear")


async def test_a_return_that_may_be_under_way_is_for_a_person(shops: OpenShop) -> None:
    async with shops(reason_code="CUSTOMER_REFUSED") as shop:
        conversation = await said_yes(shop, Fault.LOST_RESPONSE, "cancel it, I never ordered this")
        assert await shop.say(conversation, "bring it tomorrow evening") == [said("handover")]
        shop.faults()
        await shop.worker(passes=2)
        assert [op for op, _ in shop.done] == ["rto"]


# --- a second yes after a slow first one ----------------------------------------------------


async def test_a_second_yes_counts_when_the_first_never_arrived(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.ERROR_BEFORE)
    assert await shop.say(conversation, "make it the morning") == [ASK_MORNING]
    shop.faults()
    assert await shop.say(conversation, "yes") == [BOOKED_MORNING]
    assert shop.done == [("reattempt", MORNING)]


@pytest.mark.parametrize("minutes", [0, 5])
async def test_a_second_yes_counts_although_late_news_came_first(shop: Shop, minutes: int) -> None:
    """At once we act on the yes first. Minutes later the news comes before that."""
    assert shop.time
    conversation = await said_yes(shop, Fault.LOST_RESPONSE)
    assert await shop.say(conversation, "make it the morning") == [ASK_MORNING]
    shop.faults()
    shop.time.clock.advance(60 * minutes)
    assert await shop.say(conversation, "yes") == [BOOKED, BOOKED_MORNING]
    assert shop.done == [BOOK_TOMORROW, ("reattempt", MORNING)]
    row = await shop.row(conversation)
    assert (row.lifecycle, row.facts["slot"], row.reschedules) == ("done", "morning", 1)


async def test_no_to_everything_after_a_change(shop: Shop) -> None:
    """The evening may be booked, the morning is not. They want neither."""
    conversation = await said_yes(shop, Fault.LOST_RESPONSE)
    await shop.say(conversation, "make it the morning")
    assert await shop.say(conversation, "yes") == [RECEIVED]
    shop.faults()
    answer = await shop.say(conversation, "don't come at all")
    assert answer == [TOO_LATE]
    await shop.worker(passes=2)
    assert shop.done == [BOOK_TOMORROW]
    assert (await shop.row(conversation)).handover_reason == "withdrawn_too_late"


async def test_the_worker_may_book_first_and_the_no_then_asks_what_to_change(shop: Shop) -> None:
    conversation = await said_yes(shop, Fault.RATE_LIMIT)
    shop.faults(failing(Fault.LOST_RESPONSE, [1], Operation.REATTEMPT))
    await shop.worker()
    assert await shop.say(conversation, "no") == [BOOKED, said("ask_what_to_change")]
    assert shop.done == [BOOK_TOMORROW]
