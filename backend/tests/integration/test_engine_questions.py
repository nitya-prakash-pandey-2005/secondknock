"""Questions, dates and "our address is right": what understanding finds, and what we do with it."""

from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from functools import partial
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    BOOK_TOMORROW,
    BOOKED,
    RECEIVED,
    TOMORROW,
    Shop,
    open_shop,
    said,
)
from integration.outbox_support import always
from secondknock.conversation import engine as engine_module
from secondknock.db.models import Channel
from secondknock.understanding.llm import NoProvider
from tms_simulator.faults import Fault

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
QUESTIONS = [
    "How much do I have to pay?",
    "who is this?",
    "is it booked?",
    "what time will you come?",
    "will he call me?",
    "what is in the parcel?",
    "thanks",
]
# The tests about dates play on Wednesday, 1 March 2028, far from the real date. So "3 March" gets
# another year if somebody asks the real clock.
DAYS_TO_MARCH = 436
FRIDAY = {"date": "2028-03-03", "slot": "evening"}


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url)


@pytest.fixture
async def shop(shops: OpenShop) -> AsyncIterator[Shop]:
    async with shops() as shop:
        yield shop


# --- questions ---------------------------------------------------------------------------


async def test_the_amount_is_the_one_of_the_courier(shop: Shop) -> None:
    conversation = await shop.start()
    amount = ("answer_amount", {"amount": "499"})
    assert await shop.say(conversation, QUESTIONS[0]) == [said(amount, "ask_day_slot")]


async def test_no_cash_is_asked_for_a_paid_parcel(shop: Shop) -> None:
    shop.tms._tenants[shop.api_key].shipments[shop.awb].payment_mode = "PREPAID"
    conversation = await shop.start()
    online = said("answer_amount_online", "ask_day_slot")
    assert await shop.say(conversation, QUESTIONS[0]) == [online]


async def test_after_a_change_to_online_payment_no_cash_is_asked_for(shops: OpenShop) -> None:
    async with shops(reason_code="COD_NOT_READY") as shop:
        conversation = await shop.start()
        await shop.say(conversation, "I will pay online")
        await shop.say(conversation, "yes")
        assert [op for op, _ in shop.done] == ["payment-mode"]
        [answer] = await shop.say(conversation, QUESTIONS[0])
        assert answer.startswith(said("answer_amount_online"))


async def test_questions_never_lead_to_a_person(shop: Shop) -> None:
    conversation = await shop.start()
    for words in QUESTIONS:
        [answer] = await shop.say(conversation, words)
        assert answer.endswith(said("ask_day_slot"))
    row = await shop.row(conversation)
    assert (row.lifecycle, row.not_understood) == ("awaiting_customer", 0)


async def test_a_question_takes_back_nothing(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.RATE_LIMIT))
    assert await shop.say(conversation, "yes") == [RECEIVED]
    for words in [*QUESTIONS, "did you not send it?"]:
        assert await shop.say(conversation, words) == [RECEIVED]
        assert await shop.count_open(conversation) == 1
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == [BOOK_TOMORROW]


async def test_a_refusal_beside_a_question_still_counts(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.RATE_LIMIT))
    await shop.say(conversation, "yes")
    stopped = [said("request_stopped", "slot_later")]
    assert await shop.say(conversation, "who is this? don't send it") == stopped
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == []


async def test_a_question_does_not_open_what_is_finished(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    assert await shop.say(conversation, "yes") == [BOOKED]
    for words in QUESTIONS[:-1]:
        [answer] = await shop.say(conversation, words)
        assert answer.endswith(said(("already_booked", TOMORROW)))
        assert (await shop.row(conversation)).lifecycle == "done"
    assert await shop.say(conversation, "thanks") == [said("answer_thanks")]
    assert (await shop.row(conversation)).lifecycle == "done"
    assert shop.done == [BOOK_TOMORROW]


async def test_a_question_does_not_send_the_person_away(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "talk to agent")
    answers = [await shop.say(conversation, words) for words in QUESTIONS]
    assert answers == [[said("handover")]] + [[]] * (len(QUESTIONS) - 1)
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "asked_for_human")


# --- dates -------------------------------------------------------------------------------


async def test_a_date_without_a_year_follows_our_own_clock(shop: Shop) -> None:
    assert shop.time
    shop.time.clock.advance(DAYS_TO_MARCH * 86_400)
    conversation = await shop.start()
    asked = said(("detail_reattempt", FRIDAY), "confirm")
    assert await shop.say(conversation, "3 March evening") == [asked]
    shop.faults(always(Fault.RATE_LIMIT))
    assert await shop.say(conversation, "yes") == [RECEIVED]
    # The same day once more. With another year it would be a new wish, and end the booking.
    await shop.say(conversation, "3 March evening")
    assert await shop.count_open(conversation) == 1
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == [("reattempt", FRIDAY)]


async def test_yesterday_evening_is_over_and_the_next_evening_is_offered(shop: Shop) -> None:
    conversation = await shop.start()
    tonight = {"date": "2026-12-21", "slot": "evening"}
    assert await shop.say(conversation, "yesterday evening") == [
        said("day_past", ("detail_reattempt", tonight), "confirm")
    ]
    assert shop.done == []
    assert await shop.say(conversation, "yes") == [said(("done_reattempt", tonight))]
    assert shop.done == [("reattempt", tonight)]


async def test_the_rules_get_the_date_when_the_model_has_no_time_left(shop: Shop) -> None:
    assert shop.time
    shop.time.clock.advance(DAYS_TO_MARCH * 86_400)
    conversation = await shop.start()
    engine = shop.engine
    arrival = await engine._take_in(conversation, Channel.EVALUATION, "3 March evening", None)
    await engine._read_up_to(arrival, engine._timer(), by_rules=True)
    assert await shop.bot_texts(conversation) == [said(("detail_reattempt", FRIDAY), "confirm")]


async def test_the_model_gets_the_clock_of_the_engine(
    shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    given: dict[str, Any] = {}

    def make(*args: object, **options: Any) -> NoProvider:
        given.update(options)
        return NoProvider()

    monkeypatch.setattr(engine_module, "make_provider", make)
    async with (
        httpx.AsyncClient() as http,
        engine_module.open_engine(shop.settings, shop.db, http) as engine,
    ):
        assert given["clock"] is engine._clock


# --- the address we have is right --------------------------------------------------------


async def test_a_right_address_is_never_written(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await shop.start()
        words = "the address is correct"
        assert await shop.say(conversation, words) == [said("ask_day_slot")]
        asked = said(("detail_reattempt", TOMORROW), "confirm")
        assert await shop.say(conversation, "tomorrow evening") == [asked]
        shop.faults(always(Fault.RATE_LIMIT))
        assert await shop.say(conversation, "yes") == [RECEIVED]
        # Nor does it take back the booking for that address.
        await shop.say(conversation, words)
        assert await shop.count_open(conversation) == 1
        shop.faults()
        await shop.worker(passes=2)
        assert shop.done == [BOOK_TOMORROW]
