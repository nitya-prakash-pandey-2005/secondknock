"""A conversation that goes on in Telegram, against a stand-in for Telegram's own server."""

import asyncio
import json
import re
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    ABOUT,
    BOOK_TOMORROW,
    BOOKED,
    STOPPED,
    TOMORROW,
    dump,
    said,
)
from integration.test_chat_api import open_chat, say
from integration.worker_support import Office, open_office
from secondknock.channels import telegram as channel
from secondknock.channels.telegram import MOST_TRIES, NOT_OPEN, Telegram
from secondknock.channels.telegram_bot import Bot
from secondknock.contracts import Language
from secondknock.conversation import store
from secondknock.conversation.forget import forget_old
from secondknock.db.engine import session_factory
from secondknock.db.models import Conversation, TelegramLink
from secondknock.workers.main import JobName

KEY = "123456:canary-telegram-key"
ME, SOMEBODY = 7_000_111_222, 7_000_333_444
OPENING = said(ABOUT, "open_not_reachable")
PROPOSAL = said(("detail_reattempt", TOMORROW), "confirm")


@dataclass
class FakeTelegram:
    """Keeps a message until it is told to forget it, as the real one does."""

    waiting: list[dict[str, Any]] = field(default_factory=list)
    # Everything that a customer would see: the chat and the text.
    sent: list[tuple[int, str]] = field(default_factory=list)
    # What happens to the next messages of the bot. It decides before anything is sent.
    trouble: list[Callable[[], httpx.Response | None]] = field(default_factory=list)
    last_id: int = 500

    def write(self, chat_id: int, text: str | None, kind: str = "private", **more: Any) -> int:
        self.last_id += 1
        message = {"chat": {"id": chat_id, "type": kind}, "text": text} | more
        self.waiting.append({"update_id": self.last_id, "message": message})
        return self.last_id

    def seen_by(self, chat: int) -> list[str]:
        return [text for to, text in self.sent if to == chat]

    def answer(self, request: httpx.Request) -> httpx.Response:
        prefix, method = request.url.path.rsplit("/", 1)
        assert (request.url.host, prefix) == ("api.telegram.org", f"/bot{KEY}")
        body = json.loads(request.content)
        if method == "getMe":
            return ok({"id": 1, "is_bot": True, "username": "second_knock_test_bot"})
        if method == "getUpdates":
            self.waiting = [one for one in self.waiting if one["update_id"] >= body["offset"]]
            return ok(self.waiting)
        assert method == "sendMessage"
        assert set(body) == {"chat_id", "text", "link_preview_options"}
        if self.trouble and (refusal := self.trouble.pop(0)()):
            return refusal
        self.sent.append((body["chat_id"], body["text"]))
        return ok({"message_id": len(self.sent)})


def ok(result: Any) -> httpx.Response:
    return httpx.Response(200, json={"ok": True, "result": result})


def no(status: int, **parameters: int) -> Callable[[], httpx.Response]:
    body = {"ok": False, "error_code": status, "description": "x", "parameters": parameters}
    return lambda: httpx.Response(status, json=body)


def broken(error: type[httpx.HTTPError]) -> Callable[[], httpx.Response]:
    def fail() -> httpx.Response:
        raise error("canary")

    return fail


@dataclass
class Post:
    """The office, a visitor's chat there, and Telegram on the other side."""

    office: Office
    outside: FakeTelegram
    bot: Bot
    telegram: Telegram
    chat: str = ""

    def restart(self) -> None:
        """A new worker process: nothing that was only in memory is left."""
        self.telegram = Telegram(self.office.db, self.office.shop.engine, self.bot)

    def later(self, seconds: int) -> None:
        assert self.office.shop.time
        self.office.shop.time.clock.advance(seconds)

    async def close(self) -> None:
        """As if the parcel had failed once more, with a new conversation."""
        async with session_factory(self.office.db).begin() as session:
            await session.execute(
                update(Conversation)
                .where(Conversation.id == self.chat)
                .values(lifecycle="closed", closed_at=self.office.now)
            )

    async def door(self, chat: str | None = None) -> httpx.Response:
        path = f"/api/chat/{chat or self.chat}/telegram"
        return await self.office.shop.browser.post(path, json={})

    async def code(self, chat: str | None = None) -> str:
        answer = await self.door(chat)
        assert answer.status_code == 200, answer.text
        found = re.fullmatch(
            r"https://t\.me/second_knock_test_bot\?start=([A-Za-z0-9_-]{32})", answer.json()["url"]
        )
        assert found
        return found[1]

    async def connect(self, who: int = ME, chat: str | None = None) -> None:
        self.outside.write(who, f"/start {await self.code(chat)}")
        await self.telegram.receive()

    async def write(self, text: str | None, who: int = ME, **more: Any) -> list[str]:
        """What this person reads after it."""
        before = len(self.outside.seen_by(who))
        self.outside.write(who, text, **more)
        await self.telegram.receive()
        return self.outside.seen_by(who)[before:]

    async def links(self) -> list[TelegramLink]:
        async with session_factory(self.office.db)() as session:
            query = select(TelegramLink).where(TelegramLink.tenant_id == self.office.tenant_id)
            return list(await session.scalars(query.order_by(TelegramLink.created_at)))

    async def page(self) -> dict[str, Any]:
        answer = await self.office.shop.browser.get(f"/api/chat/{self.chat}")
        chat: dict[str, Any] = answer.json()
        return chat


@asynccontextmanager
async def open_post(db: AsyncEngine, url: str) -> AsyncIterator[Post]:
    outside = FakeTelegram()
    async with (
        open_office(db, url) as office,
        httpx.AsyncClient(transport=httpx.MockTransport(outside.answer)) as http,
    ):
        bot = Bot(SecretStr(KEY), http)
        office.shop.api.state.bot = bot
        post = Post(office, outside, bot, Telegram(db, office.shop.engine, bot))
        post.chat = (await open_chat(office))["id"]
        yield post


@pytest.fixture
async def post(engine: AsyncEngine, database_url: str) -> AsyncIterator[Post]:
    async with open_post(engine, database_url) as post:
        yield post


# --- one conversation, two places ----------------------------------------------------------


async def test_a_delivery_is_booked_from_telegram(post: Post) -> None:
    assert (await post.page())["telegram"] == "offered"
    await post.connect()
    # They see the question that is still open.
    assert post.outside.seen_by(ME) == [OPENING]
    assert await post.write("tomorrow evening") == [PROPOSAL]
    assert await post.write("yes") == [BOOKED]

    page = await post.page()
    assert page["telegram"] == "connected"
    assert [(m["author"], m["text"]) for m in page["messages"]] == [
        ("bot", OPENING),
        ("customer", "tomorrow evening"),
        ("bot", PROPOSAL),
        ("customer", "yes"),
        ("bot", BOOKED),
    ]
    assert post.office.shop.done_for(page["awb"]) == [BOOK_TOMORROW]
    kinds = [event.kind for event in await post.office.shop.events(post.chat)]
    assert kinds.count("telegram_connected") == 1


async def test_the_web_chat_goes_on_too_and_telegram_gets_our_answers(post: Post) -> None:
    await post.connect()
    await say(post.office, post.chat, "tomorrow evening")
    assert post.outside.seen_by(ME) == [OPENING]
    await post.telegram.deliver()
    assert post.outside.seen_by(ME) == [OPENING, PROPOSAL]
    assert await post.write("yes") == [BOOKED]


async def test_whoever_comes_late_gets_only_the_open_question(post: Post) -> None:
    await say(post.office, post.chat, "tomorrow evening")
    await post.connect()
    assert post.outside.seen_by(ME) == [PROPOSAL]


async def test_the_reminder_and_the_words_of_a_person_arrive(post: Post) -> None:
    await post.connect()
    office = post.office
    await office.wait(30)
    await office.worker.timers.run()
    await post.telegram.deliver()
    assert post.outside.seen_by(ME) == [OPENING, said("reminder")]
    engine = office.shop.engine
    user = await office.shop.add_user(office.tenant_id)
    assert await engine.take_over(post.chat, user, (await office.shop.row(post.chat)).version)
    await engine.say_as_person(post.chat, user, "This is a person.", "one")
    await post.telegram.deliver()
    assert post.outside.seen_by(ME)[2:] == ["This is a person."]
    # A person has the chat, so the assistant is silent, and the desk has the message.
    assert await post.write("thank you") == []
    assert (await post.page())["messages"][-1]["text"] == "thank you"


async def test_a_picture_is_answered_with_a_question(post: Post) -> None:
    await post.connect()
    (answer,) = await post.write(None, photo=[{"file_id": "x"}])
    assert answer == said("not_understood", "ask_day_slot")
    # The words below a picture count.
    assert await post.write(None, caption="tomorrow evening") == [PROPOSAL]


# --- STOP -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("words", "language"),
    [
        ("STOP", Language.EN),
        ("/stop", Language.EN),
        ("band karo ye messages", Language.HINGLISH),
    ],
)
async def test_after_stop_we_cannot_even_write_there(
    post: Post, words: str, language: Language
) -> None:
    await post.connect()
    assert await post.write(words) == [said("opted_out", language=language)]
    await post.telegram.deliver()
    (link,) = await post.links()
    assert link.chat_box is None
    for more in ("hello?", "/start", "tomorrow evening"):
        assert await post.write(more) == []
    answer = await post.door()
    assert (answer.status_code, answer.json()["error"]["code"]) == (409, "conversation_ended")


async def test_a_reminder_that_was_waiting_does_not_go_out_after_stop(post: Post) -> None:
    await post.connect()
    await post.office.wait(30)
    await post.office.worker.timers.run()
    assert len((await post.page())["messages"]) == 2
    await say(post.office, post.chat, "STOP")
    await post.telegram.deliver()
    assert post.outside.seen_by(ME) == [OPENING, STOPPED]


async def test_a_stop_still_counts_when_the_case_is_over(post: Post) -> None:
    await post.connect()
    await post.close()
    assert await post.write("hello?") == [NOT_OPEN]
    assert await post.write("STOP") == [STOPPED]
    assert (await post.office.shop.row(post.chat)).lifecycle == "opted_out"
    assert await post.write("hello?") == []


async def test_whoever_said_stop_before_pressing_start_gets_nothing(post: Post) -> None:
    code = await post.code()
    await say(post.office, post.chat, "STOP")
    assert await post.write(f"/start {code}") == []
    (link,) = await post.links()
    assert (link.chat_box, link.chat_hash is None) == (None, False)
    assert await post.write("hello?") == []


async def test_a_goodbye_that_cannot_arrive_changes_nothing_about_the_stop(post: Post) -> None:
    await post.connect()
    post.outside.trouble = [no(403)]
    assert await post.write("STOP") == []
    (link,) = await post.links()
    assert link.chat_box is None
    assert await post.write("hello?") == []


async def test_a_stop_does_not_wait_for_the_many_messages_of_somebody_else(
    post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = (await open_chat(post.office))["id"]
    await post.connect()
    await post.connect(SOMEBODY, other)
    # As if the first message had taken all the time.
    monkeypatch.setattr(channel, "TURN_SECONDS", 0)
    for text in ("tomorrow evening", "yes", "thank you"):
        post.outside.write(ME, text)
    post.outside.write(SOMEBODY, "hello")
    assert await post.telegram.receive() is None
    assert post.outside.seen_by(ME)[1:] == [PROPOSAL]
    post.outside.write(SOMEBODY, "STOP")
    # At once again, and nothing is lost or done twice.
    assert await post.telegram.receive() is None
    assert post.outside.seen_by(SOMEBODY)[-1] == STOPPED
    await post.telegram.receive()
    assert post.outside.seen_by(ME)[1:3] == [PROPOSAL, BOOKED]
    words = [m["text"] for m in (await post.page())["messages"] if m["author"] == "customer"]
    assert words == ["tomorrow evening", "yes", "thank you"]


async def test_a_flood_is_cut_off_but_never_a_stop(post: Post) -> None:
    await post.connect()
    for _ in range(40):
        post.outside.write(ME, "ok")
    await post.telegram.receive()
    messages = (await post.page())["messages"]
    assert sum(message["author"] == "customer" for message in messages) == 30
    assert (await post.write("STOP"))[-1:] == [STOPPED]


# --- the code --------------------------------------------------------------------------------


async def test_a_code_works_once(post: Post) -> None:
    code = await post.code()
    post.outside.write(ME, f"/start {code}")
    post.outside.write(SOMEBODY, f"/start {code}")
    await post.telegram.receive()
    assert sorted(text for _, text in post.outside.sent) == sorted([OPENING, NOT_OPEN])
    assert post.chat not in str((await post.door()).json())


async def test_a_code_gets_old_and_a_new_one_replaces_it(post: Post) -> None:
    old = await post.code()
    post.later(15 * 60 + 1)
    assert await post.write(f"/start {old}") == [NOT_OPEN]
    first, second = await post.code(), await post.code()
    assert await post.write(f"/start {first}") == [NOT_OPEN]
    assert await post.write(f"/start {second}") == [OPENING]


async def test_a_start_that_telegram_sends_twice_connects_once(post: Post) -> None:
    post.outside.write(ME, f"/start {await post.code()}")
    kept = list(post.outside.waiting)
    await post.telegram.receive()
    post.restart()
    post.outside.waiting = kept
    await post.telegram.receive()
    assert post.outside.seen_by(ME) == [OPENING]
    kinds = [event.kind for event in await post.office.shop.events(post.chat)]
    assert kinds.count("telegram_connected") == 1


async def test_a_chat_that_connects_while_its_case_is_deleted_blocks_nobody(post: Post) -> None:
    """Both need the conversation and the link. In a different order they would wait for each
    other, and Postgres would end one of them."""
    post.outside.write(ME, f"/start {await post.code()}")
    async with session_factory(post.office.db).begin() as session:
        await store.lock(session, post.chat)
        reading = asyncio.create_task(post.telegram.receive())
        await asyncio.sleep(0.5)
        mine = TelegramLink.conversation_id == post.chat
        await session.execute(delete(TelegramLink).where(mine))
    assert await reading is None
    assert post.outside.seen_by(ME) == [NOT_OPEN]


async def test_one_person_goes_from_one_delivery_to_the_next(post: Post) -> None:
    await post.connect()
    other = (await open_chat(post.office, reason="ADDRESS_ISSUE"))["id"]
    await post.connect(chat=other)
    assert post.outside.seen_by(ME) == [OPENING, said(ABOUT, "open_address")]
    assert [link.conversation_id for link in await post.links()] == [other]
    assert (await post.page())["telegram"] == "offered"


async def test_another_phone_takes_over(post: Post) -> None:
    await post.connect()
    await post.connect(SOMEBODY)
    assert await post.write("tomorrow evening") == [NOT_OPEN]
    assert await post.write("tomorrow evening", SOMEBODY) == [PROPOSAL]


async def test_strangers_get_a_few_explanations_and_groups_get_nothing(post: Post) -> None:
    for _ in range(8):
        await post.write("hello", SOMEBODY)
    assert post.outside.seen_by(SOMEBODY) == [NOT_OPEN] * 5
    assert await post.write("/start", -100, kind="supergroup") == []
    assert not await post.links()


# --- trouble ---------------------------------------------------------------------------------


async def test_telegram_sends_everything_again_after_a_crash(post: Post) -> None:
    await post.connect()
    await post.write("tomorrow evening")
    post.outside.write(ME, "yes")
    kept = list(post.outside.waiting)
    await post.telegram.receive()
    # We stopped before Telegram heard that we have them.
    post.restart()
    post.outside.waiting = kept
    await post.telegram.receive()
    awb = (await post.page())["awb"]
    assert post.office.shop.done_for(awb) == [BOOK_TOMORROW]
    assert post.outside.seen_by(ME) == [OPENING, PROPOSAL, BOOKED]


async def test_nothing_is_locked_while_telegram_answers_and_nobody_sends_it_too(
    post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    await post.connect()
    send = post.bot.send

    async def slowly(chat_id: int, text: str) -> None:
        async with session_factory(post.office.db).begin() as session:
            mine = TelegramLink.conversation_id == post.chat
            await session.execute(select(TelegramLink).where(mine).with_for_update(nowait=True))
        await post.telegram.deliver()
        await send(chat_id, text)

    monkeypatch.setattr(post.bot, "send", slowly)
    assert await post.write("tomorrow evening") == [PROPOSAL]


async def test_a_message_that_we_were_sending_when_we_died_goes_out_later(post: Post) -> None:
    def die() -> httpx.Response:
        raise RuntimeError

    await post.connect()
    await say(post.office, post.chat, "tomorrow evening")
    post.outside.trouble = [die]
    with pytest.raises(RuntimeError):
        await post.telegram.deliver()
    post.restart()
    await post.telegram.deliver()
    assert post.outside.seen_by(ME) == [OPENING]
    post.later(61)
    await post.telegram.deliver()
    assert post.outside.seen_by(ME) == [OPENING, PROPOSAL]


async def test_a_message_whose_answer_got_lost_is_not_sent_twice(post: Post) -> None:
    await post.connect()
    post.outside.trouble = [broken(httpx.ReadTimeout)]
    assert await post.write("tomorrow evening") == []
    await post.telegram.deliver()
    # It may have arrived, and the page has it. Only the next one goes out.
    assert await post.write("yes") == [BOOKED]


@pytest.mark.parametrize(
    ("trouble", "pause"),
    [
        (broken(httpx.ConnectError), 10),
        (lambda: httpx.Response(502, text="<html>"), 10),
        (no(429, retry_after=17), 17),
    ],
)
async def test_what_was_not_sent_is_sent_later(
    post: Post, trouble: Callable[[], httpx.Response], pause: float
) -> None:
    await post.connect()
    post.outside.trouble = [trouble, trouble]
    assert await post.write("tomorrow evening") == []
    assert await post.telegram.deliver() == pause
    assert await post.telegram.deliver() is None
    assert post.outside.seen_by(ME) == [OPENING, PROPOSAL]


async def test_whoever_blocks_the_bot_is_forgotten(post: Post) -> None:
    await post.connect()
    post.outside.trouble = [no(403)]
    assert await post.write("tomorrow evening") == []
    assert await post.links() == []
    assert (await post.page())["messages"][-1]["text"] == PROPOSAL


async def test_a_message_that_fails_holds_up_nobody_else(
    post: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = (await open_chat(post.office))["id"]
    await post.connect()
    await post.connect(SOMEBODY, other)
    receive = post.office.shop.engine.receive
    tries = 0

    async def fails_for_me(conversation_id: str, *arguments: Any, **more: Any) -> tuple[str, ...]:
        nonlocal tries
        if conversation_id == post.chat and arguments == ("tomorrow evening",):
            tries += 1
            raise ConnectionError
        return await receive(conversation_id, *arguments, **more)

    monkeypatch.setattr(post.office.shop.engine, "receive", fails_for_me)
    post.outside.write(ME, "tomorrow evening")
    post.outside.write(SOMEBODY, "tomorrow evening")
    assert await post.telegram.receive() == channel.RETRY_SECONDS
    assert post.outside.seen_by(SOMEBODY)[-1] == PROPOSAL
    for _ in range(MOST_TRIES):
        await post.telegram.receive()
    assert tries == MOST_TRIES
    assert post.outside.seen_by(SOMEBODY).count(PROPOSAL) == 1
    # In the end it is skipped, and the next one is heard.
    monkeypatch.undo()
    assert await post.write("tomorrow evening") == [PROPOSAL]


async def test_a_wrong_key_only_makes_the_worker_wait(post: Post) -> None:
    async def refuse(request: httpx.Request) -> httpx.Response:
        return no(401)()

    async with httpx.AsyncClient(transport=httpx.MockTransport(refuse)) as http:
        telegram = Telegram(post.office.db, post.office.shop.engine, Bot(SecretStr("x"), http))
        assert await telegram.receive() == 30


# --- what is kept ----------------------------------------------------------------------------


async def test_the_database_shows_neither_the_chat_nor_the_code(post: Post) -> None:
    code = await post.code()
    await post.connect()
    everything = await dump(post.office.db)
    assert str(ME) not in everything
    assert code not in everything
    assert KEY not in everything


async def test_a_code_that_nobody_used_is_forgotten(post: Post) -> None:
    unused = (await open_chat(post.office))["id"]
    await post.connect()
    await post.code(unused)
    await post.telegram.forget_unused_codes()
    assert {link.conversation_id for link in await post.links()} == {post.chat, unused}
    post.later(15 * 60 + 1)
    await post.telegram.forget_unused_codes()
    assert [link.conversation_id for link in await post.links()] == [post.chat]


async def delete_all_texts(post: Post) -> None:
    now = datetime.now(UTC)
    await forget_old(session_factory(post.office.db), now + timedelta(days=1), now)


async def test_the_link_is_deleted_with_the_texts(post: Post) -> None:
    await post.connect()
    await delete_all_texts(post)
    assert await post.links() == []
    assert await post.write("hello?") == [NOT_OPEN]


async def test_after_a_stop_we_stay_silent_even_when_the_texts_are_deleted(post: Post) -> None:
    await post.connect()
    await post.write("STOP")
    await delete_all_texts(post)
    (link,) = await post.links()
    assert (link.chat_box, link.code_hash) == (None, None)
    assert await post.write("hello?") == []


# --- without a bot ---------------------------------------------------------------------------


async def test_without_a_key_nobody_is_offered_telegram(
    engine: AsyncEngine, database_url: str
) -> None:
    async with open_office(engine, database_url) as office:
        chat = await open_chat(office)
        assert chat["telegram"] == "off"
        answer = await office.shop.browser.post(f"/api/chat/{chat['id']}/telegram", json={})
        assert (answer.status_code, answer.json()["error"]["code"]) == (404, "no_telegram")
        assert office.worker.telegram is None
        assert JobName.TELEGRAM_IN not in {job.name for job in office.worker.jobs()}


async def test_the_door_is_only_for_a_chat_of_the_website(post: Post) -> None:
    evaluation = await post.office.shop.start()
    for chat in (evaluation, "A" * 43, "x"):
        answer = await post.door(chat)
        assert (answer.status_code, answer.json()["error"]["code"]) == (
            404,
            "unknown_conversation",
        )


async def test_the_page_hears_when_telegram_is_down(post: Post) -> None:
    async def refuse(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    async with httpx.AsyncClient(transport=httpx.MockTransport(refuse)) as http:
        post.office.shop.api.state.bot = Bot(SecretStr(KEY), http)
        answer = await post.door()
    assert (answer.status_code, answer.json()["error"]["code"]) == (503, "telegram_unavailable")
    assert KEY not in answer.text
