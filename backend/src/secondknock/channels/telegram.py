"""Telegram, as a second way into a conversation that was opened on the website.

    receive   what customers write   ->  Engine.receive, exactly like a message of the web chat
    deliver   what we have to say    ->  Telegram, in the order in which it was saved

The engine knows nothing about it. Reminders, news from the courier and the words of a person at
the desk go out too, because `deliver` looks at the saved messages and not at who wrote them.

A message goes out at least once, and twice only if this process dies between Telegram's answer
and our note about it. If the answer itself is missing, the message counts as sent.

No transaction is open while we wait for Telegram: the message is reserved in a first one, and
marked as sent in a second.
"""

import asyncio
import logging
import time
import uuid
from collections import Counter, defaultdict
from enum import StrEnum

from sqlalchemy.ext.asyncio import AsyncEngine

from secondknock.channels import telegram_links as links
from secondknock.channels.telegram_bot import Bot, BotMessage, NoAnswer, NotReached, Refused, Update
from secondknock.conversation.engine import ConversationEnded, Engine, says_stop
from secondknock.db.engine import session_factory
from secondknock.db.models import Channel
from secondknock.safety.throttle import Throttle

# The customer waits, but so do the others whose messages came in the same moment. A courier
# write that takes longer is finished by the worker, and `deliver` brings the news.
ANSWER_SECONDS = 25.0
# A message that fails so often is skipped, or nobody would be heard after it.
MOST_TRIES = 20
RETRY_SECONDS = 5
# After this we begin nothing new for a chat, and ask Telegram again: somebody else may have
# written STOP meanwhile.
TURN_SECONDS = 10.0
_AT_ONCE = 4
# A picture, a sticker, a place on the map. The assistant asks for words then.
NO_WORDS = "\N{PAPERCLIP}"
NOT_OPEN = (
    "This chat is not connected to a delivery. Please open the link from your delivery chat "
    "again. It works for 15 minutes."
)
# Whoever blocks the bot or deletes their account does not want a message.
_GONE = frozenset({400, 403})

_log = logging.getLogger(__name__)


class TelegramEvent(StrEnum):
    CONNECTED = "telegram_connected"
    REFUSED = "telegram_refused"
    NO_ANSWER = "telegram_no_answer"
    FAILED = "telegram_message_failed"
    SKIPPED = "telegram_message_skipped"


class Telegram:
    def __init__(self, db: AsyncEngine, engine: Engine, bot: Bot) -> None:
        self._engine = engine
        self._bot = bot
        self._keys = engine.couriers.secrets
        self._clock = engine.couriers.times.clock
        self._sessions = session_factory(db)
        self._timer = time.monotonic
        self._slots = asyncio.Semaphore(_AT_ONCE)
        # Telegram keeps what came after this, so nothing is lost if we stop.
        self._after = -1
        # Handled, but an earlier one is not, so Telegram sends them again.
        self._done: set[int] = set()
        self._tries: Counter[int] = Counter()
        self._messages = Throttle(30, 60)
        self._explained = Throttle(5, 60 * 60)

    # --- what customers write ------------------------------------------------------------

    async def receive(self) -> float | None:
        try:
            updates = await self._bot.updates(self._after)
        except Refused as refusal:
            _log.warning(TelegramEvent.REFUSED, extra={"status_code": refusal.status})
            return max(refusal.wait, 30)
        except (NotReached, NoAnswer):
            _log.warning(TelegramEvent.NO_ANSWER)
            return 10
        if not updates:
            return None
        # One after the other in each chat, and the chats side by side.
        chats: defaultdict[int, list[Update]] = defaultdict(list)
        for update in sorted(updates, key=lambda update: update.update_id):
            chats[update.message.chat.id if update.message else 0].append(update)
        went_well = await asyncio.gather(*(self._read(chat) for chat in chats.values()))
        self._move_on([update.update_id for update in updates])
        return None if all(went_well) else RETRY_SECONDS

    def _move_on(self, ids: list[int]) -> None:
        """Telegram may forget everything up to the first one that is not done, and sends that
        one and all after it again."""
        left = [update_id for update_id in ids if update_id not in self._done]
        self._after = min(left) - 1 if left else max(ids)
        self._done = {update_id for update_id in self._done if update_id > self._after}
        for update_id in [one for one in self._tries if one <= self._after]:
            del self._tries[update_id]

    async def _read(self, updates: list[Update]) -> bool:
        """The messages of one chat. False if one of them failed."""
        end = self._timer() + TURN_SECONDS
        for update in updates:
            if update.update_id in self._done:
                continue
            try:
                if update.message and update.message.chat.type == "private":
                    await self._take(update.update_id, update.message)
            except Exception:
                self._tries[update.update_id] += 1
                if self._tries[update.update_id] < MOST_TRIES:
                    _log.exception(TelegramEvent.FAILED)
                    return False
                _log.exception(TelegramEvent.SKIPPED)
            self._done.add(update.update_id)
            if self._timer() >= end:
                break
        return True

    async def _take(self, update_id: int, message: BotMessage) -> None:
        chat_id = message.chat.id
        text = (message.text or message.caption or NO_WORDS).strip()
        command, _, rest = text.partition(" ")
        if command == "/start" and rest:
            return await self._start(chat_id, rest.strip())
        async with self._sessions() as session:
            link = await links.of_chat(session, chat_id, self._keys)
        if link is None:
            return await self._explain(chat_id)
        if command == "/start":
            return None
        # "/stop" is what people know from other bots.
        text = text.removeprefix("/") or NO_WORDS
        if self._messages.take(str(chat_id), self._clock.now()) and not says_stop(text):
            return None
        try:
            await self._engine.receive(
                link.conversation_id,
                text,
                channel=Channel.WEB_CHAT,
                # The same message again changes nothing.
                client_message_id=f"telegram-{update_id}",
                seconds=ANSWER_SECONDS,
            )
        except ConversationEnded:
            # The link stays: a STOP still counts here.
            async with self._sessions() as session:
                is_silent = await links.must_be_silent(session, link)
            return None if is_silent else await self._explain(chat_id)
        return await self._deliver_now(link.id)

    async def _start(self, chat_id: int, code: str) -> None:
        async with self._sessions.begin() as session:
            now = self._clock.now()
            link = await links.connect(session, code, chat_id, self._keys, now)
        if link is None:
            return await self._explain(chat_id)
        _log.info(TelegramEvent.CONNECTED, extra={"conversation_id": link.conversation_id})
        return await self._deliver_now(link.id)

    async def _deliver_now(self, link_id: uuid.UUID) -> None:
        """The customer waits. If Telegram is in trouble, the other job sends it later."""
        try:
            await self._deliver(link_id)
        except (Refused, NotReached):
            _log.warning(TelegramEvent.NO_ANSWER)

    async def _explain(self, chat_id: int) -> None:
        """To somebody whom we do not know, and who has just written to us."""
        if self._explained.take(str(chat_id), self._clock.now()):
            return
        try:
            await self._bot.send(chat_id, NOT_OPEN)
        except (Refused, NotReached, NoAnswer):
            _log.info(TelegramEvent.REFUSED)

    # --- what we have to say -------------------------------------------------------------

    async def deliver(self) -> float | None:
        async with self._sessions() as session:
            waiting = await links.with_news(session)
        try:
            for result in await asyncio.gather(
                *(self._deliver(link_id) for link_id in waiting), return_exceptions=True
            ):
                if isinstance(result, BaseException):
                    raise result
        except Refused as refusal:
            _log.warning(TelegramEvent.REFUSED, extra={"status_code": refusal.status})
            return max(refusal.wait, 5)
        except NotReached:
            _log.warning(TelegramEvent.NO_ANSWER)
            return 10
        return None

    async def _deliver(self, link_id: uuid.UUID) -> None:
        async with self._slots:
            while await self._send_next(link_id):
                pass

    async def _send_next(self, link_id: uuid.UUID) -> bool:
        """True if there may be another one."""
        async with self._sessions.begin() as session:
            step = await links.next_to_send(session, link_id, self._keys, self._clock.now())
        if step is None:
            return False
        try:
            await self._bot.send(step.chat_id, step.text)
        except NoAnswer:
            _log.warning(TelegramEvent.NO_ANSWER)
        except (Refused, NotReached) as error:
            is_gone = isinstance(error, Refused) and error.status in _GONE
            async with self._sessions.begin() as session:
                await (links.gone if is_gone else links.not_sent)(session, step)
            if is_gone:
                return False
            raise
        async with self._sessions.begin() as session:
            await links.sent(session, step)
        return True

    async def forget_unused_codes(self) -> None:
        async with self._sessions.begin() as session:
            await links.forget_unused_codes(session, self._clock.now())
