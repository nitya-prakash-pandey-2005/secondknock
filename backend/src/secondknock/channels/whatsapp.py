"""WhatsApp through Twilio's sandbox, as another way into a conversation from the website.

    Inbox     what customers write   ->  Engine.receive. Twilio calls api/whatsapp.py with it
    Outbox    what we have to say    ->  Twilio, from the worker, one message at a time

It works like Telegram, see telegram.py. The customer's phone number is in the request to and from
Twilio, in memory, and locked in the database. It is in no log, no error and no page.
"""

import logging
import re
import uuid
from collections import Counter
from enum import StrEnum

import httpx
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from secondknock.channels import telegram_links as links
from secondknock.channels import whatsapp_links
from secondknock.channels.telegram import NO_WORDS, NOT_OPEN
from secondknock.channels.telegram_bot import NoAnswer, NotReached, Refused
from secondknock.channels.twilio import Twilio
from secondknock.conversation.couriers import Couriers
from secondknock.conversation.engine import ConversationEnded, Engine, says_stop
from secondknock.db.engine import session_factory
from secondknock.db.models import Channel
from secondknock.safety.throttle import Throttle

# Twilio waits 15 seconds for us. A courier write that takes longer is finished by the worker.
ANSWER_SECONDS = 10.0
# From one message to the next, for all customers together. The sandbox allows one in 3 seconds.
SEND_EVERY_SECONDS = 4.0
RETRY_SECONDS = 30.0
# Then the message stays on the web page only.
MOST_TRIES = 5
_TOO_FAST = 429
_CODE = re.compile(r"connect\s+([A-Za-z0-9_-]{32})", re.IGNORECASE)

_log = logging.getLogger(__name__)


class WhatsAppEvent(StrEnum):
    CONNECTED = "whatsapp_connected"
    NOT_SIGNED = "whatsapp_not_signed"
    REFUSED = "whatsapp_refused"
    NO_ANSWER = "whatsapp_no_answer"
    SKIPPED = "whatsapp_message_skipped"


def first_words(code: str) -> str:
    """What the page writes for the customer. It connects the chat that sends it."""
    return f"connect {code}"


class Inbox:
    """Belongs to the API. It only counts, and everything else is in the database."""

    def __init__(self, twilio: Twilio) -> None:
        self._join = twilio.join
        self._messages = Throttle(30, 60)
        self._explained = Throttle(5, 60 * 60)
        # Twilio may bring a message twice.
        self._known = Throttle(1, 60 * 60)

    async def take(
        self,
        sessions: async_sessionmaker[AsyncSession],
        engine: Engine,
        number: int,
        message_id: str,
        text: str,
    ) -> str | None:
        """What Twilio shall answer at once. Usually nothing: the worker sends our answers."""
        keys, now = engine.couriers.secrets.whatsapp, engine.couriers.times.clock.now()
        text = text.strip() or NO_WORDS
        if " ".join(text.lower().split()) == self._join:
            # That was for Twilio.
            return None
        if code := _CODE.fullmatch(text):
            async with sessions.begin() as session:
                link = await links.connect(session, code[1], number, keys, now)
            if link is None:
                return self._explain(number, message_id, engine)
            _log.info(WhatsAppEvent.CONNECTED, extra={"conversation_id": link.conversation_id})
            return None
        async with sessions() as session:
            link = await links.of_chat(session, number, keys)
        if link is None:
            # Whoever writes STOP does not want one more message.
            return None if says_stop(text) else self._explain(number, message_id, engine)
        if self._messages.take(str(number), now) and not says_stop(text):
            return None
        try:
            await engine.receive(
                link.conversation_id,
                text,
                channel=Channel.WEB_CHAT,
                # The same message again changes nothing.
                client_message_id=whatsapp_links.FROM_WHATSAPP + message_id,
                seconds=ANSWER_SECONDS,
            )
        except ConversationEnded:
            async with sessions() as session:
                is_silent = await links.must_be_silent(session, link)
            return None if is_silent else self._explain(number, message_id, engine)
        return None

    def _explain(self, number: int, message_id: str, engine: Engine) -> str | None:
        now = engine.couriers.times.clock.now()
        if self._known.take(message_id, now) or self._explained.take(str(number), now):
            return None
        return NOT_OPEN


class Outbox:
    """Belongs to the worker. Its trouble is its own: Telegram and the web chat do not wait."""

    def __init__(
        self, db: AsyncEngine, couriers: Couriers, twilio: Twilio, http: httpx.AsyncClient
    ) -> None:
        self._sessions = session_factory(db)
        self._keys = couriers.secrets.whatsapp
        self._clock = couriers.times.clock
        self._twilio = twilio
        self._http = http
        self._tries: Counter[uuid.UUID] = Counter()

    async def deliver(self) -> float | None:
        """One message at most."""
        now = self._clock.now()
        async with self._sessions() as session:
            waiting = await whatsapp_links.with_news(session, now)
        for link_id in waiting:
            async with self._sessions.begin() as session:
                step = await whatsapp_links.next_to_send(session, link_id, self._keys, now)
            if step:
                return await self._send(step)
        return None

    async def _send(self, step: links.Next) -> float | None:
        try:
            await self._twilio.send(self._http, step.chat_id, step.text)
        except NoAnswer:
            # It may have arrived. The page has it anyway.
            _log.warning(WhatsAppEvent.NO_ANSWER)
        except (Refused, NotReached) as error:
            status = error.status if isinstance(error, Refused) else None
            if status is None or status == _TOO_FAST:
                self._tries[step.link_id] += 1
                if self._tries[step.link_id] < MOST_TRIES:
                    _log.warning(WhatsAppEvent.NO_ANSWER)
                    async with self._sessions.begin() as session:
                        await links.not_sent(session, step)
                    return RETRY_SECONDS
                _log.warning(WhatsAppEvent.SKIPPED)
            else:
                # Normal in the sandbox: they have left it, or their number is not on its list.
                # The same message again would be refused again.
                _log.warning(WhatsAppEvent.REFUSED, extra={"status_code": status})
        self._tries.pop(step.link_id, None)
        async with self._sessions.begin() as session:
            await links.sent(session, step)
        return None

    async def forget_unused_codes(self) -> None:
        async with self._sessions.begin() as session:
            await links.forget_unused_codes(session, self._clock.now())
