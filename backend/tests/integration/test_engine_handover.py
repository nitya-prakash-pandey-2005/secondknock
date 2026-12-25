"""A person was promised, and nobody has come yet. The customer goes on writing."""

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
    TOMORROW,
    Shop,
    open_shop,
    said,
)
from integration.outbox_support import always
from secondknock.conversation.engine import NotYours, OptedOut
from secondknock.db.engine import session_factory
from secondknock.db.models import Channel, Conversation, Message, NdrSource
from tms_simulator.faults import Fault

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
ASK_TOMORROW = said(("detail_reattempt", TOMORROW), "confirm")
HANDOVER = said("handover")


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url)


@pytest.fixture
async def shop(shops: OpenShop) -> AsyncIterator[Shop]:
    async with shops() as shop:
        yield shop


async def not_understood(shop: Shop) -> str:
    conversation = await shop.start()
    for words in ("flurb the wibble", "wibble the flurb"):
        await shop.say(conversation, words)
    assert await shop.say(conversation, "wibble") == [HANDOVER]
    return conversation


async def test_a_clear_message_reopens_a_conversation_we_did_not_understand(shop: Shop) -> None:
    conversation = await not_understood(shop)
    assert await shop.say(conversation, "sorry, please deliver tomorrow evening") == [ASK_TOMORROW]
    row = await shop.row(conversation)
    # The desk still sees it, until it is really solved.
    assert (row.lifecycle, row.handover_reason) == ("awaiting_confirmation", "not_understood")
    assert await shop.say(conversation, "yes") == [BOOKED]
    assert shop.done == [BOOK_TOMORROW]
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("done", None)


async def test_a_reopened_conversation_gets_three_new_tries(shop: Shop) -> None:
    conversation = await not_understood(shop)
    await shop.say(conversation, "please deliver tomorrow evening")
    assert await shop.say(conversation, "flurb") == [said("not_understood", *_ask_again())]


def _ask_again() -> tuple[tuple[str, dict[str, str]], str]:
    return ("detail_reattempt", TOMORROW), "confirm"


async def test_who_asked_for_a_person_can_still_book_and_still_gets_the_person(shop: Shop) -> None:
    conversation = await shop.start()
    assert await shop.say(conversation, "talk to agent") == [HANDOVER]
    assert await shop.say(conversation, "tomorrow evening") == [ASK_TOMORROW]
    assert await shop.say(conversation, "yes") == [BOOKED]
    assert (await shop.row(conversation)).handover_reason == "asked_for_human"


async def test_a_stranger_never_brings_the_bot_back(shop: Shop) -> None:
    conversation = await shop.start()
    assert await shop.say(conversation, "wrong number") == [HANDOVER]
    assert await shop.say(conversation, "tomorrow evening") == [HANDOVER]
    for words in ("tomorrow evening please", "yes", "cancel it", "yes"):
        assert await shop.say(conversation, words) == []
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "wrong_number")
    assert shop.done == []


async def test_who_has_the_parcel_is_checked_even_after_a_new_booking(shop: Shop) -> None:
    conversation = await shop.start()
    assert await shop.say(conversation, "I already received it") == [HANDOVER]
    assert await shop.say(conversation, "sorry, please deliver tomorrow evening") == [ASK_TOMORROW]
    assert await shop.say(conversation, "yes") == [BOOKED]
    assert (await shop.row(conversation)).handover_reason == "says_they_have_it"


async def test_anything_else_is_acknowledged_once_for_each_handover(shop: Shop) -> None:
    conversation = await not_understood(shop)
    assert await shop.say(conversation, "hello?") == [HANDOVER]
    for words in ("hello?", "is anybody there", "x" * 600, "", "yes"):
        assert await shop.say(conversation, words) == []
    await shop.say(conversation, "please deliver tomorrow evening")
    assert await shop.say(conversation, "talk to agent") == [HANDOVER]
    assert await shop.say(conversation, "hello?") == [HANDOVER]
    assert await shop.say(conversation, "hello?") == []


async def test_a_long_message_after_a_handover_is_acknowledged_too(shop: Shop) -> None:
    conversation = await not_understood(shop)
    assert await shop.say(conversation, "bla " * 200) == [HANDOVER]


async def test_when_the_courier_is_unclear_only_a_person_can_go_on(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.LOST_RESPONSE))
    assert await shop.say(conversation, "yes") == [RECEIVED]
    await shop.worker(passes=15)
    shop.faults()
    unclear = said("courier_unclear")
    assert await shop.say(conversation, "tomorrow morning") == [unclear, HANDOVER]
    assert await shop.say(conversation, "tomorrow morning please") == []
    assert (await shop.row(conversation)).handover_reason == "courier_unclear"
    assert shop.done == [BOOK_TOMORROW]


async def test_after_a_return_a_change_of_mind_stays_with_a_person(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "cancel it, I never ordered this")
    assert await shop.say(conversation, "yes") == [said("done_return")]
    assert await shop.say(conversation, "bring it tomorrow evening") == [HANDOVER]
    assert await shop.say(conversation, "please bring it tomorrow evening") == [HANDOVER]
    assert await shop.say(conversation, "please bring it tomorrow morning") == []
    assert [op for op, _ in shop.done] == ["rto"]


async def test_a_good_address_solves_what_three_bad_pincodes_began(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await shop.start()
        await shop.say(conversation, ADDRESS_TEXT.replace("400021", "999999"))
        await shop.say(conversation, "999998")
        assert await shop.say(conversation, "999997") == [HANDOVER]
        # A fourth bad one ends where it was, a good one goes on.
        assert await shop.say(conversation, "999996") == [HANDOVER]
        address = ("detail_address", {"address": ", ".join(NEW_ADDRESS.values())})
        assert await shop.say(conversation, ADDRESS_TEXT) == [said(address, "confirm")]
        await shop.say(conversation, "yes")
        assert shop.done == [("address", NEW_ADDRESS)]
        # An address alone books no day, so the case is still open.
        assert (await shop.row(conversation)).handover_reason == "pincode_failures"


async def test_too_many_changes_forbid_a_change_but_not_a_return(shop: Shop) -> None:
    conversation = await shop.start()
    for slot in ("evening", "morning", "afternoon"):
        await shop.say(conversation, f"tomorrow {slot}")
        await shop.say(conversation, "yes")
    assert await shop.say(conversation, "tomorrow evening") == [HANDOVER]
    assert await shop.say(conversation, "tomorrow evening please") == [HANDOVER]
    assert await shop.say(conversation, "please, tomorrow evening") == []
    assert await shop.say(conversation, "cancel the order") == [said("detail_return", "confirm")]
    assert len(shop.done) == 3


# --- the desk ----------------------------------------------------------------------------


async def test_the_bot_is_silent_as_soon_as_a_person_holds_it(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    assert await shop.chat(chat, "talk to agent") == [HANDOVER]
    assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    for words in ("tomorrow evening", "hello?", "x" * 600):
        assert await shop.chat(chat, words) == []


async def test_everything_that_is_new_moves_the_conversation_up(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    seen = [(await shop.row(chat)).updated_at]

    async def moved() -> bool:
        seen.append((await shop.row(chat)).updated_at)
        return seen[-1] > seen[-2]

    await shop.chat(chat, "hello")
    assert await moved()
    await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    assert await moved()
    await shop.chat(chat, "are you there?")
    assert await moved()
    await shop.engine.say_as_person(chat, user, "Yes, I am here.", "h1")
    assert await moved()
    await shop.chat(chat, "STOP")
    assert await moved()


async def test_an_admin_can_free_a_conversation_that_somebody_else_holds(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    holder, admin = await shop.add_user(tenant), await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    version = (await shop.row(chat)).version
    assert await shop.engine.give_back(chat, admin, version, as_admin=True) is False
    await shop.engine.take_over(chat, holder, version)
    version = (await shop.row(chat)).version
    assert await shop.engine.give_back(chat, admin, version) is False
    assert await shop.engine.give_back(chat, admin, version - 1, as_admin=True) is False
    assert await shop.engine.give_back(chat, admin, version, as_admin=True)
    row = await shop.row(chat)
    assert (row.holder, row.held_by) == ("bot", None)
    assert await shop.chat(chat, "tomorrow evening") == [ASK_TOMORROW]


async def test_nobody_can_take_over_what_is_closed_or_stopped(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    old = await shop.open_chat(tenant)
    client = await shop.engine.couriers.client_for(tenant)
    assert client
    event = (await client.get_ndr(shop.awb)).model_copy(update={"ndr_id": "NDRSIM2"})
    new = await shop.engine.start(tenant, event, channel=Channel.WEB_CHAT, source=NdrSource.POLL)
    assert await shop.engine.take_over(old, user, (await shop.row(old)).version) is False
    chat = new.conversation_id
    await shop.chat(chat, "STOP")
    assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version) is False


async def test_a_repeated_message_of_a_person_is_known_whoever_holds_it_now(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    await shop.engine.say_as_person(chat, user, "Hello", "h1")
    await shop.engine.give_back(chat, user, (await shop.row(chat)).version)
    await shop.engine.say_as_person(chat, user, "Hello", "h1")
    with pytest.raises(NotYours):
        await shop.engine.say_as_person(chat, user, "Hello again", "h2")
    await shop.chat(chat, "STOP")
    await shop.engine.say_as_person(chat, user, "Hello", "h1")
    with pytest.raises(OptedOut):
        await shop.engine.say_as_person(chat, user, "Hello again", "h2")
    mine = Message.conversation_id == chat
    assert await shop.count(Message, mine, Message.author == "human") == 1


async def test_after_a_stop_nobody_has_to_answer_any_more(shop: Shop) -> None:
    conversation = await shop.start()
    assert await shop.say(conversation, "talk to agent") == [HANDOVER]
    assert await shop.say(conversation, "STOP") == [said("opted_out")]
    row = await shop.row(conversation)
    assert (row.lifecycle, row.handover_reason) == ("opted_out", None)
    [event] = [e for e in await shop.events(conversation) if e.kind == "handover_resolved"]
    assert event.data == {"reason": "asked_for_human"}


async def test_a_stop_that_the_courier_refused_can_be_looked_at_and_closed(shop: Shop) -> None:
    tenant = await shop.our_tenant()
    user = await shop.add_user(tenant)
    chat = await shop.open_chat(tenant)
    await shop.chat(chat, "STOP")
    async with session_factory(shop.db).begin() as session:
        (await session.get_one(Conversation, chat)).handover_reason = "courier_refused"
    said_before = await shop.bot_texts(chat)

    assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
    with pytest.raises(OptedOut):
        await shop.engine.say_as_person(chat, user, "Hello", "h1")
    assert await shop.engine.give_back(chat, user, (await shop.row(chat)).version)
    row = await shop.row(chat)
    assert (row.lifecycle, row.holder, row.handover_reason) == ("opted_out", "bot", None)
    assert await shop.bot_texts(chat) == said_before
    assert await shop.engine.take_over(chat, user, row.version) is False


async def test_a_stop_about_another_parcel_leaves_no_case_that_nobody_can_close(
    shop: Shop,
) -> None:
    tenant = await shop.our_tenant(scope="person")
    user = await shop.add_user(tenant)
    waiting = await shop.open_chat(tenant)
    other = await shop.open_chat(tenant, shop.new_shipment(phone="+91 90000 00001"))
    assert await shop.chat(waiting, "talk to agent") == [HANDOVER]
    await shop.chat(other, "STOP")
    assert (await shop.row(waiting)).handover_reason == "asked_for_human"

    assert await shop.engine.take_over(waiting, user, (await shop.row(waiting)).version)
    with pytest.raises(OptedOut):
        await shop.engine.say_as_person(waiting, user, "Hello", "h1")
    assert await shop.engine.give_back(waiting, user, (await shop.row(waiting)).version)
    assert (await shop.row(waiting)).handover_reason is None
