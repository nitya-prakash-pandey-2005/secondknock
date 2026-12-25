"""One call for a customer who does not answer, in the same conversation as the chat.

The courier is the simulated one and the speech service is a fake with the documented answers, so
what is booked here is what the courier's own record shows.
"""

import asyncio
import uuid
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime, time
from functools import partial
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
from speech_support import KEY, Answer, FakeSarvam, refusal, tone, transcript
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    ABOUT,
    ADDRESS_TEXT,
    BOOK_TOMORROW,
    BOOKED,
    TOMORROW,
    dump,
    said,
)
from integration.test_chat_api import CHAT, NOBODY, code, open_chat, say
from integration.worker_support import Office, open_office
from secondknock.clock import IST
from secondknock.contracts import Language
from secondknock.conversation.calls import NEEDS_A_PERSON
from secondknock.db.engine import session_factory
from secondknock.db.models import Call, CallOutcome, SpeechCall
from secondknock.replies.speech import CallLine, say_line
from secondknock.voice.calls import Voice
from secondknock.voice.ledger import INR_PER_DAY

type OpenOffice = Callable[..., AbstractAsyncContextManager[Office]]
HERE, THERE = str(uuid.uuid4()), str(uuid.uuid4())
WITH_KEY = {"sarvam_api_key": SecretStr(KEY)}
PROPOSAL = said(("detail_reattempt", TOMORROW), "confirm")


def line(name: CallLine, language: Language = Language.EN) -> str:
    return say_line(name, language).text


GREETING, GOODBYE = line(CallLine.GREETING), line(CallLine.GOODBYE)


@pytest.fixture
async def offices(engine: AsyncEngine, database_url: str) -> OpenOffice:
    # The limit for a day is one for the whole site, so other tests must not have used it up.
    async with engine.begin() as db:
        await db.execute(text("DELETE FROM speech_calls"))
    return partial(open_office, engine, database_url)


@pytest.fixture
async def office(offices: OpenOffice) -> AsyncIterator[Office]:
    async with offices() as office:
        listen_with(office, FakeSarvam("tomorrow evening"))
        yield office


def listen_with(office: Office, sarvam: FakeSarvam) -> FakeSarvam:
    """A site and a worker that have a key for the speech service."""
    office.shop.recogniser = sarvam.recogniser(seconds=0.3)
    office.shop.restart()
    office.new_worker(**WITH_KEY)
    return sarvam


async def post(office: Office, chat_id: str, what: str = "", **body: Any) -> httpx.Response:
    return await office.shop.browser.post(f"{CHAT}/{chat_id}/call{what}", json=body)


async def speak(
    office: Office,
    chat_id: str,
    key: str | None = None,
    device: str = HERE,
    sound: bytes | None = None,
) -> httpx.Response:
    return await office.shop.browser.post(
        f"{CHAT}/{chat_id}/call/turns",
        params={"device": device, "client_message_id": key or uuid.uuid4().hex},
        content=tone(1) if sound is None else sound,
        headers={"Content-Type": "audio/pcm"},
    )


async def turn(office: Office, chat_id: str, key: str | None = None) -> dict[str, Any]:
    answer = await speak(office, chat_id, key)
    assert answer.status_code == 200, answer.text
    step: dict[str, Any] = answer.json()
    return step


async def answered(office: Office, language: str = "en", **options: str) -> str:
    """A chat whose customer has just answered the call."""
    chat = await open_chat(office, language=language, **options)
    assert (await post(office, chat["id"])).status_code == 200
    answer = await post(office, chat["id"], "/answer", device=HERE)
    assert answer.status_code == 200, answer.text
    chat_id: str = chat["id"]
    return chat_id


def texts(step: dict[str, Any]) -> list[str]:
    return [spoken["text"] for spoken in step["say"]]


async def call_of(office: Office, chat_id: str) -> Call:
    async with session_factory(office.db)() as session:
        found = await session.scalar(select(Call).where(Call.conversation_id == chat_id))
        assert found
        return found


async def happened(office: Office, chat_id: str) -> list[tuple[str, Any]]:
    """What the timeline says about the call, and about a person."""
    return [
        (event.kind, event.data.get("outcome") or event.data.get("reason"))
        for event in await office.shop.events(chat_id)
        if event.kind.startswith("call_") or event.kind == "handed_over"
    ]


# --- when it rings ------------------------------------------------------------------------


async def silent(office: Office) -> str:
    """The first message and the reminder have had no answer for half an hour."""
    chat = await open_chat(office)
    for _ in range(2):
        await office.wait(30)
        await office.worker.timers.run()
    chat_id: str = chat["id"]
    return chat_id


async def test_who_does_not_answer_the_reminder_gets_one_call_and_then_a_person(
    office: Office,
) -> None:
    chat_id = await silent(office)
    row = await office.shop.row(chat_id)
    assert row.lifecycle == "awaiting_customer"
    chat = (await office.shop.browser.get(f"{CHAT}/{chat_id}")).json()
    assert chat["call"] == {"state": "ringing", "outcome": None}

    await office.wait(0.5)
    await office.worker.timers.run()
    assert (await call_of(office, chat_id)).state == "ringing"
    await office.wait(0.25)
    await office.worker.timers.run()
    row = await office.shop.row(chat_id)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "no_reply")
    assert await happened(office, chat_id) == [
        ("call_ringing", None),
        ("call_ended", "missed"),
        ("handed_over", "no_reply"),
    ]
    # And never a second time.
    for _ in range(3):
        await office.wait(60)
        await office.worker.timers.run()
    assert await office.shop.count(Call, Call.conversation_id == chat_id) == 1
    assert [key for key in await office.said_by_bot(chat_id) if key.startswith("reminder")] == [
        "reminder"
    ]


async def test_without_a_key_a_person_comes_as_before(offices: OpenOffice) -> None:
    async with offices() as office:
        chat = await open_chat(office)
        assert (chat["call"], chat["can_call"]) == (None, False)
        assert code(await post(office, chat["id"])) == (409, "cannot_call")
        for _ in range(2):
            await office.wait(30)
            await office.worker.timers.run()
        assert (await office.shop.row(chat["id"])).lifecycle == "handed_over"
        assert await office.shop.count(Call, Call.conversation_id == chat["id"]) == 0


async def test_nobody_is_called_outside_the_contact_hours(office: Office) -> None:
    await office.add_brand("Example Brand", (time(9), time(18)))
    chat = await open_chat(office)
    office.set_clock(datetime(2026, 12, 21, 17, 0, tzinfo=IST))
    async with office.db.begin() as db:
        values = {"at": office.now, "id": chat["id"]}
        await db.execute(text("UPDATE messages SET created_at = :at"), values)
        await db.execute(text("UPDATE conversations SET updated_at = :at"), values)
    await office.wait(30)
    await office.worker.timers.run()
    # The reminder went out at half past five. By six the day is over.
    await office.wait(30)
    await office.worker.timers.run()
    assert (await office.shop.row(chat["id"])).lifecycle == "awaiting_customer"
    assert await office.shop.count(Call, Call.conversation_id == chat["id"]) == 0
    await office.wait(15 * 60)
    await office.worker.timers.run()
    assert (await call_of(office, chat["id"])).state == "ringing"


async def test_a_call_keeps_the_wording_that_was_recorded(office: Office) -> None:
    """Else the voice would say one thing and the chat beside it another."""
    await office.add_brand("Test Brand", tone="warm")
    chat = await open_chat(office)
    assert chat["messages"][0]["text"] == said(ABOUT, "open_not_reachable", tone="warm")
    await post(office, chat["id"])
    await post(office, chat["id"], "/answer", device=HERE)
    step = await turn(office, chat["id"])
    assert "\n".join(texts(step)) == step["chat"]["messages"][-1]["text"] == PROPOSAL


async def test_an_evaluation_never_gets_a_call(office: Office) -> None:
    chat_id = await office.shop.start()
    assert code(await post(office, chat_id)) == (404, "unknown_conversation")
    assert code(await post(office, chat_id, "/answer", device=HERE)) == (
        404,
        "unknown_conversation",
    )
    voice: Voice = office.shop.api.state.voice
    row = await office.shop.row(chat_id)
    assert not await voice.ring(chat_id, row.version)
    for _ in range(3):
        await office.wait(60)
        await office.worker.timers.run()
    assert await office.shop.count(Call, Call.conversation_id == chat_id) == 0


async def test_a_simulated_customer_never_gets_a_call(office: Office) -> None:
    chat = await open_chat(office)
    async with office.db.begin() as db:
        await db.execute(text("UPDATE conversations SET simulated = true"))
    for _ in range(2):
        await office.wait(30)
        await office.worker.timers.run()
    assert (await office.shop.row(chat["id"])).lifecycle == "handed_over"
    assert await office.shop.count(Call, Call.conversation_id == chat["id"]) == 0


async def test_nobody_is_called_after_stop(office: Office) -> None:
    chat = await open_chat(office)
    stopped = await say(office, chat["id"], "STOP")
    assert not stopped["can_call"]
    assert code(await post(office, chat["id"])) == (409, "cannot_call")
    voice: Voice = office.shop.api.state.voice
    assert not await voice.ring_now(chat["id"])
    for _ in range(3):
        await office.wait(60)
        await office.worker.timers.run()
    assert await office.shop.count(Call, Call.conversation_id == chat["id"]) == 0


async def test_a_visitor_can_skip_the_wait_but_not_the_reminder(office: Office) -> None:
    chat = await open_chat(office)
    assert chat["can_call"]
    answers = await asyncio.gather(*(post(office, chat["id"]) for _ in range(4)))
    assert {answer.status_code for answer in answers} == {200}
    ringing = answers[0].json()
    assert (ringing["call"]["state"], ringing["can_call"]) == ("ringing", False)
    opening = "title_brand_cash+open_not_reachable"
    assert await office.said_by_bot(chat["id"]) == [opening, "reminder"]
    assert (await call_of(office, chat["id"])).asked_by == "visitor"
    # While it rings, nobody else does anything about the silence.
    await office.wait(0.5)
    await office.worker.timers.run()
    assert (await office.shop.row(chat["id"])).lifecycle == "awaiting_customer"


async def test_no_call_begins_when_the_money_of_the_day_is_spent(office: Office) -> None:
    first = await answered(office)
    call = await call_of(office, first)
    async with session_factory(office.db).begin() as session:
        spent = {"provider": "sarvam", "model": "m", "outcome": "ok", "audio_ms": 1}
        session.add(
            SpeechCall(
                tenant_id=call.tenant_id,
                call_id=call.id,
                cost_inr=INR_PER_DAY,
                duration_ms=1,
                created_at=office.now,
                **spent,
            )
        )
    chat = await open_chat(office)
    assert not chat["can_call"]
    assert code(await post(office, chat["id"])) == (409, "cannot_call")
    # The open one ends, and says so.
    step = await turn(office, first)
    assert (texts(step), step["is_over"]) == ([line(CallLine.PERSON)], True)
    assert (await call_of(office, first)).outcome == "no_budget"
    assert (await office.shop.row(first)).lifecycle == "handed_over"
    for _ in range(2):
        await office.wait(30)
        await office.worker.timers.run()
    assert (await office.shop.row(chat["id"])).lifecycle == "handed_over"
    # Tomorrow there is money again.
    await office.wait(24 * 60)
    assert (await open_chat(office))["can_call"]


# --- a whole call -------------------------------------------------------------------------


async def test_a_day_and_a_yes_by_voice_book_once(office: Office) -> None:
    sarvam = listen_with(office, FakeSarvam("Tomorrow evening.", "Yes."))
    chat = await open_chat(office)
    await post(office, chat["id"])
    first = (await post(office, chat["id"], "/answer", device=HERE)).json()
    assert texts(first) == [GREETING, said("ask_day_slot")]
    assert (first["heard"], first["is_over"], first["language"]) == (None, False, "en")
    assert first["say"][1]["parts"] == [said("ask_day_slot")]

    asked = await turn(office, chat["id"])
    assert asked["heard"] == "Tomorrow evening."
    assert "\n".join(texts(asked)) == PROPOSAL
    assert asked["say"][0]["parts"] == ["Delivery:", "Tuesday", "22", "December", "evening"]
    assert office.shop.done == []

    booked = await turn(office, chat["id"])
    assert texts(booked) == [BOOKED, GOODBYE]
    assert booked["is_over"]
    assert office.shop.done_for(chat["awb"]) == [BOOK_TOMORROW]
    assert booked["chat"]["call"]["outcome"] == "completed"
    assert booked["chat"]["courier"]["next_attempt_slot"] == "evening"

    # The chat has every word of it, and says which ones were spoken.
    shown = [(m["author"], m["text"], m["spoken"]) for m in booked["chat"]["messages"]]
    assert shown == [
        ("bot", said(ABOUT, "open_not_reachable"), False),
        ("bot", said("reminder"), False),
        ("bot", said("ask_day_slot"), True),
        ("customer", "Tomorrow evening.", True),
        ("bot", PROPOSAL, True),
        ("customer", "Yes.", True),
        ("bot", BOOKED, True),
    ]
    assert await happened(office, chat["id"]) == [
        ("call_ringing", None),
        ("call_answered", None),
        ("call_ended", "completed"),
    ]
    assert len(sarvam.forms) == 2
    # After the call they can still write.
    more = await say(office, chat["id"], "thanks")
    assert more["messages"][-1]["spoken"] is False


async def test_the_call_repeats_an_open_proposal_and_a_yes_accepts_it(office: Office) -> None:
    listen_with(office, FakeSarvam("yes please"))
    chat = await open_chat(office)
    await say(office, chat["id"], "tomorrow evening")
    await post(office, chat["id"])
    first = (await post(office, chat["id"], "/answer", device=HERE)).json()
    assert "\n".join(texts(first)) == f"{GREETING}\n{PROPOSAL}"
    booked = await turn(office, chat["id"])
    assert texts(booked) == [BOOKED, GOODBYE]
    assert office.shop.done_for(chat["awb"]) == [BOOK_TOMORROW]


@pytest.mark.parametrize(
    ("language", "day", "yes"),
    [
        ("hi", "कल शाम को", "हाँ"),
        ("hinglish", "kal shaam ko", "haan"),
        ("ta", "நாளை மாலை", "ஆமாம்"),
    ],
)
async def test_every_language_can_book(office: Office, language: str, day: str, yes: str) -> None:
    listen_with(office, FakeSarvam(day, yes))
    chat_id = await answered(office, language=language)
    await turn(office, chat_id)
    booked = await turn(office, chat_id)
    spoken = Language(language)
    assert texts(booked) == [
        said(("done_reattempt", TOMORROW), language=spoken),
        line(CallLine.GOODBYE, spoken),
    ]
    assert booked["language"] == language


@pytest.mark.parametrize(
    ("language", "words"),
    [("en", "stop"), ("hi", "स्टॉप"), ("hinglish", "stop"), ("ta", "ஸ்டாப்")],
)
async def test_stop_by_voice_stops_everything(office: Office, language: str, words: str) -> None:
    listen_with(office, FakeSarvam(words))
    chat_id = await answered(office, language=language)
    step = await turn(office, chat_id)
    assert texts(step) == [said("opted_out", language=Language(language))]
    assert step["is_over"]
    assert step["chat"]["ended"]
    assert (await office.shop.row(chat_id)).lifecycle == "opted_out"
    assert (await call_of(office, chat_id)).outcome == "stopped"
    assert step["chat"]["messages"][-1]["spoken"]
    awb = step["chat"]["awb"]
    assert [op for op, _ in office.shop.done_for(awb)] == ["opt-out"]
    assert code(await speak(office, chat_id)) == (409, "call_over")


async def test_a_wish_for_a_person_ends_the_call_there(office: Office) -> None:
    listen_with(office, FakeSarvam("I want to talk to a person"))
    chat_id = await answered(office)
    step = await turn(office, chat_id)
    assert (texts(step), step["is_over"]) == ([said("handover")], True)
    assert (await call_of(office, chat_id)).outcome == "handed_over"
    assert (await office.shop.row(chat_id)).handover_reason is not None


async def test_an_amount_is_shown_but_has_no_file(office: Office) -> None:
    listen_with(office, FakeSarvam("how much do I have to pay"))
    chat_id = await answered(office)
    step = await turn(office, chat_id)
    (amount, *_) = step["say"]
    assert "Rs" in amount["text"]
    assert "[HIDDEN]" not in amount["text"]
    assert (amount["parts"], amount["is_private"]) == ([], True)
    assert not step["is_over"]


# --- addresses ----------------------------------------------------------------------------


async def test_an_address_is_not_asked_for_by_voice(office: Office) -> None:
    sarvam = listen_with(office, FakeSarvam("unused"))
    chat = await open_chat(office, reason="ADDRESS_ISSUE")
    await post(office, chat["id"])
    step = (await post(office, chat["id"], "/answer", device=HERE)).json()
    assert texts(step) == [GREETING, line(CallLine.ADDRESS_IN_CHAT)]
    assert step["is_over"]
    # The chat asks for it, and goes on. No person has to come.
    assert step["chat"]["messages"][-1]["text"] == said("ask_address")
    assert (await office.shop.row(chat["id"])).lifecycle == "awaiting_customer"
    assert (await call_of(office, chat["id"])).outcome == "address_in_chat"
    assert sarvam.forms == []
    asked = await say(office, chat["id"], ADDRESS_TEXT)
    assert "Flat 12" in asked["messages"][-1]["text"]


async def test_a_call_that_comes_to_an_address_goes_on_in_the_chat(office: Office) -> None:
    listen_with(office, FakeSarvam("the address is wrong"))
    chat_id = await answered(office)
    step = await turn(office, chat_id)
    assert texts(step)[-1] == line(CallLine.ADDRESS_IN_CHAT)
    assert said("ask_address") not in texts(step)
    assert step["chat"]["messages"][-1]["text"].endswith(said("ask_address"))
    assert step["is_over"]


async def test_a_proposal_with_an_address_is_not_read_out(office: Office) -> None:
    chat = await open_chat(office, reason="ADDRESS_ISSUE")
    await say(office, chat["id"], ADDRESS_TEXT)
    await post(office, chat["id"])
    step = (await post(office, chat["id"], "/answer", device=HERE)).json()
    assert "Flat 12" not in str(step["say"])
    assert texts(step) == [GREETING, line(CallLine.ADDRESS_IN_CHAT)]
    assert "Flat 12" in step["chat"]["messages"][-1]["text"]


# --- a call that does not work ------------------------------------------------------------


@pytest.mark.parametrize(
    "reason", ["declined", "missed", "no_microphone", "hung_up", "silent", "not_heard", "lost"]
)
async def test_a_call_without_an_answer_goes_to_a_person_with_the_reason(
    office: Office, reason: str
) -> None:
    if reason in ("declined", "missed", "no_microphone"):
        chat = await open_chat(office)
        chat_id = chat["id"]
        await post(office, chat_id)
    else:
        chat_id = await answered(office)
    for _ in range(2):
        answer = await post(office, chat_id, "/end", device=HERE, reason=reason)
        assert answer.status_code == 200
        assert answer.json()["call"]["outcome"] == reason
    assert (await happened(office, chat_id))[-2:] == [
        ("call_ended", reason),
        ("handed_over", "no_reply"),
    ]
    row = await office.shop.row(chat_id)
    assert (row.lifecycle, row.handover_reason) == ("handed_over", "no_reply")
    # They can still write, and the assistant still books.
    await say(office, chat_id, "tomorrow evening")
    booked = await say(office, chat_id, "yes")
    assert booked["messages"][-1]["text"] == BOOKED


async def test_the_page_cannot_invent_a_reason(office: Office) -> None:
    chat_id = await answered(office)
    for reason in ("completed", "stopped", "speech_failed", ""):
        answer = await post(office, chat_id, "/end", device=HERE, reason=reason)
        assert code(answer) == (422, "invalid_request")
    assert (await call_of(office, chat_id)).state == "active"


async def test_who_types_instead_goes_on_in_the_chat(office: Office) -> None:
    chat_id = await answered(office)
    typed = await say(office, chat_id, "tomorrow evening")
    assert typed["call"]["outcome"] == "typed"
    assert (typed["messages"][-1]["text"], typed["messages"][-1]["spoken"]) == (PROPOSAL, False)
    assert code(await speak(office, chat_id)) == (409, "call_over")
    # The next silence has had its reminder and its call.
    await office.wait(30)
    await office.worker.timers.run()
    assert (await office.shop.row(chat_id)).lifecycle == "handed_over"


async def test_the_button_for_typing_ends_the_call_without_a_person(office: Office) -> None:
    chat_id = await answered(office)
    await post(office, chat_id, "/end", device=HERE, reason="typed")
    assert (await office.shop.row(chat_id)).lifecycle == "awaiting_customer"


@pytest.mark.parametrize(
    ("answers", "asks", "outcome"),
    [
        ([transcript("")], CallLine.SAY_AGAIN, "not_heard"),
        ([transcript("...")], CallLine.SAY_AGAIN, "not_heard"),
        ([refusal(500, "internal_server_error")], CallLine.TROUBLE, "speech_failed"),
        ([refusal(402, "insufficient_quota_error")], CallLine.TROUBLE, "speech_failed"),
        ([httpx.ConnectError("down")], CallLine.TROUBLE, "speech_failed"),
    ],
)
async def test_after_three_turns_without_words_a_person_takes_over(
    office: Office, answers: list[Answer], asks: CallLine, outcome: str
) -> None:
    listen_with(office, FakeSarvam(*answers))
    chat_id = await answered(office)
    for _ in range(2):
        step = await turn(office, chat_id)
        assert (step["heard"], texts(step), step["is_over"]) == (None, [line(asks)], False)
    step = await turn(office, chat_id)
    assert (texts(step), step["is_over"]) == ([line(CallLine.PERSON)], True)
    assert (await happened(office, chat_id))[-2:] == [
        ("call_ended", outcome),
        ("handed_over", "no_reply"),
    ]
    assert {message.author for message in await office.messages(chat_id)} == {"bot"}


async def test_a_slow_recogniser_is_not_waited_for(office: Office) -> None:
    async def slowly() -> httpx.Response:
        await asyncio.sleep(5)
        return transcript("too late")

    listen_with(office, FakeSarvam(slowly, "tomorrow evening"))
    chat_id = await answered(office)
    assert texts(await turn(office, chat_id)) == [line(CallLine.TROUBLE)]
    # One good turn, and the bad ones are forgotten.
    assert "\n".join(texts(await turn(office, chat_id))) == PROPOSAL
    assert (await call_of(office, chat_id)).misses == 0


async def test_silence_and_bad_sound_cost_nothing(office: Office) -> None:
    sarvam = listen_with(office, FakeSarvam("yes"))
    chat_id = await answered(office)
    quiet = await speak(office, chat_id, sound=bytes(32_000))
    assert texts(quiet.json()) == [line(CallLine.SAY_AGAIN)]
    assert code(await speak(office, chat_id, sound=b"")) == (422, "bad_audio")
    assert code(await speak(office, chat_id, sound=b"\1" * 9_001)) == (422, "bad_audio")
    assert code(await speak(office, chat_id, sound=tone(15.1))) == (413, "too_much_audio")
    as_text = await office.shop.browser.post(
        f"{CHAT}/{chat_id}/call/turns",
        params={"device": HERE, "client_message_id": "a"},
        json={"text": "yes"},
    )
    assert code(as_text) == (415, "audio_only")
    assert sarvam.forms == []


async def test_a_very_long_call_ends(office: Office) -> None:
    listen_with(office, FakeSarvam("how much do I have to pay"))
    chat_id = await answered(office)
    assert office.shop.time
    office.shop.time.clock.advance(5 * 60)
    step = await turn(office, chat_id)
    assert texts(step)[-1] == line(CallLine.PERSON)
    assert (await call_of(office, chat_id)).outcome == "too_long"
    assert (await office.shop.row(chat_id)).lifecycle == "handed_over"


# --- lost connections and other windows ---------------------------------------------------


async def test_the_same_turn_again_gives_the_same_answer_and_books_once(office: Office) -> None:
    sarvam = listen_with(office, FakeSarvam("tomorrow evening", "yes", "no"))
    chat_id = await answered(office)
    await turn(office, chat_id)
    first = await turn(office, chat_id, key="the-yes")
    again = await turn(office, chat_id, key="the-yes")
    assert (again["say"], again["heard"], again["is_over"]) == (first["say"], "yes", True)
    awb = first["chat"]["awb"]
    assert office.shop.done_for(awb) == [BOOK_TOMORROW]
    assert len(sarvam.forms) == 2


async def test_a_turn_that_is_sent_twice_at_once_is_recognised_once(office: Office) -> None:
    sarvam = listen_with(office, FakeSarvam("tomorrow evening", "yes"))
    chat_id = await answered(office)
    await turn(office, chat_id)
    steps = await asyncio.gather(*(turn(office, chat_id, key="the-yes") for _ in range(3)))
    assert {tuple(texts(step)) for step in steps} == {(BOOKED, GOODBYE)}
    assert office.shop.done_for(steps[0]["chat"]["awb"]) == [BOOK_TOMORROW]
    assert len(sarvam.forms) == 2


async def test_a_page_that_disappears_is_noticed(office: Office) -> None:
    chat_id = await answered(office)
    await office.wait(2)
    await office.worker.timers.run()
    assert (await call_of(office, chat_id)).state == "active"
    await office.wait(0.5)
    await office.worker.timers.run()
    assert (await call_of(office, chat_id)).outcome == "lost"
    assert (await office.shop.row(chat_id)).lifecycle == "handed_over"


async def test_only_the_window_that_answered_can_speak(office: Office) -> None:
    chat = await open_chat(office)
    await post(office, chat["id"])
    answers = await asyncio.gather(
        post(office, chat["id"], "/answer", device=HERE),
        post(office, chat["id"], "/answer", device=THERE),
    )
    assert sorted(answer.status_code for answer in answers) == [200, 409]
    winner, loser = (HERE, THERE) if answers[0].status_code == 200 else (THERE, HERE)
    refused = answers[1] if winner == HERE else answers[0]
    assert code(refused) == (409, "other_window")
    assert code(await speak(office, chat["id"], device=loser)) == (409, "other_window")
    for reason in ("declined", "lost", "missed"):
        ended = await post(office, chat["id"], "/end", device=loser, reason=reason)
        assert code(ended) == (409, "other_window")
    assert (await speak(office, chat["id"], device=winner)).status_code == 200


async def test_pressing_answer_again_repeats_the_question(office: Office) -> None:
    chat_id = await answered(office)
    again = await post(office, chat_id, "/answer", device=HERE)
    assert texts(again.json()) == [GREETING, said("ask_day_slot")]
    keys = await office.said_by_bot(chat_id)
    assert keys.count("ask_day_slot") == 1


async def test_a_person_who_takes_over_ends_the_call(office: Office) -> None:
    chat_id = await answered(office)
    user = await office.shop.add_user(office.tenant_id)
    row = await office.shop.row(chat_id)
    assert await office.shop.engine.take_over(chat_id, user, row.version)
    assert (await call_of(office, chat_id)).outcome == "taken_over"
    assert code(await speak(office, chat_id)) == (409, "call_over")


async def test_nobody_can_take_a_call_that_does_not_exist(office: Office) -> None:
    chat = await open_chat(office)
    assert code(await post(office, chat["id"], "/answer", device=HERE)) == (409, "call_over")
    assert code(await speak(office, chat["id"])) == (409, "call_over")
    for wrong in (NOBODY, "x", "%00" * 43):
        assert code(await post(office, wrong)) == (404, "unknown_conversation")
        assert code(await speak(office, wrong)) == (404, "unknown_conversation")
        answer = await post(office, wrong, "/end", device=HERE, reason="lost")
        assert code(answer) == (404, "unknown_conversation")


async def test_other_sites_and_forms_are_refused(office: Office) -> None:
    chat = await open_chat(office)
    url = f"{CHAT}/{chat['id']}/call"
    browser = office.shop.browser
    from_outside = await browser.post(url, json={}, headers={"Sec-Fetch-Site": "cross-site"})
    assert code(from_outside) == (403, "cross_site")
    assert code(await browser.post(url, data={"a": "b"})) == (415, "json_only")


async def test_one_visitor_cannot_use_up_the_service(office: Office) -> None:
    sarvam = listen_with(office, FakeSarvam(transcript("")))
    chat = await open_chat(office)
    codes = [(await speak(office, chat["id"])).status_code for _ in range(25)]
    assert codes.count(429) == 5
    assert sarvam.forms == []


# --- what is kept -------------------------------------------------------------------------


async def test_the_price_is_kept_and_the_sound_is_not(office: Office) -> None:
    sound = tone(1.4)
    listen_with(office, FakeSarvam("blue heron, tomorrow evening"))
    chat_id = await answered(office)
    await speak(office, chat_id, sound=sound)
    async with session_factory(office.db)() as session:
        (spent,) = await session.scalars(select(SpeechCall))
    assert (spent.outcome, spent.audio_ms, str(spent.cost_inr)) == ("ok", 1400, "0.016333")
    everything = await dump(office.db)
    assert sound[2000:2020].hex() not in everything
    # The words are in the message and nowhere else.
    assert everything.count("blue heron") == 1


async def test_a_message_keeps_the_call_it_was_said_in(office: Office) -> None:
    chat_id = await answered(office)
    await turn(office, chat_id)
    call = await call_of(office, chat_id)
    kept = [(m.author, m.call_id) for m in await office.messages(chat_id)]
    assert kept == [
        ("bot", None),
        ("bot", None),
        *[("bot", call.id), ("customer", call.id), ("bot", call.id)],
    ]


def test_every_outcome_is_either_an_end_or_a_case_for_a_person() -> None:
    fine = {"completed", "stopped", "handed_over", "address_in_chat", "typed"}
    assert set(CallOutcome) - NEEDS_A_PERSON == {*fine, "taken_over", "replaced"}
