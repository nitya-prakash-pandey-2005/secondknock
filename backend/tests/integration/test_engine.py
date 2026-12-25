"""What the engine guarantees whatever happens at the same moment: one decision, silence after
STOP, and no claim before the courier's proof."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import timedelta
from functools import partial
from typing import Any

import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.types import Receive, Scope, Send

from integration.engine_support import (
    ADDRESS_TEXT,
    BOOK_TOMORROW,
    BOOKED,
    RECEIVED,
    STOPPED,
    TOMORROW,
    Shop,
    open_shop,
    said,
)
from integration.outbox_support import always
from integration.support import STAGE
from secondknock.contracts import DayWord, Intent, Language, Slot, Understanding
from secondknock.conversation.engine import ConversationEnded, NotYours, OptedOut
from secondknock.db.engine import session_factory
from secondknock.db.models import (
    Channel,
    ConfirmedDecision,
    Conversation,
    Message,
    NdrSource,
    OptOut,
    OutboxWrite,
)
from secondknock.understanding.llm import NoProvider
from secondknock.understanding.llm_answer import NOT_UNDERSTOOD
from secondknock.understanding.llm_ledger import LlmLedger
from tms_simulator.faults import Fault, FaultPlan, Operation

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
ASK_TOMORROW = said(("detail_reattempt", TOMORROW), "confirm")
MORNING = {"date": "2026-12-22", "slot": "morning"}
BOOKED_MORNING = said(("done_reattempt", MORNING))


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url)


@pytest.fixture
async def shop(shops: OpenShop) -> AsyncIterator[Shop]:
    async with shops() as shop:
        yield shop


async def writing(shop: Shop, fault: Fault = Fault.ERROR_BEFORE) -> str:
    """A customer who said yes to tomorrow evening while the courier is down."""
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(fault))
    assert await shop.say(conversation, "yes") == [RECEIVED]
    return conversation


async def chatting(shop: Shop) -> str:
    """The same question in a chat of ours. Our key does not expire after a day."""
    chat = await shop.open_chat(await shop.our_tenant())
    await shop.chat(chat, "tomorrow evening")
    shop.faults(always(Fault.ERROR_BEFORE))
    return chat


# --- the same moment, and the same message -----------------------------------------------


@pytest.mark.parametrize("words", [("yes", "yes"), ("yes", "Yes, correct"), ("yes",) * 5])
async def test_two_taps_on_yes_give_one_decision_and_one_booking(
    shops: OpenShop, words: tuple[str, ...]
) -> None:
    async with shops(real_time=True) as shop:
        conversation = await shop.start()
        await shop.say(conversation, "tomorrow evening")
        answers = await asyncio.gather(*(shop.say(conversation, word) for word in words))
        assert [op for op, _ in shop.done] == ["reattempt"]
        of_this = ConfirmedDecision.conversation_id == conversation
        assert await shop.count(ConfirmedDecision, of_this) == 1
        assert all(len(answer) == 1 and "booked" in answer[0] for answer in answers)


async def test_the_same_message_id_is_acted_on_once(shops: OpenShop) -> None:
    async with shops(real_time=True) as shop:
        chat = await shop.open_chat(await shop.our_tenant())
        await shop.chat(chat, "tomorrow evening", "m1")
        first = await asyncio.gather(*(shop.chat(chat, "yes", "m2") for _ in range(4)))
        later = await shop.chat(chat, "yes", "m2")
        assert all(answer == first[0] for answer in (*first, later))
        assert [op for op, _ in shop.done] == ["reattempt"]
        mine = Message.conversation_id == chat
        assert await shop.count(Message, mine, Message.author == "customer") == 2


async def test_messages_are_read_in_the_order_they_came(shops: OpenShop) -> None:
    class SlowModel(NoProvider):
        """The first message waits here, and the second one does not need a model."""

        async def extract(
            self, masked_text: str, question: str, language: Language, ledger: LlmLedger
        ) -> Understanding:
            started.set()
            await asyncio.sleep(0.3)
            return NOT_UNDERSTOOD

    started = asyncio.Event()
    async with shops(provider=SlowModel(), real_time=True) as shop:
        conversation = await shop.start()
        first = asyncio.create_task(shop.say(conversation, "flurb the wibble"))
        await started.wait()
        second = await shop.say(conversation, "tomorrow evening")
        assert await first == [said("not_understood", "ask_day_slot")]
        assert len(second) == 1
        texts = await shop.bot_texts(conversation)
        assert texts == [said("not_understood", "ask_day_slot"), second[0]]


async def test_six_messages_at_once_ask_the_model_six_times(shops: OpenShop) -> None:
    """The free model gives us 100 answers a day."""

    class Model(NoProvider):
        async def extract(
            self, masked_text: str, question: str, language: Language, ledger: LlmLedger
        ) -> Understanding:
            asked.append(masked_text)
            await asyncio.sleep(0.05)
            return NOT_UNDERSTOOD

    asked: list[str] = []
    async with shops(provider=Model(), real_time=True) as shop:
        conversation = await shop.start()
        words = [f"flurb the {word}" for word in ("ba", "be", "bi", "bo", "bu", "by")]
        await asyncio.gather(*(shop.say(conversation, text) for text in words))
        assert sorted(asked) == sorted(words)


async def test_a_model_that_never_answers_costs_no_more_than_the_deadline(
    shops: OpenShop,
) -> None:
    class Silence(NoProvider):
        async def extract(
            self, masked_text: str, question: str, language: Language, ledger: LlmLedger
        ) -> Understanding:
            await asyncio.sleep(60)
            return NOT_UNDERSTOOD

    async with shops(provider=Silence(), real_time=True) as shop:
        conversation = await shop.start()

        async def receive(words: str) -> tuple[str, ...]:
            return await shop.engine.receive(
                conversation, words, channel=Channel.EVALUATION, seconds=3
            )

        async with asyncio.timeout(5):
            first, second = await asyncio.gather(receive("flurb the wibble"), receive("wibble"))
        # The second waited for its turn until the time was up, and is read by rules then.
        assert first == second == (said("not_understood", "ask_day_slot"),)


async def test_a_conversation_that_never_stands_still_is_answered_too(
    shop: Shop, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Each time we have read the message, another process has changed what it may mean."""
    conversation = await shop.start()
    read = shop.engine._understand
    readings: list[bool] = []

    async def meanwhile(*args: Any, by_rules: bool) -> Understanding:
        readings.append(by_rules)
        async with session_factory(shop.db).begin() as session:
            row = await session.get_one(Conversation, conversation)
            pincode = None if row.facts["pincode"] else "400021"
            row.facts = {**row.facts, "pincode": pincode}
        return await read(*args, by_rules=by_rules)

    monkeypatch.setattr(shop.engine, "_understand", meanwhile)
    async with asyncio.timeout(10):
        assert len(await shop.say(conversation, "tomorrow evening")) == 1
    # Twice with the model, and then once by the rules, which decide on the spot.
    assert readings == [False, False, True]


async def test_a_yes_that_crosses_with_a_new_question_books_nothing(shops: OpenShop) -> None:
    class SlowModel(NoProvider):
        async def extract(
            self, masked_text: str, question: str, language: Language, ledger: LlmLedger
        ) -> Understanding:
            started.set()
            await asyncio.sleep(0.3)
            wish = frozenset({Intent.RESCHEDULE})
            return Understanding(wish, "llm", day=DayWord.TOMORROW, slot=Slot.MORNING)

    started = asyncio.Event()
    async with shops(provider=SlowModel(), real_time=True) as shop:
        conversation = await shop.start()
        await shop.say(conversation, "tomorrow evening")
        change = asyncio.create_task(shop.say(conversation, "flurb the wibble"))
        await started.wait()
        # They agree to the evening, but by the time we read it we have asked about the morning.
        yes = await shop.say(conversation, "yes")
        # On a Saturday the first of the two answers also says that nobody comes on a Sunday.
        assert (await change)[0].endswith(yes[0])
        assert "morning" in yes[0]
        assert shop.done == []


async def test_no_transaction_is_open_during_a_courier_or_model_call(shops: OpenShop) -> None:
    in_use: list[tuple[str, int]] = []
    apis: list[FastAPI] = []

    def look(where: str) -> None:
        in_use.append((where, apis[0].state.engine.pool.checkedout()))

    class Model(NoProvider):
        async def extract(
            self, masked_text: str, question: str, language: Language, ledger: LlmLedger
        ) -> Understanding:
            look("model")
            return NOT_UNDERSTOOD

    async with shops(provider=Model(), reason_code="ADDRESS_ISSUE") as shop:
        apis.append(shop.api)

        async def watch(scope: Scope, receive: Receive, send: Send) -> None:
            look(scope["path"].rsplit("/", 1)[-1])
            await shop.road(scope, receive, send)

        STAGE.app = watch
        conversation = await shop.start()
        await shop.say(conversation, ADDRESS_TEXT)
        await shop.say(conversation, "yes")
        await shop.say(conversation, "STOP")
        await shop.post_start()
        # Another customer, because no model is asked right after an address.
        await shop.say(await shop.start(shop.new_shipment()), "flurb the wibble")
    assert {where for where, _ in in_use} >= {"ndr", "400021", "address", "model", "opt-out"}
    assert {count for _, count in in_use} == {0}


# --- STOP --------------------------------------------------------------------------------


async def test_stop_ends_everything_with_one_closing_message(shop: Shop) -> None:
    conversation = await shop.start()
    assert await shop.say(conversation, "STOP") == [STOPPED]
    for words in ("STOP", "tomorrow evening", "yes", "talk to agent", "", "x" * 600):
        assert await shop.say(conversation, words) == []
    assert await shop.bot_texts(conversation) == [STOPPED]
    assert shop.done == [("opt-out", {})]


async def test_the_block_and_the_closing_message_need_no_courier(shop: Shop) -> None:
    conversation = await shop.start()
    shop.faults(always(Fault.ERROR_BEFORE))
    assert await shop.say(conversation, "STOP") == [STOPPED]
    row = await shop.row(conversation)
    assert row.lifecycle == "opted_out"
    assert await shop.count(OptOut, OptOut.shipment_id == row.shipment_id) == 1
    assert shop.done == []
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == [("opt-out", {})]
    assert await shop.bot_texts(conversation) == [STOPPED]


async def test_two_stops_at_the_same_moment_close_once(shops: OpenShop) -> None:
    async with shops(real_time=True) as shop:
        conversation = await shop.start()
        answers = await asyncio.gather(*(shop.say(conversation, "STOP") for _ in range(3)))
        # A sender who repeats the same words gets the same answer, but it is saved only once.
        assert all(answer in ([], [STOPPED]) for answer in answers)
        assert await shop.bot_texts(conversation) == [STOPPED]
        assert shop.done == [("opt-out", {})]


async def test_stop_while_a_write_is_running_silences_its_result(shops: OpenShop) -> None:
    async with shops(real_time=True) as shop:
        conversation = await shop.start()
        [asked] = await shop.say(conversation, "tomorrow evening")
        shop.faults(FaultPlan(script=always(Fault.SLOW).script, slow_seconds=1.0))
        yes = asyncio.create_task(shop.say(conversation, "yes"))
        while not shop.road.writes:
            await asyncio.sleep(0.02)
        assert await shop.say(conversation, "STOP") == [STOPPED]
        assert await yes == []
        assert [op for op, _ in shop.done] == ["reattempt", "opt-out"]
        assert await shop.bot_texts(conversation) == [asked, STOPPED]


async def test_yes_and_stop_in_one_message_books_first_and_closes_once(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    assert await shop.say(conversation, "Yes, correct. STOP") == [
        said(("done_reattempt", TOMORROW), "opted_out")
    ]
    assert shop.done == [BOOK_TOMORROW, ("opt-out", {})]


@pytest.mark.parametrize(
    "text",
    [
        "yes book that and then no more texts please",
        "haan theek hai book karo aur uske baad mujhe aur message mat bhejna",
        "சரி அனுப்புங்க, இனிமே மெசேஜ் பண்ணாதீங்க",
    ],
)
async def test_a_yes_in_everyday_words_counts_beside_a_stop(shop: Shop, text: str) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    [closing] = await shop.say(conversation, text)
    assert closing
    assert shop.done == [BOOK_TOMORROW, ("opt-out", {})]


async def test_a_yes_may_repeat_a_part_of_the_new_address(shop: Shop) -> None:
    """The stored question leaves the address out, so the engine must put it back."""
    conversation = await shop.start()
    await shop.say(conversation, "my address is wrong")
    await shop.say(conversation, "46-A, Rose Street, near Hanuman temple, 400021")
    assert shop.done == []
    await shop.say(conversation, "yes, 46-A is right")
    assert [name for name, _ in shop.done] == ["address"]


async def test_yes_and_stop_with_a_slow_courier_still_closes_once(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.LOST_RESPONSE))
    closing = said("received_before_stop", "opted_out")
    assert await shop.say(conversation, "yes. STOP") == [closing]
    shop.faults()
    await shop.worker(passes=3)
    assert shop.done == [BOOK_TOMORROW, ("opt-out", {})]
    assert await shop.bot_texts(conversation) == [ASK_TOMORROW, closing]
    assert await shop.say(conversation, "hello?") == []


async def test_a_refused_booking_does_not_stop_the_stop(shop: Shop) -> None:
    assert shop.time
    conversation = await chatting(shop)
    closing = said("received_before_stop", "opted_out")
    assert await shop.chat(conversation, "yes. STOP") == [closing]
    # Days later that date is in the past, so the courier refuses it.
    shop.time.clock.at += timedelta(days=5)
    shop.faults()
    await shop.worker(passes=3)
    assert shop.done == [("opt-out", {})]
    assert await shop.bot_texts(conversation) == [ASK_TOMORROW, closing]
    assert (await shop.row(conversation)).handover_reason == "courier_refused"


async def test_after_stop_a_person_cannot_write_either(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    await shop.engine.say_as_person(chat, user, "Hello, I am Meera.", "h1")
    assert await shop.chat(chat, "STOP") == [STOPPED]
    with pytest.raises(OptedOut):
        await shop.engine.say_as_person(chat, user, "One more thing", "h2")
    assert shop.done == [("opt-out", {})]


async def test_stop_counts_for_every_shipment_of_a_person(shop: Shop) -> None:
    tenant = await shop.our_tenant(scope="person")
    user = await shop.add_user(tenant)
    first = await shop.open_chat(tenant)
    second = await shop.open_chat(tenant, shop.new_shipment(phone="+91 90000 00001"))
    other = await shop.open_chat(tenant, shop.new_shipment(phone="9000000002"))
    await shop.chat(first, "STOP")

    assert await shop.engine.remind(second, (await shop.row(second)).version) is False
    assert await shop.chat(second, "tomorrow evening") == []
    assert not await shop.engine.take_over(second, user, (await shop.row(second)).version)
    with pytest.raises(OptedOut):
        await shop.engine.say_as_person(second, user, "Hello", "h1")
    third = await shop.open_chat(tenant, shop.new_shipment(phone="9000000001"))
    assert await shop.count(Message, Message.conversation_id == third) == 0
    assert await shop.chat(other, "tomorrow evening") == [ASK_TOMORROW]


async def test_stop_blocks_only_the_shipment_of_an_evaluator(shop: Shop) -> None:
    second = await shop.start(shop.new_shipment())
    await shop.say(await shop.start(), "STOP")
    assert await shop.say(second, "tomorrow evening") == [ASK_TOMORROW]


# --- a person holds the conversation -----------------------------------------------------


async def test_the_bot_is_silent_while_a_person_holds_the_conversation(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    await shop.chat(chat, "tomorrow evening")
    version = (await shop.row(chat)).version
    assert await shop.engine.take_over(chat, user, version - 1) is False
    assert await shop.engine.take_over(chat, user, version)
    assert await shop.engine.take_over(chat, await shop.add_user(tenant), version + 1) is False

    assert await shop.chat(chat, "yes") == []
    assert await shop.chat(chat, "x" * 600) == []
    assert shop.done == []
    assert await shop.count(Message, Message.conversation_id == chat) == 5

    # Back with the bot, the old proposal is void: a yes may have answered the person.
    assert await shop.engine.give_back(chat, user, (await shop.row(chat)).version)
    assert await shop.chat(chat, "yes") != []
    assert shop.done == []
    assert await shop.chat(chat, "tomorrow evening") == [ASK_TOMORROW]
    assert await shop.chat(chat, "yes") == [BOOKED]


async def test_yes_and_stop_to_a_person_is_only_a_stop(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    await shop.chat(chat, "tomorrow evening")
    await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    assert await shop.chat(chat, "yes. STOP") == [STOPPED]
    assert shop.done == [("opt-out", {})]


async def test_only_the_person_who_holds_it_can_write_and_never_twice(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user, other = await shop.add_user(tenant), await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    with pytest.raises(NotYours):
        await shop.engine.say_as_person(chat, user, "Hello", "h1")
    await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    with pytest.raises(NotYours):
        await shop.engine.say_as_person(chat, other, "Hello", "h1")
    for _ in range(2):
        await shop.engine.say_as_person(chat, user, "Hello", "h1")
    assert (
        await shop.count(Message, Message.conversation_id == chat, Message.author == "human") == 1
    )


async def test_a_write_that_ends_while_a_person_holds_it_is_saved_in_silence(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    await shop.chat(chat, "tomorrow evening")
    shop.faults(always(Fault.ERROR_BEFORE))
    assert await shop.chat(chat, "yes") == [RECEIVED]
    assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    assert await shop.engine.give_back(chat, user, (await shop.row(chat)).version)
    assert (await shop.row(chat)).lifecycle == "writing"
    assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    shop.faults()
    await shop.worker(passes=2)
    row = await shop.row(chat)
    assert (row.lifecycle, row.facts["on_date"], row.pending) == ("done", "2026-12-22", None)
    assert (await shop.bot_texts(chat))[-1] == RECEIVED


# --- silence of the customer -------------------------------------------------------------


async def test_one_reminder_and_then_the_desk(shop: Shop) -> None:
    chat = await shop.open_chat(await shop.our_tenant())
    old = await shop.row(chat)
    assert await shop.engine.remind(chat, old.version)
    assert await shop.engine.remind(chat, old.version) is False
    row = await shop.row(chat)
    assert await shop.engine.remind(chat, row.version) is False
    assert await shop.bot_texts(chat) == [said("reminder")]

    assert await shop.engine.hand_over(chat, row.version)
    row = await shop.row(chat)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "no_reply")
    assert await shop.bot_texts(chat) == [said("reminder")]


async def test_no_reminder_after_an_answer_a_stop_or_a_takeover(shop: Shop) -> None:
    tenant = await shop.our_tenant(scope="shipment")
    user = await shop.add_user(tenant)
    chats = [await shop.open_chat(tenant, shop.new_shipment()) for _ in range(4)]
    seen = [(await shop.row(chat)).version for chat in chats]
    await shop.chat(chats[0], "tomorrow evening")
    await shop.chat(chats[1], "STOP")
    await shop.engine.take_over(chats[2], user, seen[2])
    for chat, version in zip(chats[:3], seen, strict=False):
        # Once with what the timer saw, and once with the newest version.
        assert await shop.engine.remind(chat, version) is False
        if chat != chats[0]:
            assert await shop.engine.remind(chat, (await shop.row(chat)).version) is False
    assert await shop.engine.remind(chats[3], seen[3])


async def test_an_evaluator_is_never_reminded(shop: Shop) -> None:
    conversation = await shop.start()
    version = (await shop.row(conversation)).version
    assert await shop.engine.remind(conversation, version) is False
    assert await shop.engine.hand_over(conversation, version) is False


# --- no claim before the proof -----------------------------------------------------------


@pytest.mark.parametrize("fault", [Fault.LOST_RESPONSE, Fault.ERROR_BEFORE])
async def test_a_write_that_nobody_can_confirm_goes_to_a_person(shop: Shop, fault: Fault) -> None:
    conversation = await writing(shop, fault)
    await shop.worker(passes=15)
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "courier_unclear")
    assert row.facts["on_date"] is None
    assert len(shop.done) <= 1
    texts = await shop.bot_texts(conversation)
    assert texts == [ASK_TOMORROW, RECEIVED, said("courier_unclear")]


async def test_two_workers_with_one_result_tell_it_once(shop: Shop) -> None:
    assert shop.time
    conversation = await writing(shop)
    shop.faults()
    shop.time.clock.advance(301)
    # Both workers have read the result before either of them saves it.
    recover = shop.engine.outbox.recover
    first = [report async for report in recover(shop.engine.background_client)]
    shop.time.clock.advance(301)
    second = [report async for report in recover(shop.engine.background_client)]
    assert [report.is_final for report in (*first, *second)] == [True, True]
    await asyncio.gather(*map(shop.engine.apply, (*first, *second)))
    assert await shop.bot_texts(conversation) == [ASK_TOMORROW, RECEIVED, BOOKED]


async def test_a_new_wish_while_the_old_one_is_unconfirmed(shop: Shop) -> None:
    """Nobody books a day that the customer has already replaced."""
    conversation = await writing(shop)
    changed = await shop.say(conversation, "make it the morning")
    assert changed == [said(("detail_reattempt", MORNING), "confirm")]
    assert await shop.say(conversation, "yes") == [RECEIVED]
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == [("reattempt", MORNING)]
    assert (await shop.bot_texts(conversation))[-2:] == [RECEIVED, BOOKED_MORNING]
    row = await shop.row(conversation)
    assert (row.lifecycle, row.facts["slot"], row.pending) == ("done", "morning", None)


async def test_going_back_to_an_unconfirmed_booking_is_not_called_booked(shop: Shop) -> None:
    conversation = await writing(shop)
    await shop.say(conversation, "make it the morning")
    # With the change they took the evening back, so it needs a new yes.
    assert await shop.say(conversation, "no, tomorrow evening") == [ASK_TOMORROW]
    shop.faults()
    await shop.worker(passes=2)
    assert shop.done == []
    assert await shop.say(conversation, "yes") == [BOOKED]
    assert shop.done == [BOOK_TOMORROW]


async def test_an_old_wish_that_is_refused_later_is_forgotten(shop: Shop) -> None:
    """They add a wish, so the booking stays wanted. Days later its date is in the past."""
    assert shop.time
    conversation = await chatting(shop)
    assert await shop.chat(conversation, "yes") == [RECEIVED]
    await shop.chat(conversation, "I will pay online")
    shop.time.clock.at += timedelta(days=5)
    shop.faults()
    await shop.worker(passes=2)
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "courier_refused")
    assert (row.facts["on_date"], row.facts["slot"]) == (None, None)
    assert shop.done == []


async def test_news_reaches_the_desk_copy_of_the_shipment(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await shop.start()
        await shop.say(conversation, ADDRESS_TEXT)
        assert (await shop.shipment(conversation)).pincode == "560038"
        await shop.say(conversation, "yes")
        await shop.say(conversation, "tomorrow evening")
        await shop.say(conversation, "yes")
        parcel = await shop.shipment(conversation)
        assert (parcel.pincode, parcel.landmark) == ("400021", "City Mall")
        assert (parcel.status, parcel.next_attempt_slot) == ("REATTEMPT_SCHEDULED", "evening")


async def test_three_unreadable_messages_go_to_a_person(shop: Shop) -> None:
    conversation = await shop.start()
    for _ in range(2):
        await shop.say(conversation, "flurb the wibble")
    assert await shop.say(conversation, "wibble") == [said("handover")]
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "not_understood")


# --- one conversation for each failed attempt --------------------------------------------


async def test_the_poller_can_see_the_same_failure_many_times(shops: OpenShop) -> None:
    async with shops(real_time=True) as shop:
        tenant = await shop.our_tenant()
        ids = await asyncio.gather(*(shop.open_chat(tenant) for _ in range(4)))
        assert len(set(ids)) == 1
        await shop.chat(ids[0], "tomorrow evening")
        assert await shop.open_chat(tenant) == ids[0]
        assert await shop.count(Conversation, Conversation.tenant_id == tenant) == 1


async def test_a_second_failed_attempt_opens_a_new_conversation(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    old = await shop.open_chat(tenant)
    client = await shop.engine.couriers.client_for(tenant)
    assert client
    event = (await client.get_ndr(shop.awb)).model_copy(update={"ndr_id": "NDRSIM2"})
    new = await shop.engine.start(tenant, event, channel=Channel.WEB_CHAT, source=NdrSource.POLL)
    assert new.conversation_id != old
    with pytest.raises(ConversationEnded):
        await shop.chat(old, "tomorrow evening")


async def test_two_tenants_with_one_shipment_do_not_meet(shop: Shop) -> None:
    ours = await shop.open_chat(await shop.our_tenant())
    theirs = await shop.start()
    assert ours != theirs
    await shop.say(theirs, "STOP")
    row: Any = await shop.row(ours)
    assert row.lifecycle == "awaiting_customer"
    assert await shop.count(OutboxWrite, OutboxWrite.tenant_id == row.tenant_id) == 0
    # Their STOP blocked only their own tenant's copy. The courier itself refuses ours.
    assert Operation.OPT_OUT.value in dict(shop.done)
