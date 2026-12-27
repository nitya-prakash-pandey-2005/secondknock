"""A tester reads the conversation that they started through the test hooks.

They have no login. The random ID that the hook returned is all they need, and it opens this one
conversation, with the same words hidden as for a guest of the desk.
"""

import json
import uuid
from collections.abc import AsyncIterator
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import ADDRESS_TEXT, START, Shop, open_shop
from secondknock.api.app import create_app
from secondknock.db.engine import session_factory
from secondknock.db.models import Channel, NdrSource, Tenant

NOBODY = "A" * 43
HIDDEN = "•••"


@pytest.fixture
async def shop(engine: AsyncEngine, database_url: str) -> AsyncIterator[Shop]:
    async with open_shop(engine, database_url, customer_name="Meenakshi Example") as shop:
        yield shop


async def look(shop: Shop, conversation_id: str) -> dict[str, Any]:
    answer = await shop.browser.get(f"{START}/{conversation_id}")
    assert answer.status_code == 200, answer.text
    found: dict[str, Any] = answer.json()
    return found


async def test_it_shows_the_messages_the_understanding_the_events_and_the_proof(
    shop: Shop,
) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    await shop.say(conversation, "yes")
    found = await look(shop, conversation)
    assert [m["author"] for m in found["messages"]] == ["bot", "customer", "bot", "customer", "bot"]
    assert [m["text"] for m in found["messages"] if m["author"] == "customer"] == [
        "tomorrow evening",
        "yes",
    ]
    assert found["awb"] == shop.awb
    assert (found["facts"]["on_date"], found["facts"]["slot"]) == ("2026-12-22", "evening")
    kinds = [event["kind"] for event in found["timeline"]]
    assert kinds[0] == "conversation_started"
    assert "write_settled" in kinds
    (receipt,) = found["receipts"]
    assert (receipt["op"], receipt["state"]) == ("reattempt", "settled")
    assert receipt["customer_words"] == "yes"
    assert receipt["courier_confirmed_at"]


async def test_it_hides_what_a_guest_of_the_desk_may_not_see(shop: Shop) -> None:
    awb = shop.new_shipment(reason_code="ADDRESS_ISSUE", customer_name="Meenakshi Example")
    conversation = await shop.start(awb)
    await shop.say(conversation, ADDRESS_TEXT)
    await shop.say(conversation, "yes")
    await shop.say(conversation, "call me on 9000000001")
    found = await look(shop, conversation)
    assert found["customer_name"] == f"M{HIDDEN}"
    assert found["facts"]["line1"] == found["facts"]["pincode"] == HIDDEN
    assert found["receipts"][0]["wanted"]["line1"] == HIDDEN
    shown = json.dumps(found, ensure_ascii=False)
    private = (shop.api_key, conversation, "9000000001", "Meenakshi", "Example Heights", "400021")
    # The street and pincode that the courier had before.
    for word in (*private, "Example Street", "560038"):
        assert word not in shown


async def open_as(shop: Shop, kind: str, channel: Channel) -> str:
    """A conversation about the same parcel that did not come through the hooks."""
    engine = shop.engine
    if kind == "evaluation":
        tenant_id = await engine.couriers.admit(await engine.couriers.visitor(shop.api_key))
    else:
        async with session_factory(shop.db).begin() as session:
            tenant = Tenant(id=uuid.uuid4(), kind=kind, opt_out_scope="person")
            session.add(tenant)
        tenant_id = tenant.id
    client = await engine.couriers.client_for(tenant_id)
    assert client
    event = await client.get_ndr(shop.awb)
    started = await engine.start(tenant_id, event, channel=channel, source=NdrSource.SANDBOX)
    return started.conversation_id


@pytest.mark.parametrize(
    ("kind", "channel"),
    [
        ("demo", Channel.WEB_CHAT),
        ("demo", Channel.EVALUATION),
        ("pilot", Channel.WEB_CHAT),
        ("pilot", Channel.EVALUATION),
        ("evaluation", Channel.WEB_CHAT),
    ],
)
async def test_a_conversation_that_did_not_come_from_the_hooks_never_opens(
    shop: Shop, kind: str, channel: Channel
) -> None:
    conversation = await open_as(shop, kind, channel)
    # It is there, and it is not shown.
    row = await shop.row(conversation)
    refused = await shop.browser.get(f"{START}/{conversation}")
    unknown = await shop.browser.get(f"{START}/{NOBODY}")
    assert refused.status_code == 404
    assert refused.json() == unknown.json()
    # Neither does the name that the desk uses for it.
    assert (await shop.browser.get(f"{START}/{row.ref}")).json() == unknown.json()


async def test_every_other_id_gets_the_same_answer(shop: Shop) -> None:
    conversation = await shop.start()
    ref = (await look(shop, conversation))["ref"]
    wrong = [
        NOBODY,
        "x",
        ref,
        shop.awb,
        conversation[:-1],
        f"{conversation}A",
        f"{conversation}%0A",
    ]
    wrong += ["%00", f"{conversation[:-1]}%00", "%27%20OR%201=1", "%E0%A4%95" * 43]
    answers = [await shop.browser.get(f"{START}/{one}") for one in wrong]
    assert [answer.status_code for answer in answers] == [404] * len(wrong)
    assert {answer.text for answer in answers} == {answers[0].text}


async def test_it_does_not_exist_unless_it_is_switched_on(shop: Shop) -> None:
    conversation = await shop.start()
    api = create_app(shop.settings.model_copy(update={"eval_enabled": False}))
    transport = httpx.ASGITransport(api)
    async with (
        api.router.lifespan_context(api),
        httpx.AsyncClient(transport=transport, base_url="http://api.test") as browser,
    ):
        answer = await browser.get(f"{START}/{conversation}")
    assert answer.status_code == 404


async def test_reading_changes_nothing_and_the_hooks_go_on(shop: Shop) -> None:
    conversation = await shop.start()
    before = await shop.row(conversation)
    first = await look(shop, conversation)
    assert await look(shop, conversation) == first
    after = await shop.row(conversation)
    assert (after.version, after.updated_at) == (before.version, before.updated_at)
    for path in ("takeover", "return", "actions", "number"):
        answer = await shop.browser.post(f"{START}/{conversation}/{path}", json={})
        assert answer.status_code == 404
    assert (await shop.browser.get(START)).status_code == 405
    assert await shop.say(conversation, "tomorrow evening")


async def test_it_has_the_limit_and_the_door_of_the_public_chat(shop: Shop) -> None:
    address = f"{START}/{NOBODY}"
    foreign = await shop.browser.get(address, headers={"Sec-Fetch-Site": "cross-site"})
    assert foreign.status_code == 403
    reads = [(await shop.browser.get(address)).status_code for _ in range(301)]
    assert reads == [404] * 300 + [429]
    refused = await shop.browser.get(address)
    assert refused.json()["error"]["code"] == "slow_down"
    assert int(refused.headers["Retry-After"]) > 0
