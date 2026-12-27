"""A conversation that goes on in WhatsApp, against a stand-in for Twilio."""

import base64
import hashlib
import hmac
import logging
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, unquote, urlencode

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import ABOUT, BOOK_TOMORROW, BOOKED, STOPPED, TOMORROW, dump, said
from integration.test_chat_api import open_chat, say
from integration.worker_support import Office, open_office
from secondknock.channels.telegram import NOT_OPEN, Telegram
from secondknock.channels.telegram_bot import Bot
from secondknock.channels.whatsapp import MOST_TRIES, RETRY_SECONDS, Outbox
from secondknock.config import Settings
from secondknock.conversation.forget import forget_old
from secondknock.db.engine import session_factory
from secondknock.db.models import TelegramLink
from secondknock.safety.logging import _SafeFormatter
from secondknock.workers.main import JobName, Worker

ACCOUNT, TOKEN = "AC" + "0123456789abcdef" * 2, "canary-twilio-token"
WEBHOOK = "/api/webhooks/whatsapp"
ME, SOMEBODY = 919000000061, 919000000062
OPENING = said(ABOUT, "open_not_reachable")
PROPOSAL = said(("detail_reattempt", TOMORROW), "confirm")


@dataclass
class FakeTwilio:
    sent: list[tuple[int, str]] = field(default_factory=list)
    trouble: list[Callable[[], httpx.Response]] = field(default_factory=list)
    asked: int = 0

    def seen_by(self, number: int) -> list[str]:
        return [text for to, text in self.sent if to == number]

    def answer(self, request: httpx.Request) -> httpx.Response:
        assert request.url.path == f"/2010-04-01/Accounts/{ACCOUNT}/Messages.json"
        self.asked += 1
        if self.trouble:
            return self.trouble.pop(0)()
        body = parse_qs(request.content.decode())
        assert body["From"] == ["whatsapp:+15550100000"]
        self.sent.append((int(body["To"][0].removeprefix("whatsapp:+")), body["Body"][0]))
        return httpx.Response(201, json={"status": "queued"})


def signed(fields: dict[str, str], token: str = TOKEN) -> str:
    text = f"https://shop.test{WEBHOOK}" + "".join(k + fields[k] for k in sorted(fields))
    return base64.b64encode(hmac.new(token.encode(), text.encode(), hashlib.sha1).digest()).decode()


@dataclass
class Post:
    office: Office
    outside: FakeTwilio
    outbox: Outbox
    chat: str = ""
    count: int = 0

    async def bring(
        self, text: str, who: int = ME, key: str | None = None, signature: str | None = None
    ) -> httpx.Response:
        """As Twilio does it."""
        self.count += 1
        fields = {
            "MessageSid": key or f"SM{self.count:032d}",
            "From": f"whatsapp:+{who}",
            "To": "whatsapp:+15550100000",
            "ProfileName": "Canary Name",
            "Body": text,
        }
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if signature != "":
            headers["X-Twilio-Signature"] = signature or signed(fields)
        return await self.office.shop.browser.post(
            WEBHOOK, content=urlencode(fields), headers=headers
        )

    async def write(self, text: str, who: int = ME, key: str | None = None) -> list[str]:
        """What this person reads after it."""
        before = len(self.outside.seen_by(who))
        answer = await self.bring(text, who, key)
        assert answer.status_code == 200, answer.text
        at_once = re.findall(r"<Message>(.*)</Message>", answer.text)
        for _ in range(3):
            await self.outbox.deliver()
        return at_once + self.outside.seen_by(who)[before:]

    async def door(self, chat: str | None = None) -> httpx.Response:
        path = f"/api/chat/{chat or self.chat}/whatsapp"
        return await self.office.shop.browser.post(path, json={})

    async def first_words(self, chat: str | None = None) -> str:
        answer = await self.door(chat)
        assert answer.status_code == 200, answer.text
        start = "https://wa.me/15550100000?text="
        body = answer.json()
        assert (body["join"], body["join_url"]) == ("join two-words", start + "join%20two-words")
        words = unquote(body["url"].removeprefix(start))
        assert re.fullmatch(r"connect [A-Za-z0-9_-]{32}", words)
        return words

    async def connect(self, who: int = ME, chat: str | None = None) -> list[str]:
        return await self.write(await self.first_words(chat), who)

    async def link(self) -> TelegramLink | None:
        async with session_factory(self.office.db)() as session:
            query = select(TelegramLink).where(TelegramLink.conversation_id == self.chat)
            return await session.scalar(query)

    async def page(self) -> dict[str, Any]:
        answer = await self.office.shop.browser.get(f"/api/chat/{self.chat}")
        chat: dict[str, Any] = answer.json()
        return chat

    async def answers(self) -> list[str]:
        return [m["text"] for m in (await self.page())["messages"] if m["author"] != "customer"]

    def later(self, **time: int) -> None:
        assert self.office.shop.time
        self.office.shop.time.clock.advance(timedelta(**time).total_seconds())


@asynccontextmanager
async def open_post(db: AsyncEngine, url: str) -> AsyncIterator[Post]:
    outside = FakeTwilio()
    async with (
        open_office(db, url) as office,
        httpx.AsyncClient(transport=httpx.MockTransport(outside.answer)) as http,
    ):
        twilio = office.shop.api.state.twilio
        assert twilio
        post = Post(office, outside, Outbox(db, office.shop.engine.couriers, twilio, http))
        post.chat = (await open_chat(office))["id"]
        yield post


@pytest.fixture
async def post(
    engine: AsyncEngine, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[Post]:
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", ACCOUNT)
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    monkeypatch.setenv("TWILIO_WHATSAPP_NUMBER", "+1 555 010 0000")
    monkeypatch.setenv("TWILIO_JOIN_WORDS", "two-words")
    monkeypatch.setenv("SITE_ADDRESS", "shop.test")
    async with open_post(engine, database_url) as post:
        yield post


async def test_a_delivery_is_booked_from_whatsapp(post: Post) -> None:
    before = await post.page()
    assert (before["whatsapp"], before["telegram"]) == ("offered", "off")
    assert await post.connect() == [OPENING]
    assert await post.write("tomorrow evening") == [PROPOSAL]
    assert await post.write("yes") == [BOOKED]
    page = await post.page()
    assert (page["whatsapp"], page["telegram"]) == ("connected", "off")
    assert [m["text"] for m in page["messages"]] == [
        *(OPENING, "tomorrow evening", PROPOSAL, "yes", BOOKED)
    ]
    assert post.office.shop.done_for(page["awb"]) == [BOOK_TOMORROW]
    kinds = [event.kind for event in await post.office.shop.events(post.chat)]
    assert kinds.count("whatsapp_connected") == 1


# --- the signature -----------------------------------------------------------------------------


async def test_without_the_right_signature_nothing_happens(post: Post) -> None:
    words = await post.first_words()
    wrong = signed({"Body": words}, "another-token")
    for signature in ("", wrong, "x"):
        answer = await post.bring(words, signature=signature)
        assert (answer.status_code, answer.text) == (403, "")
    link = await post.link()
    assert link
    assert link.chat_hash is None
    assert await post.write(words) == [OPENING]


async def test_a_body_that_was_changed_or_is_too_long_is_refused(post: Post) -> None:
    fields = {"MessageSid": "SM" + "1" * 32, "From": f"whatsapp:+{ME}", "Body": "yes"}
    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Twilio-Signature": signed(fields),
    }
    for changed in (fields | {"Body": "no"}, fields | {"More": "x"}, {"Body": "x" * 70_000}):
        answer = await post.office.shop.browser.post(
            WEBHOOK, content=urlencode(changed), headers=headers
        )
        assert answer.status_code == 403


# --- the same message twice --------------------------------------------------------------------


async def test_a_message_that_comes_twice_acts_once(post: Post) -> None:
    words = await post.first_words()
    assert await post.write(words, key="SM" + "a" * 32) == [OPENING]
    assert await post.write(words, key="SM" + "a" * 32) == []
    await post.write("tomorrow evening")
    assert await post.write("yes", key="SM" + "b" * 32) == [BOOKED]
    assert await post.write("yes", key="SM" + "b" * 32) == []
    page = await post.page()
    assert post.office.shop.done_for(page["awb"]) == [BOOK_TOMORROW]
    assert [m["text"] for m in page["messages"]].count("yes") == 1
    assert await post.write("hello", SOMEBODY, key="SM" + "c" * 32) == [NOT_OPEN]
    assert await post.write("hello", SOMEBODY, key="SM" + "c" * 32) == []


# --- who is it ---------------------------------------------------------------------------------


async def test_strangers_get_a_few_explanations_and_no_conversation(post: Post) -> None:
    for text in ("join two-words", "JOIN  two-words", "STOP"):
        assert await post.write(text, SOMEBODY) == []
    answers = [await post.write("hello", SOMEBODY) for _ in range(8)]
    assert answers == [[NOT_OPEN]] * 5 + [[]] * 3
    assert await post.write("connect " + "x" * 32, 919000000063) == [NOT_OPEN]
    assert len((await post.page())["messages"]) == 1


async def test_a_code_works_once_and_gets_old(post: Post) -> None:
    words = await post.first_words()
    assert await post.write(words) == [OPENING]
    assert await post.write(words, SOMEBODY) == [NOT_OPEN]
    other = (await open_chat(post.office))["id"]
    old = await post.first_words(other)
    post.later(minutes=15, seconds=1)
    assert await post.write(old, SOMEBODY) == [NOT_OPEN]


async def test_a_picture_is_answered_with_a_question(post: Post) -> None:
    await post.connect()
    assert await post.write("") == [said("not_understood", "ask_day_slot")]


# --- STOP --------------------------------------------------------------------------------------


async def test_after_stop_we_cannot_even_write_there(post: Post) -> None:
    await post.connect()
    assert await post.write("STOP") == [STOPPED]
    link = await post.link()
    assert link
    assert (link.chat_box, link.chat_hash is None) == (None, False)
    assert (await post.office.shop.row(post.chat)).lifecycle == "opted_out"
    assert await post.write("hello?") == []
    assert (await post.door()).status_code == 409


async def test_a_stop_counts_even_if_twilio_refuses_the_goodbye(post: Post) -> None:
    """In the sandbox STOP also leaves the sandbox, so our goodbye comes too late."""
    await post.connect()
    post.outside.trouble = [lambda: httpx.Response(400, json={"code": 63015})]
    assert await post.write("stop") == []
    assert (await post.office.shop.row(post.chat)).lifecycle == "opted_out"
    link = await post.link()
    assert link
    assert link.chat_box is None
    assert post.outside.asked == 2


async def test_after_a_stop_only_the_hash_outlives_the_texts(post: Post) -> None:
    await post.connect()
    await post.write("STOP")
    now = datetime.now(UTC)
    await forget_old(session_factory(post.office.db), now + timedelta(days=1), now)
    link = await post.link()
    assert link
    assert (link.chat_box, link.code_hash, link.chat_hash is None) == (None, None, False)
    assert await post.write("hello?") == []


async def test_the_number_is_deleted_with_the_texts(post: Post) -> None:
    await post.connect()
    now = datetime.now(UTC)
    await forget_old(session_factory(post.office.db), now + timedelta(days=1), now)
    assert await post.link() is None


# --- what goes out, and when -------------------------------------------------------------------


async def test_several_texts_become_one_message_and_each_run_sends_one(post: Post) -> None:
    other = (await open_chat(post.office))["id"]
    await post.connect()
    await post.connect(SOMEBODY, other)
    shop = post.office.shop
    user = await shop.add_user(post.office.tenant_id)
    for chat in (post.chat, other):
        assert await shop.engine.take_over(chat, user, (await shop.row(chat)).version)
        for number in ("one", "two"):
            await shop.engine.say_as_person(chat, user, f"Number {number}.", number)
    before = post.outside.asked
    await post.outbox.deliver()
    assert post.outside.asked == before + 1
    await post.outbox.deliver()
    await post.outbox.deliver()
    assert post.outside.asked == before + 2
    both = "Number one.\n\nNumber two."
    assert (post.outside.seen_by(ME)[-1], post.outside.seen_by(SOMEBODY)[-1]) == (both, both)


async def test_a_reminder_stays_on_the_web_page(post: Post) -> None:
    await post.connect()
    await post.office.wait(30)
    await post.office.worker.timers.run()
    assert (await post.page())["messages"][-1]["text"] == said("reminder")
    await post.outbox.deliver()
    assert post.outside.seen_by(ME) == [OPENING]
    # And it does not come later, together with an answer.
    assert await post.write("tomorrow evening") == [PROPOSAL]


async def test_after_24_hours_nothing_goes_out_until_they_write_again(post: Post) -> None:
    await post.connect()
    # The history has the database's time and can't be changed, so the day is counted from there.
    after = datetime.now(UTC) + timedelta(hours=24)
    while after.weekday() in (4, 5, 6):  # Not close to a Sunday, when nobody delivers.
        after += timedelta(days=1)
    post.office.set_clock(after)
    # On the web page, which does not count for Meta.
    await say(post.office, post.chat, "tomorrow evening")
    assert await post.outbox.deliver() is None
    assert post.outside.seen_by(ME) == [OPENING]
    await post.bring("yes")
    # The new rows get the time of the test.
    await post.office.wait(0)
    await post.outbox.deliver()
    late = (await post.answers())[1:]
    assert len(late) == 2
    assert post.outside.seen_by(ME)[1:] == [f"{late[0]}\n\n{late[1]}"]


@pytest.mark.parametrize("status", [400, 401, 403, 404])
async def test_a_refused_message_is_not_sent_again(post: Post, status: int) -> None:
    await post.connect()
    post.outside.trouble = [lambda: httpx.Response(status, json={"code": 63015})]
    assert await post.write("tomorrow evening") == []
    assert post.outside.asked == 2
    assert (await post.page())["messages"][-1]["text"] == PROPOSAL
    # The conversation goes on.
    assert await post.write("yes") == [BOOKED]


async def test_too_fast_or_out_of_order_is_tried_a_few_times(post: Post) -> None:
    await post.connect()
    await post.bring("tomorrow evening")
    post.outside.trouble = [lambda: httpx.Response(429), lambda: httpx.Response(503)]
    assert await post.outbox.deliver() == RETRY_SECONDS
    assert await post.outbox.deliver() == RETRY_SECONDS
    assert await post.outbox.deliver() is None
    assert post.outside.seen_by(ME) == [OPENING, PROPOSAL]
    await post.bring("yes")
    asked = post.outside.asked
    post.outside.trouble = [lambda: httpx.Response(429)] * 50
    for _ in range(MOST_TRIES + 3):
        await post.outbox.deliver()
    assert post.outside.asked == asked + MOST_TRIES


async def test_telegram_leaves_a_whatsapp_chat_alone(post: Post) -> None:
    def never(request: httpx.Request) -> httpx.Response:
        raise AssertionError

    await post.connect()
    await say(post.office, post.chat, "tomorrow evening")
    async with httpx.AsyncClient(transport=httpx.MockTransport(never)) as http:
        bot = Bot(Settings.model_fields["telegram_bot_token"].default, http)
        await Telegram(post.office.db, post.office.shop.engine, bot).deliver()
    await post.outbox.deliver()
    assert post.outside.seen_by(ME) == [OPENING, PROPOSAL]


# --- the phone number --------------------------------------------------------------------------


async def test_the_number_is_in_no_column_and_in_no_log(
    post: Post, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    words = await post.first_words()
    await post.write(words)
    await post.write("tomorrow evening")
    post.outside.trouble = [lambda: httpx.Response(400, json={"message": f"+{ME} not joined"})]
    await post.write("yes")
    await post.bring("hello", signature="x")
    await post.write("hello", SOMEBODY)
    everything = await dump(post.office.db)
    logs = "\n".join(
        [record.getMessage() for record in caplog.records if record.name.startswith("secondknock")]
        + [_SafeFormatter().format(record) for record in caplog.records]
    )
    for secret in ("9000000061", "9000000062", "Canary Name", TOKEN, words.split()[1]):
        assert secret not in everything
        assert secret not in logs
        assert secret not in str(await post.page())
    link = await post.link()
    assert link
    assert link.chat_box
    assert post.office.shop.engine.couriers.secrets.whatsapp.unlock_chat(link.chat_box) == ME


# --- switched off ------------------------------------------------------------------------------


async def test_without_the_settings_there_is_nothing(
    engine: AsyncEngine, database_url: str
) -> None:
    async with open_office(engine, database_url) as office:
        chat = await open_chat(office)
        assert chat["whatsapp"] == "off"
        browser = office.shop.browser
        door = await browser.post(f"/api/chat/{chat['id']}/whatsapp", json={})
        webhook = await browser.post(WEBHOOK, content="Body=x", headers={"X-Twilio-Signature": "x"})
        unknown = await browser.post("/api/webhooks/nothing", content="Body=x")
        assert (door.status_code, webhook.status_code) == (404, 404)
        assert webhook.text == unknown.text
        assert isinstance(office.worker, Worker)
        assert office.worker.whatsapp is None
        assert JobName.WHATSAPP_OUT not in {job.name for job in office.worker.jobs()}
