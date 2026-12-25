"""One reminder, then a person. And silence whenever the customer or a person has spoken."""

import asyncio
import itertools
from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime, time
from functools import partial

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import BOOK_TOMORROW, TOMORROW, said
from integration.outbox_support import Killed
from integration.test_engine_crashes import killing
from integration.worker_support import Office, open_office
from secondknock.clock import IST
from secondknock.db.models import Channel, Message
from secondknock.workers.timers import TimerEvent

type OpenOffice = Callable[..., AbstractAsyncContextManager[Office]]
OPENING = "title_brand_cash+open_not_reachable"


@pytest.fixture
def offices(engine: AsyncEngine, database_url: str) -> OpenOffice:
    return partial(open_office, engine, database_url)


async def started(office: Office) -> str:
    await office.worker.newest()
    (conversation,) = await office.conversations(office.shop.awb)
    return conversation.id


async def test_a_reminder_after_30_minutes_and_a_person_after_30_more(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        await office.wait(29)
        await office.worker.timers.run()
        assert await office.said_by_bot(chat) == [OPENING]
        await office.wait(1)
        for _ in range(3):
            await office.worker.timers.run()
        assert await office.said_by_bot(chat) == [OPENING, "reminder"]

        await office.wait(29)
        await office.worker.timers.run()
        assert (await office.shop.row(chat)).lifecycle == "awaiting_customer"
        await office.wait(1)
        await office.worker.timers.run()
        row = await office.shop.row(chat)
        assert (row.lifecycle, row.handover_reason) == ("handed_over", "no_reply")
        assert await office.said_by_bot(chat) == [OPENING, "reminder"]


async def test_the_delays_are_settings(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        office.new_worker(reminder_after_minutes=5, handover_after_minutes=90)
        await office.wait(5)
        await office.worker.timers.run()
        assert await office.said_by_bot(chat) == [OPENING, "reminder"]
        await office.wait(89)
        await office.worker.timers.run()
        assert (await office.shop.row(chat)).lifecycle == "awaiting_customer"
        await office.wait(1)
        await office.worker.timers.run()
        assert (await office.shop.row(chat)).lifecycle == "handed_over"


async def test_the_reminder_repeats_the_open_question(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        await office.shop.chat(chat, "tomorrow evening")
        await office.wait(30)
        await office.worker.timers.run()
        last = (await office.messages(chat))[-1]
        assert last.text == said("reminder", ("detail_reattempt", TOMORROW), "confirm")
        await office.shop.chat(chat, "yes")
        assert office.shop.done == [BOOK_TOMORROW]


async def test_silence_after_a_repeated_question_goes_to_a_person(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        await office.shop.chat(chat, "tomorrow evening")
        for _ in range(2):
            await office.wait(30)
            await office.worker.timers.run()
        row = await office.shop.row(chat)
        assert (row.lifecycle, row.handover_reason) == ("handed_over", "no_reply")


async def test_silence_after_an_answered_reminder_goes_to_a_person(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        await office.wait(30)
        await office.worker.timers.run()
        await office.shop.chat(chat, "tomorrow evening")
        await office.wait(30)
        await office.worker.timers.run()
        assert (await office.shop.row(chat)).lifecycle == "handed_over"
        assert [key for key in await office.said_by_bot(chat) if "reminder" in key] == ["reminder"]


# --- never ------------------------------------------------------------------------------------


async def stop(office: Office, chat: str) -> None:
    await office.shop.chat(chat, "STOP")


async def book(office: Office, chat: str) -> None:
    await office.shop.chat(chat, "tomorrow evening")
    await office.shop.chat(chat, "yes")


async def take_over(office: Office, chat: str) -> None:
    user = await office.shop.add_user(office.tenant_id)
    assert await office.worker.engine.take_over(chat, user, (await office.shop.row(chat)).version)


async def write(office: Office, chat: str) -> None:
    await office.shop.chat(chat, "tomorrow evening")


async def write_and_get_no_answer(office: Office, chat: str) -> None:
    """The API dies when the message is stored."""
    with killing(office.shop, 1, after=True), pytest.raises(Killed):
        await office.shop.chat(chat, "tomorrow evening")


type Happening = Callable[[Office, str], Awaitable[None]]
ENDS: list[Happening] = [stop, book, take_over]


@pytest.mark.parametrize("happening", ENDS)
async def test_never_after_the_end(offices: OpenOffice, happening: Happening) -> None:
    async with offices() as office:
        chat = await started(office)
        await happening(office, chat)
        before = await office.messages(chat)
        for _ in range(4):
            await office.wait(31)
            await office.worker.timers.run()
        assert [m.text for m in await office.messages(chat)] == [m.text for m in before]
        assert await office.worker.timers.due() == []
        assert (await office.shop.row(chat)).handover_reason is None


@pytest.mark.parametrize("happening", [*ENDS, write, write_and_get_no_answer])
@pytest.mark.parametrize("reminded", [False, True])
async def test_whatever_happens_after_we_looked_wins(
    offices: OpenOffice, happening: Happening, reminded: bool
) -> None:
    async with offices() as office:
        chat = await started(office)
        if reminded:
            await office.wait(30)
            await office.worker.timers.run()
        await office.wait(30)
        ((found, version, action),) = await office.worker.timers.due()
        assert (found, action) == (
            chat,
            TimerEvent.HANDED_OVER if reminded else TimerEvent.REMINDED,
        )

        await happening(office, chat)
        before = await office.messages(chat)
        engine = office.worker.engine
        assert not await (engine.hand_over if reminded else engine.remind)(chat, version)
        assert len(await office.messages(chat)) == len(before)
        assert (await office.shop.row(chat)).handover_reason is None


@pytest.mark.parametrize("happening", [stop, take_over, write])
async def test_a_race_ends_in_one_of_the_two_orders(
    offices: OpenOffice, happening: Happening
) -> None:
    """Real time and real locks. The reminder comes first or not at all."""
    for _ in range(8):
        async with offices(real_time=True) as office:
            chat = await started(office)
            version = (await office.shop.row(chat)).version

            async def race(chat: str = chat, office: Office = office) -> None:
                # A take-over with an old version is refused, so look and try again.
                try:
                    await happening(office, chat)
                except AssertionError:
                    await happening(office, chat)

            reminded, _ = await asyncio.gather(office.worker.engine.remind(chat, version), race())
            messages = await office.messages(chat)
            keys = [m.template_key if m.author == "bot" else m.author for m in messages]
            assert keys.count("reminder") == reminded
            if reminded:
                assert keys[1] == "reminder"
            if happening is stop:
                assert keys[-1] == "opted_out"


async def test_not_after_a_stop_in_another_conversation(offices: OpenOffice) -> None:
    async with offices() as office:
        tenant = await office.shop.our_tenant(scope="person")
        first = await office.shop.open_chat(tenant)
        second = await office.shop.open_chat(tenant, office.shop.new_shipment())
        await office.shop.chat(first, "STOP")
        await office.wait(31)
        assert await office.worker.timers.due() == []
        assert len(await office.messages(second)) == 1


async def test_never_for_an_evaluator(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await office.shop.start()
        await office.wait(31)
        assert await office.worker.timers.due() == []
        await office.worker.timers.run()
        await office.wait(31)
        await office.worker.timers.run()
        assert len(await office.messages(chat)) == 1


async def test_giving_back_to_the_bot_starts_the_silence_anew(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        await office.wait(30)
        await office.worker.timers.run()
        engine, user = office.worker.engine, await office.shop.add_user(office.tenant_id)
        assert await engine.take_over(chat, user, (await office.shop.row(chat)).version)
        await office.wait(120)
        assert await engine.give_back(chat, user, (await office.shop.row(chat)).version)
        await office.wait(29)
        await office.worker.timers.run()
        assert (await office.shop.row(chat)).lifecycle == "awaiting_customer"
        await office.wait(1)
        await office.worker.timers.run()
        assert (await office.shop.row(chat)).lifecycle == "handed_over"


# --- two workers, and dead ones ---------------------


async def test_two_workers_send_one_reminder(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        await office.wait(30)
        first, second = office.worker, office.new_worker()
        await asyncio.gather(first.timers.run(), second.timers.run(), first.timers.run())
        assert await office.said_by_bot(chat) == [OPENING, "reminder"]


@pytest.mark.parametrize("after", [False, True], ids=["before", "after"])
async def test_a_worker_that_dies_while_reminding(offices: OpenOffice, after: bool) -> None:
    async with offices() as office:
        chat = await started(office)
        await office.wait(30)
        with killing(office.shop, 1, after), pytest.raises(Killed):
            await office.worker.timers.run()
        await office.new_worker().timers.run()
        assert await office.said_by_bot(chat) == [OPENING, "reminder"]


async def test_one_broken_conversation_does_not_stop_the_others(
    offices: OpenOffice, monkeypatch: pytest.MonkeyPatch
) -> None:
    async with offices() as office:
        broken = await started(office)
        awb = office.shop.new_shipment()
        await office.worker.newest()
        (other,) = await office.conversations(awb)
        remind = office.worker.engine.remind

        async def fragile(conversation_id: str, version: int) -> bool:
            if conversation_id == broken:
                raise ValueError
            return await remind(conversation_id, version)

        monkeypatch.setattr(office.worker.engine, "remind", fragile)
        await office.wait(30)
        await office.worker.timers.run()
        assert await office.said_by_bot(other.id) == [OPENING, "reminder"]


# --- at night ---------------------


async def test_a_reminder_that_is_due_at_night_waits_for_the_morning(offices: OpenOffice) -> None:
    async with offices(brand="Quiet Brand") as office:
        await office.add_brand("Quiet Brand", (time(9), time(21)))
        office.set_clock(datetime(2026, 12, 21, 20, 45, tzinfo=IST))
        chat = await started(office)
        await office.wait(0)
        for at in (
            datetime(2026, 12, 21, 21, 15, tzinfo=IST),
            datetime(2026, 12, 22, 0, 0, tzinfo=IST),
            datetime(2026, 12, 22, 8, 59, tzinfo=IST),
        ):
            office.set_clock(at)
            await office.worker.timers.run()
            assert await office.said_by_bot(chat) == [OPENING], at
        office.set_clock(datetime(2026, 12, 22, 9, 0, tzinfo=IST))
        await office.worker.timers.run()
        assert await office.said_by_bot(chat) == [OPENING, "reminder"]


@pytest.mark.parametrize(
    ("words", "last", "handed_over"),
    [
        # Asked at 20:45 on Monday. The next chance to remind is at 9:00 on Tuesday.
        ("tomorrow evening", "detail_reattempt", False),
        ("day after tomorrow morning", "detail_reattempt", False),
        ("tomorrow morning", None, True),
    ],
)
async def test_a_day_that_has_passed_at_night_is_not_asked_again(
    offices: OpenOffice, words: str, last: str | None, handed_over: bool
) -> None:
    async with offices(brand="Quiet Brand") as office:
        await office.add_brand("Quiet Brand", (time(9), time(21)))
        office.set_clock(datetime(2026, 12, 21, 20, 45, tzinfo=IST))
        chat = await started(office)
        await office.shop.chat(chat, words)
        before = len(await office.messages(chat))
        await office.wait(0)
        for at in (
            datetime(2026, 12, 21, 21, 30, tzinfo=IST),
            datetime(2026, 12, 22, 0, 0, tzinfo=IST),
            datetime(2026, 12, 22, 8, 59, tzinfo=IST),
        ):
            office.set_clock(at)
            await office.worker.timers.run()
            assert len(await office.messages(chat)) == before, at
            assert (await office.shop.row(chat)).lifecycle == "awaiting_confirmation"
        office.set_clock(datetime(2026, 12, 22, 9, 0, tzinfo=IST))
        await office.worker.timers.run()
        row = await office.shop.row(chat)
        assert (row.lifecycle == "handed_over") == handed_over
        new = (await office.said_by_bot(chat))[2:]
        assert new == ([] if last is None else [f"reminder+{last}+confirm"])


async def test_a_slot_of_today_that_has_begun_is_not_asked_again(offices: OpenOffice) -> None:
    async with offices() as office:
        office.set_clock(datetime(2026, 12, 21, 11, 45, tzinfo=IST))
        chat = await started(office)
        await office.shop.chat(chat, "today afternoon")
        await office.wait(30)
        await office.worker.timers.run()
        assert len(await office.messages(chat)) == 3
        row = await office.shop.row(chat)
        assert (row.lifecycle, row.handover_reason) == ("handed_over", "no_reply")


async def test_a_day_that_was_refused_does_not_stop_the_reminder(offices: OpenOffice) -> None:
    async with offices() as office:
        office.set_clock(datetime(2026, 12, 21, 11, 45, tzinfo=IST))
        chat = await started(office)
        await office.shop.chat(chat, "today afternoon")
        await office.shop.chat(chat, "no")
        await office.wait(30)
        await office.worker.timers.run()
        assert (await office.said_by_bot(chat))[-1] == "reminder"


async def test_whoever_writes_at_night_gets_an_answer(offices: OpenOffice) -> None:
    async with offices(brand="Quiet Brand") as office:
        chat = await started(office)
        await office.add_brand("Quiet Brand", (time(9), time(21)))
        office.set_clock(datetime(2026, 12, 21, 23, 58, tzinfo=IST))
        (question,) = await office.shop.chat(chat, "tomorrow evening")
        assert question == said(("detail_reattempt", TOMORROW), "confirm")
        # Midnight passes between the question and the yes. The day stays the one they saw.
        office.set_clock(datetime(2026, 12, 22, 0, 2, tzinfo=IST))
        await office.shop.chat(chat, "yes")
        assert office.shop.done == [BOOK_TOMORROW]


# --- messages that nobody answered ---------------------


async def test_a_message_that_was_answered_is_left_alone(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        await office.shop.chat(chat, "tomorrow evening")
        await office.wait(5)
        assert await office.worker.timers._forgotten() == []


async def test_a_message_that_waits_for_us_is_not_silence(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await started(office)
        await write_and_get_no_answer(office, chat)
        await office.wait(31)
        assert await office.worker.timers.due() == []


@pytest.mark.parametrize("workers", [1, 2])
async def test_a_message_that_was_stored_but_never_answered(
    offices: OpenOffice, workers: int
) -> None:
    async with offices() as office:
        chat = await started(office)
        await write_and_get_no_answer(office, chat)
        await office.wait(2)
        await office.worker.timers.run()
        assert await office.said_by_bot(chat) == [OPENING]

        await office.wait(3)
        await asyncio.gather(*(office.new_worker().timers.run() for _ in range(workers)))
        keys = await office.said_by_bot(chat)
        assert keys == [OPENING, "detail_reattempt+confirm"]
        mine = Message.conversation_id == chat, Message.author == "customer"
        assert await office.shop.count(Message, *mine) == 1


async def test_a_worker_that_dies_at_any_step_of_a_late_answer(offices: OpenOffice) -> None:
    for kill_at in itertools.count(1):
        async with offices() as office:
            chat = await started(office)
            await office.shop.chat(chat, "tomorrow evening")
            with killing(office.shop, 1, after=True), pytest.raises(Killed):
                await office.worker.engine.receive(
                    chat, "yes", channel=Channel.WEB_CHAT, client_message_id="y"
                )
            await office.wait(3)
            with killing(office.shop, kill_at, after=True) as reaper:
                try:
                    await office.worker.timers.run()
                except Killed:
                    assert reaper.dead
            worker = office.new_worker()
            for _ in range(3):
                await office.wait(6)
                await worker.recover()
                await worker.timers.run()
            assert office.shop.done == [BOOK_TOMORROW]
            keys = await office.said_by_bot(chat)
            assert keys.count("done_reattempt") == 1
            if not reaper.dead:
                assert kill_at > 3
                return
