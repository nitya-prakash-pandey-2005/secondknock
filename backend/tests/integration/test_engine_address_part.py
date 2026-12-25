"""One part of the address, from the courier's remark to the courier's record, over the real API."""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    ABOUT,
    Shop,
    dump,
    open_shop,
    said,
)
from secondknock.contracts import Language
from secondknock.db.engine import session_factory
from secondknock.db.models import Message, NdrEvent

STREET, PINCODE, NEW_PINCODE = "Flat 1, Example Street", "560038", "400021"


@pytest.fixture
async def shop(engine: AsyncEngine, database_url: str) -> AsyncIterator[Shop]:
    async with open_shop(engine, database_url) as shop:
        yield shop


async def opened(shop: Shop, remark: str) -> tuple[str, str, str]:
    """A failed attempt with this remark: its number, the conversation and our first message."""
    awb = shop.new_shipment(reason_code="ADDRESS_ISSUE", courier_remark=remark, language="en")
    answer = await shop.post_start(awb)
    assert answer.status_code == 200, answer.text
    return awb, answer.json()["conversation_id"], answer.json()["messages"][0]["text"]


async def everything_we_sent(shop: Shop, conversation: str) -> str:
    query = select(Message.text).where(
        Message.conversation_id == conversation, Message.author == "bot"
    )
    async with session_factory(shop.db)() as session:
        return "\n".join(await session.scalars(query))


async def test_only_the_pincode_is_asked_and_the_whole_address_is_saved(shop: Shop) -> None:
    awb, conversation, first = await opened(shop, "Pincode mismatch")
    assert first == said(ABOUT, "open_address_pincode")

    asked = await shop.say(conversation, NEW_PINCODE)
    assert asked == [said(("detail_address_part", {"address": NEW_PINCODE}), "confirm")]
    assert shop.done_for(awb) == []

    await shop.say(conversation, "yes")
    assert shop.done_for(awb) == [("address", {"line1": STREET, "pincode": NEW_PINCODE})]
    # Whoever holds the phone learns nothing that they did not type.
    sent = await everything_we_sent(shop, conversation)
    assert "Example Street" not in sent
    assert PINCODE not in sent


@pytest.mark.parametrize(
    ("remark", "first", "answer", "saved"),
    [
        ("Address incomplete, house number missing", "open_address_house", "302",
         {"line1": "302, Example Street", "pincode": PINCODE}),
        ("Could not locate, landmark needed", "open_address_landmark", "near City Mall",
         {"line1": STREET, "landmark": "City Mall", "pincode": PINCODE}),
        ("Something else at the door", "open_address", "baaki sab same hai, bas pincode 400021",
         {"line1": STREET, "pincode": NEW_PINCODE}),
    ],
)  # fmt: skip
async def test_each_part_survives_a_new_process_between_the_messages(
    shop: Shop, remark: str, first: str, answer: str, saved: dict[str, str]
) -> None:
    awb, conversation, opening = await opened(shop, remark)
    assert opening == said(ABOUT, first)
    shop.restart()
    await shop.say(conversation, answer)
    shop.restart()
    await shop.say(conversation, "yes")
    assert shop.done_for(awb) == [("address", saved)]


async def test_a_part_that_they_name_first_and_send_later(shop: Shop) -> None:
    awb, conversation, _ = await opened(shop, "Could not locate, landmark needed")
    asked = await shop.say(conversation, "pincode galat hai")
    assert asked == [said("ask_only_pincode", language=Language.HINGLISH)]
    shop.restart()
    await shop.say(conversation, NEW_PINCODE)
    await shop.say(conversation, "yes")
    assert shop.done_for(awb) == [("address", {"line1": STREET, "pincode": NEW_PINCODE})]


async def test_repeating_the_part_beside_the_yes_is_a_yes(shop: Shop) -> None:
    awb, conversation, _ = await opened(shop, "Pincode mismatch")
    await shop.say(conversation, NEW_PINCODE)
    shop.restart()
    await shop.say(conversation, f"yes, {NEW_PINCODE} is right")
    assert [name for name, _ in shop.done_for(awb)] == ["address"]


async def test_a_pincode_that_the_courier_does_not_serve_is_never_written(shop: Shop) -> None:
    awb, conversation, _ = await opened(shop, "Pincode mismatch")
    refused = await shop.say(conversation, "999999")
    assert refused == [said(("pincode_not_served", {"pincode": "999999"}))]
    await shop.say(conversation, "yes")
    assert shop.done_for(awb) == []


async def test_the_text_of_the_remark_is_not_kept(shop: Shop) -> None:
    """It is free text from the door: it can hold a name or a phone number."""
    _, conversation, _ = await opened(shop, "Pincode mismatch, call Canary 9000000077")
    event = (await shop.row(conversation)).ndr_event_id
    async with session_factory(shop.db)() as session:
        assert (await session.get_one(NdrEvent, event)).remark == "wrong_pincode"
    kept = await dump(shop.db)
    assert "Canary" not in kept
    assert "9000000077" not in kept


async def test_a_new_place_survives_a_new_process(shop: Shop) -> None:
    """The office must never get the street or the pincode of the home."""
    awb, conversation, _ = await opened(shop, "Pincode mismatch")
    assert await shop.say(conversation, "send it to my office") == [said("ask_address")]
    shop.restart()
    assert await shop.say(conversation, NEW_PINCODE) == [said("ask_house")]
    shop.restart()
    await shop.say(conversation, "Flat 9, Rose Villa, Hill Road")
    await shop.say(conversation, "yes")
    office = {"line1": "Flat 9, Rose Villa, Hill Road", "pincode": NEW_PINCODE}
    assert shop.done_for(awb) == [("address", office)]
