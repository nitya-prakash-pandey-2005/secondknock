"""The customer's chat over HTTP, against the simulated courier."""

import asyncio
import re
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from functools import partial
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    ABOUT,
    BOOK_TOMORROW,
    BOOKED,
    TOMORROW,
    said,
)
from integration.outbox_support import always, failing
from integration.worker_support import Office, open_office
from secondknock.api.chat import _Limits
from secondknock.channels.visitor import Visitors
from secondknock.contracts import Language, Reason
from secondknock.conversation.engine import Engine
from secondknock.db.models import Channel, Conversation, NdrEvent, NdrSource
from secondknock.ingest.intake import VISITOR_NAMES
from tms_simulator.faults import Fault, Operation

type OpenOffice = Callable[..., AbstractAsyncContextManager[Office]]
CHAT = "/api/chat"
NOBODY = "A" * 43


@pytest.fixture
def offices(engine: AsyncEngine, database_url: str) -> OpenOffice:
    return partial(open_office, engine, database_url)


@pytest.fixture
async def office(offices: OpenOffice) -> AsyncIterator[Office]:
    async with offices() as office:
        yield office


def new_chat(reason: str = "CUSTOMER_NOT_REACHABLE", language: str = "en") -> dict[str, str]:
    return {"reason": reason, "language": language, "client_request_id": str(uuid.uuid4())}


async def open_chat(office: Office, **options: str) -> dict[str, Any]:
    answer = await office.shop.browser.post(CHAT, json=new_chat(**options))
    assert answer.status_code == 201, answer.text
    chat: dict[str, Any] = answer.json()
    return chat


async def send(office: Office, chat_id: str, text: str, key: str | None = None) -> httpx.Response:
    body = {"text": text, "client_message_id": key or str(uuid.uuid4())}
    return await office.shop.browser.post(f"{CHAT}/{chat_id}/messages", json=body)


async def say(office: Office, chat_id: str, text: str, key: str | None = None) -> dict[str, Any]:
    answer = await send(office, chat_id, text, key)
    assert answer.status_code == 200, answer.text
    chat: dict[str, Any] = answer.json()
    return chat


def code(answer: httpx.Response) -> tuple[int, str]:
    return answer.status_code, answer.json()["error"]["code"]


def restart(office: Office) -> None:
    """A new API process: nothing that was only in memory is left."""
    office.shop.restart()
    office.shop.api.state.visitors = Visitors(office.shop.api.state.engine)
    office.shop.api.state.chat_limits = _Limits()


# --- the shape, and a whole conversation ---------------------


async def test_a_visitor_opens_a_chat(office: Office) -> None:
    before = set(office.courier_shipments)
    chat = await open_chat(office, reason="ADDRESS_ISSUE", language="ta")
    (awb,) = set(office.courier_shipments) - before
    message = chat["messages"][0]
    assert chat == {
        "id": chat["id"],
        "awb": awb,
        "ended": False,
        "messages": [
            {
                "seq": message["seq"],
                "author": "bot",
                "text": said(ABOUT, "open_address", language=Language.TA),
                "at": message["at"],
                "client_message_id": None,
                "spoken": False,
            }
        ],
        "courier": {
            "status": "NDR",
            "next_attempt_date": None,
            "next_attempt_slot": None,
            "opted_out": False,
        },
        "call": None,
        # There is no key for the speech service here.
        "can_call": False,
        # And no key for a bot.
        "telegram": "off",
        # And no account at Twilio.
        "whatsapp": "off",
    }
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", chat["id"])
    assert datetime.fromisoformat(message["at"]).utcoffset() is not None
    (row,) = await office.conversations()
    assert (row.id, row.simulated) == (chat["id"], False)


@pytest.mark.parametrize("reason", Reason)
async def test_every_reason_can_be_tried(office: Office, reason: Reason) -> None:
    chat = await open_chat(office, reason=reason.value, language="hinglish")
    assert (await office.shop.row(chat["id"])).reason == reason
    assert len(chat["messages"]) == 1


async def test_a_booking_is_in_the_answer_after_the_courier_has_it(office: Office) -> None:
    chat = await open_chat(office)
    asked = await say(office, chat["id"], "tomorrow evening", "m1")
    assert [m["author"] for m in asked["messages"]] == ["bot", "customer", "bot"]
    assert [m["client_message_id"] for m in asked["messages"]] == [None, "m1", None]
    booked = await say(office, chat["id"], "yes")
    assert office.shop.done_for(chat["awb"]) == [BOOK_TOMORROW]
    assert booked["messages"][-1]["text"] == BOOKED
    assert booked["courier"] == {
        "status": "REATTEMPT_SCHEDULED",
        "next_attempt_date": TOMORROW["date"],
        "next_attempt_slot": TOMORROW["slot"],
        "opted_out": False,
    }
    assert booked["ended"] is False


async def test_reading_costs_no_courier_call_and_shows_the_same(office: Office) -> None:
    chat = await open_chat(office)
    after = await say(office, chat["id"], "tomorrow evening")
    office.calls.clear()
    for _ in range(20):
        answer = await office.shop.browser.get(f"{CHAT}/{chat['id']}")
        assert (answer.status_code, answer.json()) == (200, after)
    assert office.calls == []


async def test_the_words_of_a_person_are_shown(office: Office) -> None:
    chat = await open_chat(office)
    engine, user = office.shop.engine, await office.shop.add_user(office.tenant_id)
    assert await engine.take_over(chat["id"], user, (await office.shop.row(chat["id"])).version)
    await engine.say_as_person(chat["id"], user, "Hello, this is the desk.", "desk-1")
    answer = (await office.shop.browser.get(f"{CHAT}/{chat['id']}")).json()
    last = answer["messages"][-1]
    assert (last["author"], last["text"]) == ("human", "Hello, this is the desk.")
    assert (last["client_message_id"], answer["ended"]) == ("desk-1", False)


async def test_no_phone_number_in_any_answer(office: Office) -> None:
    chat = await open_chat(office)
    answers = [await send(office, chat["id"], text) for text in ("hello", "tomorrow", "STOP")]
    assert all("900000000" not in answer.text for answer in answers)


# --- the end ----------------------------------------------------------------------------------


async def test_stop_ends_the_chat(office: Office) -> None:
    chat = await open_chat(office)
    ended = await say(office, chat["id"], "STOP")
    assert (ended["ended"], ended["courier"]["opted_out"]) == (True, True)
    again = await say(office, chat["id"], "hello?")
    assert [m["text"] for m in again["messages"] if m["author"] == "bot"] == [
        m["text"] for m in ended["messages"] if m["author"] == "bot"
    ]


async def test_a_chat_that_a_newer_one_has_replaced(office: Office) -> None:
    chat = await open_chat(office)
    event = await office.event(chat["awb"])
    newer = event.model_copy(update={"ndr_id": "NDRTEST2"})
    await office.worker.engine.start(
        office.tenant_id, newer, channel=Channel.WEB_CHAT, source=NdrSource.POLL
    )
    old = (await office.shop.browser.get(f"{CHAT}/{chat['id']}")).json()
    assert old["ended"] is True
    assert code(await send(office, chat["id"], "tomorrow")) == (409, "conversation_ended")


# --- the same request again ---------------------


async def test_the_same_message_id_sends_nothing_twice(offices: OpenOffice) -> None:
    async with offices(real_time=True) as office:
        chat = await open_chat(office)
        await say(office, chat["id"], "tomorrow evening", "m1")
        answers = await asyncio.gather(*(say(office, chat["id"], "yes", "m2") for _ in range(4)))
        later = await say(office, chat["id"], "yes", "m2")
        assert len(later["messages"]) == 5
        assert all(answer["messages"][-1] == later["messages"][-1] for answer in answers)
        assert [op for op, _ in office.shop.done_for(chat["awb"])] == ["reattempt"]


async def test_the_same_request_id_makes_one_shipment(offices: OpenOffice) -> None:
    async with offices(real_time=True) as office:
        before = len(office.courier_shipments)
        body = new_chat()
        first = await asyncio.gather(*(office.shop.browser.post(CHAT, json=body) for _ in range(5)))
        restart(office)
        first.append(await office.shop.browser.post(CHAT, json=body | {"reason": "OTHER"}))
        assert {answer.status_code for answer in first} == {201}
        assert all(answer.json() == first[0].json() for answer in first)
        assert len(office.courier_shipments) == before + 1
        assert len(await office.conversations()) == 1


@pytest.mark.parametrize("new_process", [False, True])
async def test_a_start_that_failed_half_way_goes_on_with_its_shipment(
    office: Office, new_process: bool
) -> None:
    before = set(office.courier_shipments)
    body = new_chat()
    office.shop.faults(always(Fault.ERROR_BEFORE, Operation.SHIPMENT))
    failed = await office.shop.browser.post(CHAT, json=body)
    assert code(failed) == (503, "courier_unavailable")
    office.shop.faults()
    if new_process:
        restart(office)
    answer = await office.shop.browser.post(CHAT, json=body)
    assert answer.status_code == 201
    assert set(office.courier_shipments) - before == {answer.json()["awb"]}


async def test_a_shipment_whose_answer_was_lost_is_no_silent_customer(office: Office) -> None:
    before = set(office.courier_shipments)
    office.shop.faults(failing(Fault.ERROR_AFTER, [1], Operation.CREATE_NDR))
    chat = await open_chat(office)
    # The courier made the first one too, but we never heard of it.
    made = set(office.courier_shipments) - before
    assert len(made) == 2
    await office.worker.newest()
    await office.worker.sweep()
    assert await office.started_awbs() & made == {chat["awb"]}


# As on 26 December 2026: for hours the sandbox answered every write with 500, and could be read.
TAKES_NOTHING = always(
    Fault.ERROR_BEFORE,
    Operation.CREATE_NDR,
    Operation.ADDRESS,
    Operation.PREPAID,
    Operation.REATTEMPT,
    Operation.RTO,
    Operation.OPT_OUT,
)


async def test_a_visitor_can_chat_while_the_courier_takes_nothing_new(office: Office) -> None:
    waiting = office.add_old(3)
    office.shop.faults(TAKES_NOTHING)
    chat = await open_chat(office, language="hinglish")
    assert chat["awb"] in waiting
    await say(office, chat["id"], "kal shaam ko bhej do")
    answer = await say(office, chat["id"], "haan")
    # Received, and not yet booked: nobody says it is done before the courier has it.
    assert answer["messages"][-1]["text"] == said("received", language=Language.HINGLISH)
    assert (answer["courier"]["status"], office.shop.done_for(chat["awb"])) == ("NDR", [])

    office.shop.faults()
    await office.shop.worker(passes=2)
    assert office.shop.done_for(chat["awb"]) == [BOOK_TOMORROW]
    booked = await office.shop.browser.get(f"{CHAT}/{chat['id']}")
    done = said(("done_reattempt", TOMORROW), language=Language.HINGLISH)
    assert booked.json()["messages"][-1]["text"] == done


async def test_a_failure_that_waited_has_no_made_up_person_and_no_made_up_time(
    office: Office,
) -> None:
    office.add_old(1)
    office.shop.faults(TAKES_NOTHING)
    chat = await open_chat(office)
    row = await office.shop.row(chat["id"])
    async with office.shop.api.state.sessions() as session:
        event = await session.get_one(NdrEvent, row.ndr_event_id)
        assert (event.attempted_at, event.source) == (None, NdrSource.SANDBOX)
    assert (await office.shop.shipment(chat["id"])).customer_name in VISITOR_NAMES


async def test_two_visitors_never_share_a_failure_that_waits(offices: OpenOffice) -> None:
    async with offices(real_time=True) as office:
        waiting = office.add_old(3)
        office.shop.faults(TAKES_NOTHING)
        chats = await asyncio.gather(*(open_chat(office) for _ in range(3)))
        assert {chat["awb"] for chat in chats} == set(waiting)
        assert len({chat["id"] for chat in chats}) == 3
        # And nothing is left for a fourth.
        answer = await office.shop.browser.post(CHAT, json=new_chat())
        assert code(answer) == (503, "courier_unavailable")


async def test_the_failure_that_waits_has_the_reason_of_the_visitor(office: Office) -> None:
    office.add_old(3)
    office.shop.faults(TAKES_NOTHING)
    answer = await office.shop.browser.post(CHAT, json=new_chat(reason="ADDRESS_ISSUE"))
    assert code(answer) == (503, "courier_unavailable")


async def test_the_same_request_finds_the_same_failure_again(office: Office) -> None:
    office.add_old(3)
    office.shop.faults(TAKES_NOTHING)
    body = new_chat(language="ta")
    first = (await office.shop.browser.post(CHAT, json=body)).json()
    restart(office)
    assert (await office.shop.browser.post(CHAT, json=body)).json() == first
    assert len(await office.conversations()) == 1


async def test_polling_finds_the_visitor_s_shipment_before_or_after(
    office: Office, monkeypatch: pytest.MonkeyPatch
) -> None:
    chat = await open_chat(office)
    await office.worker.newest()
    await office.worker.sweep()
    assert [c.id for c in await office.conversations(chat["awb"])] == [chat["id"]]

    start = Engine.start

    async def poll_first(self: Engine, *args: Any, **options: Any) -> Any:
        if self is office.shop.engine:
            await office.worker.newest()
        return await start(self, *args, **options)

    monkeypatch.setattr(Engine, "start", poll_first)
    second = await open_chat(office)
    rows = await office.conversations(second["awb"])
    assert [(row.id, row.closed_at) for row in rows] == [(second["id"], None)]
    assert len(second["messages"]) == 1


async def test_polling_at_the_same_moment(offices: OpenOffice) -> None:
    async with offices(real_time=True) as office:
        chats = await asyncio.gather(
            *(open_chat(office) for _ in range(3)),
            *(office.new_worker().newest() for _ in range(3)),
        )
        for chat in chats[:3]:
            assert chat
            (row,) = await office.conversations(chat["awb"])
            assert (row.id, row.simulated) == (chat["id"], False)
            assert len(await office.messages(row.id)) == 1


# --- limits and refusals ---------------------


def browser_at(office: Office, address: str) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(
        office.shop.api, raise_app_exceptions=False, client=(address, 1234)
    )
    return httpx.AsyncClient(transport=transport, base_url="http://api.test")


async def test_thirty_new_chats_an_hour_for_each_address(office: Office) -> None:
    bodies = [new_chat() for _ in range(31)]
    async with browser_at(office, "192.0.2.1") as one, browser_at(office, "192.0.2.2") as other:
        assert office.shop.time
        for number, body in enumerate(bodies[:30], start=1):
            started = await one.post(CHAT, json=body)
            assert started.status_code == 201, started.text
            if number % 10 == 0:
                # The courier has a limit for each minute, and the clock of a test stands still.
                office.shop.time.clock.advance(60)
        refused = await one.post(CHAT, json=bodies[30])
        assert code(refused) == (429, "slow_down")
        assert 0 < int(refused.headers["Retry-After"]) <= 3600
        # An answer that got lost is not a new chat.
        assert (await one.post(CHAT, json=bodies[29])).status_code == 201
        assert (await other.post(CHAT, json=bodies[30])).status_code == 201
        office.shop.time.clock.advance(3600)
        assert (await one.post(CHAT, json=new_chat())).status_code == 201


async def test_messages_and_reading_have_their_own_limits(office: Office) -> None:
    async with browser_at(office, "192.0.2.1") as browser:
        body = {"text": "hello", "client_message_id": "m"}
        found = [
            (await browser.post(f"{CHAT}/{NOBODY}/messages", json=body)).status_code
            for _ in range(31)
        ]
        assert found == [404] * 30 + [429]
        # The page reads 15 times a minute, and a whole office shares an address.
        reads = [(await browser.get(f"{CHAT}/{NOBODY}")).status_code for _ in range(301)]
        assert reads == [404] * 300 + [429]


@pytest.mark.parametrize("chat_id", [NOBODY, "x", "%00", "A" * 5_000, "%F0%9F%98%80"])
async def test_an_unknown_id_answers_404(office: Office, chat_id: str) -> None:
    read = await office.shop.browser.get(f"{CHAT}/{chat_id}")
    assert code(read) == (404, "unknown_conversation")
    assert code(await send(office, chat_id, "hello")) == (404, "unknown_conversation")


async def test_an_evaluator_s_conversation_is_not_in_the_chat(office: Office) -> None:
    conversation = await office.shop.start()
    answer = await office.shop.browser.get(f"{CHAT}/{conversation}")
    assert code(answer) == (404, "unknown_conversation")
    assert code(await send(office, conversation, "STOP")) == (404, "unknown_conversation")


@pytest.mark.parametrize("path", [CHAT, f"{CHAT}/{NOBODY}/messages"])
async def test_json_from_our_own_page_only(office: Office, path: str) -> None:
    content = '{"reason": "OTHER", "language": "en"}'
    for kind in ("text/plain", "application/x-www-form-urlencoded"):
        headers = {"Content-Type": kind}
        answer = await office.shop.browser.post(path, content=content, headers=headers)
        assert code(answer) == (415, "json_only")
    foreign = {"Sec-Fetch-Site": "cross-site"}
    answer = await office.shop.browser.post(path, json=new_chat(), headers=foreign)
    assert code(answer) == (403, "cross_site")
    assert office.calls == []


async def test_a_session_cookie_changes_nothing(office: Office) -> None:
    headers = {"Cookie": "__Host-secondknock=whatever", "Sec-Fetch-Site": "same-origin"}
    answer = await office.shop.browser.post(CHAT, json=new_chat(), headers=headers)
    assert answer.status_code == 201
    assert "set-cookie" not in answer.headers


@pytest.mark.parametrize(
    "change",
    [{"reason": "canary"}, {"language": "canary"}, {"client_request_id": "canary"}, {"canary": 1}],
)
async def test_a_wrong_request_is_refused_without_an_echo(
    office: Office, change: dict[str, Any]
) -> None:
    answer = await office.shop.browser.post(CHAT, json=new_chat() | change)
    assert code(answer) == (422, "invalid_request")
    assert "canary" not in answer.text
    assert office.calls == []


async def test_a_very_long_message_is_asked_to_be_shorter(office: Office) -> None:
    chat = await open_chat(office)
    answer = await say(office, chat["id"], "x" * 501)
    assert answer["messages"][-1]["text"] == said("message_too_long")
    assert code(await send(office, chat["id"], "x" * 10_001)) == (422, "invalid_request")


@pytest.mark.parametrize("key", [{}, {"client_message_id": None}, {"client_message_id": ""}])
async def test_a_message_needs_an_id(office: Office, key: dict[str, Any]) -> None:
    """The worker finds an unanswered message again only if it has one."""
    chat = await open_chat(office)
    path = f"{CHAT}/{chat['id']}/messages"
    answer = await office.shop.browser.post(path, json={"text": "tomorrow"} | key)
    assert code(answer) == (422, "invalid_request")
    after = (await office.shop.browser.get(f"{CHAT}/{chat['id']}")).json()
    assert after["messages"] == chat["messages"]


async def test_no_demo_no_chat(office: Office) -> None:
    settings = office.shop.settings
    settings.tms_api_key = SecretStr("")
    assert code(await office.shop.browser.post(CHAT, json=new_chat())) == (503, "chat_unavailable")
    await office.shop.our_tenant()
    async with office.db.begin() as connection:
        await connection.execute(text("UPDATE tenants SET kind = 'evaluation'"))
    assert code(await office.shop.browser.post(CHAT, json=new_chat())) == (503, "chat_unavailable")
    mine = Conversation.tenant_id == office.tenant_id
    assert await office.shop.count(Conversation, mine) == 0


# --- the tone of a brand ------------------------------------------------------------------


# In the language of the chat, because the bot follows the customer to another one.
IN_THEIR_LANGUAGE = [
    (Language.EN, "tomorrow evening", "yes"),
    (Language.HI, "कल शाम को", "हाँ"),
    (Language.HINGLISH, "kal shaam ko", "haan"),
    (Language.TA, "நாளைக்கு சாயங்காலம்", "ஆமா"),
]


@pytest.mark.parametrize(("language", "wish", "yes"), IN_THEIR_LANGUAGE)
async def test_a_brand_with_the_warm_tone_says_the_same_in_a_friendlier_way(
    office: Office, language: Language, wish: str, yes: str
) -> None:
    await office.add_brand("Test Brand", tone="warm")
    chat = await open_chat(office, language=language.value)
    warm = partial(said, language=language, tone="warm")
    assert chat["messages"][0]["text"] == warm(ABOUT, "open_not_reachable")
    chat = await say(office, chat["id"], wish)
    assert chat["messages"][-1]["text"] == warm(("detail_reattempt", TOMORROW), "confirm")
    chat = await say(office, chat["id"], yes)
    assert chat["messages"][-1]["text"] == warm(("done_reattempt", TOMORROW))
    assert office.shop.done_for(chat["awb"]) == [BOOK_TOMORROW]
