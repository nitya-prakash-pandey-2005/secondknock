"""A person takes a conversation and gives it back. No message of the customer may be lost."""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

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
from secondknock.contracts import Language
from secondknock.conversation.engine import NotYours
from secondknock.db.engine import session_factory
from secondknock.db.models import Channel, Conversation, Message, NdrSource
from tms_simulator.faults import Fault

ASK_TOMORROW = said(("detail_reattempt", TOMORROW), "confirm")
ASK_DAY = said("ask_day_slot")


@dataclass
class Held:
    """A chat that a person has taken over after the bot asked "tomorrow evening?"."""

    shop: Shop
    tenant: uuid.UUID
    user: uuid.UUID
    chat: str

    async def version(self) -> int:
        return (await self.shop.row(self.chat)).version

    async def give_back(self, version: int | None = None) -> bool:
        version = await self.version() if version is None else version
        return await self.shop.engine.give_back(self.chat, self.user, version)

    async def write(self, words: str, key: str = "h1") -> None:
        await self.shop.engine.say_as_person(self.chat, self.user, words, key)

    async def new_attempt(self) -> str:
        """Another delivery fails, so a new conversation replaces this one."""
        client = await self.shop.engine.couriers.client_for(self.tenant)
        assert client
        event = (await client.get_ndr(self.shop.awb)).model_copy(update={"ndr_id": "NDRSIM2"})
        started = await self.shop.engine.start(
            self.tenant, event, channel=Channel.WEB_CHAT, source=NdrSource.POLL
        )
        return started.conversation_id


@pytest.fixture
async def held(engine: AsyncEngine, database_url: str) -> AsyncIterator[Held]:
    async with open_shop(engine, database_url) as shop:
        tenant = await shop.our_tenant()
        user = await shop.add_user(tenant)
        chat = await shop.open_chat(tenant)
        assert await shop.chat(chat, "tomorrow evening") == [ASK_TOMORROW]
        assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
        yield Held(shop, tenant, user, chat)


async def test_who_has_not_seen_the_last_message_cannot_give_it_back(held: Held) -> None:
    seen = await held.version()
    assert await held.shop.chat(held.chat, "is anybody there?") == []
    assert await held.give_back(seen) is False
    assert (await held.shop.row(held.chat)).holder == "human"
    assert await held.give_back()


async def test_an_unanswered_yes_books_nothing_and_the_bot_asks_again(held: Held) -> None:
    shop = held.shop
    await held.write("Shall I send it to your neighbour?")
    assert await shop.chat(held.chat, "yes") == []
    assert await held.give_back()
    assert await shop.bot_texts(held.chat) == [ASK_TOMORROW, ASK_DAY]
    # Nor does the next message, or the worker, find the old yes.
    assert await shop.chat(held.chat, "tomorrow evening") == [ASK_TOMORROW]
    await shop.worker(passes=2)
    assert shop.done == []
    assert await shop.chat(held.chat, "yes") == [BOOKED]
    assert shop.done == [BOOK_TOMORROW]


async def test_the_customer_can_be_reminded_of_what_the_bot_asked(held: Held) -> None:
    await held.shop.chat(held.chat, "hello?")
    await held.give_back()
    assert await held.shop.engine.remind(held.chat, await held.version())


async def test_a_message_that_nobody_has_read_yet_is_not_read_after_the_return(held: Held) -> None:
    """It came in just before the person did, and the process that would read it died."""
    async with session_factory(held.shop.db).begin() as session:
        row = await session.get_one(Conversation, held.chat)
        row.holder, row.held_by = "bot", None
    await held.shop.engine._take_in(held.chat, Channel.WEB_CHAT, "yes", "c1")
    async with session_factory(held.shop.db).begin() as session:
        row = await session.get_one(Conversation, held.chat)
        row.holder, row.held_by = "human", held.user
    assert await held.give_back()
    assert await held.shop.chat(held.chat, "yes", "c1") == [ASK_DAY]
    assert await held.shop.bot_texts(held.chat) == [ASK_TOMORROW, ASK_DAY]
    assert held.shop.done == []


async def test_when_the_person_wrote_last_the_bot_stays_silent(held: Held) -> None:
    await held.shop.chat(held.chat, "is anybody there?")
    await held.write("Yes. I have changed the phone number for you.")
    assert await held.give_back()
    assert await held.shop.bot_texts(held.chat) == [ASK_TOMORROW]


async def test_when_the_customer_wrote_nothing_the_bot_stays_silent(held: Held) -> None:
    assert await held.give_back()
    assert await held.shop.bot_texts(held.chat) == [ASK_TOMORROW]


async def test_after_a_booking_the_bot_says_how_things_stand(held: Held) -> None:
    shop = held.shop
    await held.give_back()
    await shop.chat(held.chat, "tomorrow evening")
    await shop.chat(held.chat, "yes")
    assert await shop.engine.take_over(held.chat, held.user, await held.version())
    await shop.chat(held.chat, "when does it come?")
    await held.give_back()
    assert (await shop.bot_texts(held.chat))[-1] == said(("already_booked", TOMORROW))
    assert (await shop.row(held.chat)).lifecycle == "done"


async def test_nothing_is_said_after_a_stop(held: Held) -> None:
    assert await held.shop.chat(held.chat, "STOP") == [STOPPED]
    assert await held.shop.chat(held.chat, "hello?") == []
    await held.give_back()
    assert await held.shop.bot_texts(held.chat) == [ASK_TOMORROW, STOPPED]


async def test_a_write_on_its_way_is_the_answer(held: Held) -> None:
    shop = held.shop
    await held.give_back()
    await shop.chat(held.chat, "tomorrow evening")
    shop.faults(always(Fault.ERROR_BEFORE))
    assert await shop.chat(held.chat, "yes") == [RECEIVED]
    assert await shop.engine.take_over(held.chat, held.user, await held.version())
    await shop.chat(held.chat, "hello?")
    said_before = await shop.bot_texts(held.chat)
    assert await held.give_back()
    assert await shop.bot_texts(held.chat) == said_before
    shop.faults()
    await shop.worker(passes=2)
    assert await shop.bot_texts(held.chat) == [*said_before, BOOKED]


async def test_a_replaced_conversation_leaves_the_desk(held: Held) -> None:
    await held.give_back()
    await held.shop.chat(held.chat, "talk to agent")
    assert await held.shop.engine.take_over(held.chat, held.user, await held.version())
    assert (await held.shop.row(held.chat)).handover_reason == "asked_for_human"
    assert await held.new_attempt() != held.chat
    old = await held.shop.row(held.chat)
    assert (old.holder, old.held_by, old.handover_reason) == ("bot", None, None)
    assert old.lifecycle == "closed"


@pytest.mark.parametrize("is_still_held", [False, True])
async def test_nobody_writes_into_a_closed_conversation(held: Held, is_still_held: bool) -> None:
    await held.write("Hello")
    await held.new_attempt()
    if is_still_held:
        async with session_factory(held.shop.db).begin() as session:
            row = await session.get_one(Conversation, held.chat)
            row.holder, row.held_by = "human", held.user
    # This one was sent in time.
    await held.write("Hello")
    with pytest.raises(NotYours):
        await held.write("Are you there?", "h2")
    texts = Message.conversation_id == held.chat, Message.author == "human"
    assert await held.shop.count(Message, *texts) == 1


# --- what they wrote to the person, who left it to the bot --------------------------------

TODAY = {"date": "2026-12-21", "slot": "evening"}
ASK_TODAY = said(("detail_reattempt", TODAY), "confirm")
WEDNESDAY = {"date": "2026-12-23", "slot": "evening"}


async def test_a_request_that_the_person_left_is_answered_by_the_bot(held: Held) -> None:
    """Seen on the desk: the customer had named a day, and the bot only asked for one again."""
    await held.write("Hello, I am from the delivery team. Which day suits you?")
    assert await held.shop.chat(held.chat, "Monday evening please") == []
    assert await held.give_back()
    assert await held.shop.bot_texts(held.chat) == [ASK_TOMORROW, ASK_TODAY]
    assert held.shop.done == []
    assert await held.shop.chat(held.chat, "yes") == [said(("done_reattempt", TODAY))]
    assert held.shop.done == [("reattempt", TODAY)]


@pytest.mark.parametrize(
    "words",
    [
        ("Wednesday", "in the evening please"),
        ("tomorrow evening", "no wait, Wednesday evening"),
        # The yes is for the person. The day is for us, and still needs a yes.
        ("yes, Wednesday evening is fine",),
        ("बुधवार शाम को भेज दीजिए",),
    ],
)
async def test_everything_since_the_last_answer_counts(held: Held, words: tuple[str, ...]) -> None:
    await held.write("Which day suits you?")
    for one in words:
        assert await held.shop.chat(held.chat, one) == []
    assert await held.give_back()
    language = (await held.shop.row(held.chat)).language
    ask = said(("detail_reattempt", WEDNESDAY), "confirm", language=Language(language))
    assert (await held.shop.bot_texts(held.chat))[1:] == [ask]
    assert held.shop.done == []


async def test_a_hello_is_greeted_and_the_day_before_it_still_counts(held: Held) -> None:
    await held.write("Which day suits you?")
    for one in ("Wednesday evening", "hello?"):
        assert await held.shop.chat(held.chat, one) == []
    assert await held.give_back()
    who = ("answer_who_brand", {"brand": "Test Brand"})
    ask = said(who, ("detail_reattempt", WEDNESDAY), "confirm")
    assert (await held.shop.bot_texts(held.chat))[1:] == [ask]
    assert held.shop.done == []


async def test_what_the_person_has_answered_is_not_answered_again(held: Held) -> None:
    await held.shop.chat(held.chat, "Wednesday evening please")
    await held.write("Noted. Is the address right?")
    await held.shop.chat(held.chat, "yes")
    assert await held.give_back()
    assert (await held.shop.bot_texts(held.chat))[1:] == [ASK_DAY]


async def test_who_still_wants_a_person_is_asked_again_and_not_handed_over(held: Held) -> None:
    await held.shop.chat(held.chat, "talk to agent")
    assert await held.give_back()
    row = await held.shop.row(held.chat)
    assert (row.lifecycle, row.handover_reason) == ("awaiting_customer", None)
    assert (await held.shop.bot_texts(held.chat))[1:] == [ASK_DAY]


async def test_a_question_that_the_person_left_is_answered(held: Held) -> None:
    await held.shop.chat(held.chat, "how much do I have to pay?")
    assert await held.give_back()
    amount = said(("answer_amount", {"amount": "499"}), "ask_day_slot")
    assert (await held.shop.bot_texts(held.chat))[1:] == [amount]


async def test_an_address_that_the_person_left_is_proposed(held: Held) -> None:
    await held.write("Where shall we bring it?")
    await held.shop.chat(held.chat, ADDRESS_TEXT)
    assert await held.give_back()
    [answer] = (await held.shop.bot_texts(held.chat))[1:]
    assert "Flat 12, Example Heights, MG Road, City Mall, 400021" in answer
    assert answer.endswith(said("confirm"))
    assert held.shop.done == []
