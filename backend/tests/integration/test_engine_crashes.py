"""The process dies at every step, one after another. Whatever it leaves behind, the worker and
the customer's next try must finish: one effect at the courier, and the truth told once.

A step is a commit of the database or a request to the courier. Each is tried twice: dead just
before it and dead just after it.
"""

import itertools
from collections.abc import Callable, Iterator
from contextlib import AbstractAsyncContextManager, contextmanager
from dataclasses import dataclass, field
from functools import partial
from typing import Any

import httpx
import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.orm import Session

from integration.engine_support import (
    ADDRESS_TEXT,
    BOOK_TOMORROW,
    NEW_ADDRESS,
    TOMORROW,
    Shop,
    open_shop,
    said,
)
from integration.outbox_support import Killed, always
from secondknock.db.models import Channel, Message, OptOut
from secondknock.outbox.writer import Outbox
from tms_simulator.faults import Fault, FaultPlan, Operation

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
CLOSING = said("opted_out")
UNSERVED_ADDRESS = ADDRESS_TEXT.replace("400021", "999999")
# Without the check, only the write itself finds out that a pincode is not served.
NO_PINCODE_CHECK = always(Fault.ERROR_BEFORE, Operation.PINCODE)


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url)


@dataclass
class Reaper:
    """Counts steps, and kills at one of them."""

    kill_at: int
    after: bool
    steps: list[str] = field(default_factory=list)
    dead: bool = False

    def before_step(self, name: str) -> None:
        self.steps.append(name)
        if not self.after and len(self.steps) == self.kill_at:
            self.dead = True
            raise Killed

    def after_step(self) -> None:
        if self.after and len(self.steps) == self.kill_at and not self.dead:
            self.dead = True
            raise Killed


@contextmanager
def killing(shop: Shop, kill_at: int, after: bool) -> Iterator[Reaper]:
    reaper = Reaper(kill_at, after)

    def before_commit(session: Session) -> None:
        reaper.before_step("commit")

    def after_commit(session: Session) -> None:
        reaper.after_step()

    async def request(request: httpx.Request) -> None:
        reaper.before_step(request.url.path)

    async def response(response: httpx.Response) -> None:
        reaper.after_step()

    http: httpx.AsyncClient = shop.api.state.http
    event.listen(Session, "before_commit", before_commit)
    event.listen(Session, "after_commit", after_commit)
    http.event_hooks = {"request": [request], "response": [response]}
    try:
        yield reaper
    finally:
        event.remove(Session, "before_commit", before_commit)
        event.remove(Session, "after_commit", after_commit)
        http.event_hooks = {}


@dataclass(frozen=True)
class Story:
    reason: str
    before: tuple[str, ...]
    last: str
    # What the courier must have done in the end, and what the customer must have read once.
    done: tuple[tuple[str, Any], ...]
    proof: str
    # The courier fails like this from the last message of `before` on.
    fault: FaultPlan | None = None
    recovers: bool = True
    least_steps: int = 6


STORIES = {
    "booking": Story(
        "CUSTOMER_NOT_REACHABLE",
        ("tomorrow evening",),
        "yes",
        (BOOK_TOMORROW,),
        said(("done_reattempt", TOMORROW)),
    ),
    "address and booking": Story(
        "ADDRESS_ISSUE",
        (ADDRESS_TEXT, "tomorrow evening"),
        "yes",
        (("address", NEW_ADDRESS), BOOK_TOMORROW),
        said(("done_reattempt", TOMORROW)),
    ),
    "stop": Story("CUSTOMER_NOT_REACHABLE", (), "STOP", (("opt-out", {}),), CLOSING),
    "yes and stop": Story(
        "CUSTOMER_NOT_REACHABLE",
        ("tomorrow evening",),
        "yes. STOP",
        (BOOK_TOMORROW, ("opt-out", {})),
        CLOSING,
    ),
    "refused address": Story(
        "ADDRESS_ISSUE",
        (UNSERVED_ADDRESS,),
        "yes",
        (),
        said(("pincode_not_served", {"pincode": "999999"})),
    ),
    "refused address and stop": Story(
        "ADDRESS_ISSUE", (UNSERVED_ADDRESS,), "yes. STOP", (("opt-out", {}),), CLOSING
    ),
    "taken back before it was sent": Story(
        "CUSTOMER_NOT_REACHABLE",
        ("tomorrow evening", "yes"),
        "don't book it",
        (),
        said("request_stopped"),
        fault=always(Fault.RATE_LIMIT, Operation.REATTEMPT),
        least_steps=3,
    ),
    "taken back while the courier still refuses calls": Story(
        "CUSTOMER_NOT_REACHABLE",
        ("tomorrow evening", "yes"),
        "don't book it",
        (),
        said("request_stopped"),
        fault=always(Fault.RATE_LIMIT, Operation.REATTEMPT),
        recovers=False,
        least_steps=3,
    ),
    "taken back in doubt": Story(
        "CUSTOMER_NOT_REACHABLE",
        ("tomorrow evening", "yes"),
        "don't book it",
        (),
        said("request_stopped"),
        fault=always(Fault.ERROR_BEFORE),
    ),
    "taken back too late": Story(
        "CUSTOMER_NOT_REACHABLE",
        ("tomorrow evening", "yes"),
        "don't book it",
        (BOOK_TOMORROW,),
        said(("done_reattempt", TOMORROW)),
        fault=always(Fault.LOST_RESPONSE),
    ),
    "replaced before it was sent": Story(
        "CUSTOMER_NOT_REACHABLE",
        ("tomorrow evening", "yes"),
        "make it the morning",
        (),
        said(("detail_reattempt", {**TOMORROW, "slot": "morning"})),
        fault=always(Fault.RATE_LIMIT, Operation.REATTEMPT),
        least_steps=3,
    ),
}


async def play(shops: OpenShop, story: Story, kill_at: int, after: bool, worker: bool) -> bool:
    """Tell the story with a death in the last message. False if the death never came."""
    async with shops(NO_PINCODE_CHECK, reason_code=story.reason) as shop:
        chat = await shop.open_chat(await shop.our_tenant())
        for number, words in enumerate(story.before, 1):
            if story.fault and number == len(story.before):
                shop.faults(story.fault)
            await shop.chat(chat, words)
        if story.recovers:
            shop.faults(NO_PINCODE_CHECK)
        with killing(shop, kill_at, after) as reaper:
            try:
                await shop.chat(chat, story.last, "last")
            except Killed:
                assert reaper.dead
        if not reaper.dead:
            assert len(reaper.steps) < kill_at
            return False

        shop.restart()
        proof_before = sum(story.proof in text for text in await shop.bot_texts(chat))
        done_before = shop.done
        # Nobody was told more than the courier had done at the moment of the death.
        if proof_before and story.proof != CLOSING:
            assert done_before == list(story.done)
        if story.proof == CLOSING and proof_before:
            row = await shop.row(chat)
            assert await shop.count(OptOut, OptOut.conversation_id == row.id) == 1

        # If not even the message was saved, a worker cannot know that they changed their mind. It
        # may finish the old yes then, which is another story: see test_engine_withdrawal.py.
        mine = Message.conversation_id == chat, Message.client_message_id == "last"
        if worker and await shop.count(Message, *mine):
            await shop.worker(passes=3)
        # The customer's app never got an answer, so it sends the same message again.
        await shop.chat(chat, story.last, "last")
        await shop.worker(passes=3)

        where = f"dead {'after' if after else 'before'} step {kill_at} of {reaper.steps}"
        assert shop.done == list(story.done), where
        texts = await shop.bot_texts(chat)
        assert sum(story.proof in text for text in texts) == 1, (where, texts)
        assert not await shop.engine.outbox._store.forgotten_reports(50), where
        return True


@pytest.mark.parametrize("worker", [False, True], ids=["next message", "worker first"])
@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
@pytest.mark.parametrize("story", STORIES.values(), ids=STORIES)
async def test_death_at_every_step(
    shops: OpenShop, story: Story, after: bool, worker: bool
) -> None:
    deaths = 0
    for kill_at in itertools.count(1):
        if not await play(shops, story, kill_at, after, worker):
            break
        deaths += 1
    # Mostly storing the message, deciding, claiming, writing, saving and telling.
    assert deaths >= story.least_steps


@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
async def test_the_worker_dies_while_telling_the_customer(shops: OpenShop, after: bool) -> None:
    story = STORIES["booking"]
    for kill_at in itertools.count(1):
        async with shops() as shop:
            chat = await shop.open_chat(await shop.our_tenant())
            await shop.chat(chat, "tomorrow evening")
            await _decide_only(shop, chat)
            with killing(shop, kill_at, after) as reaper:
                try:
                    await shop.worker()
                except Killed:
                    assert reaper.dead
            shop.restart()
            await shop.worker(passes=3)
            assert shop.done == list(story.done)
            assert (await shop.bot_texts(chat)).count(story.proof) == 1
            if not reaper.dead:
                assert kill_at > 3
                return


async def _decide_only(shop: Shop, chat: str) -> None:
    """Die right after the decision is saved, before anything is sent."""

    async def die(self: Outbox, *args: object) -> None:
        raise Killed

    outbox = shop.engine.outbox
    outbox.drain = partial(die, outbox)  # type: ignore[method-assign, assignment]
    with pytest.raises(Killed):
        await shop.engine.receive(chat, "yes", channel=Channel.WEB_CHAT, client_message_id="y")
    assert shop.done == []
    shop.restart()


async def test_a_message_left_unread_is_read_before_the_next_one(shops: OpenShop) -> None:
    async with shops() as shop:
        conversation = await shop.start()
        with killing(shop, 1, after=True), pytest.raises(Killed):
            await shop.engine.receive(conversation, "tomorrow evening", channel=Channel.EVALUATION)
        assert await shop.bot_texts(conversation) == []
        # They have not seen our question yet, so this yes is no answer to it.
        question = said(("detail_reattempt", TOMORROW), "confirm")
        assert await shop.say(conversation, "yes") == [question]
        assert shop.done == []
        await shop.say(conversation, "yes")
        assert shop.done == [BOOK_TOMORROW]
