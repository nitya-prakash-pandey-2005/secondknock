"""The two endpoints exactly as the client's brief describes them, over HTTP.

The courier fails in all the ways that the brief promises. Its own record then has to show one
effect for each yes, and the customer has to read the truth.
"""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager
from functools import partial
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine

from integration.engine_support import (
    ABOUT,
    ABOUT_SETTLED,
    ADDRESS_TEXT,
    BOOK_TOMORROW,
    BOOKED,
    NEW_ADDRESS,
    RECEIVED,
    START,
    STOPPED,
    Shop,
    open_shop,
    said,
)
from integration.outbox_support import always, failing
from secondknock.api.app import create_app
from secondknock.contracts import Language
from secondknock.db.models import Conversation, Message
from tms_simulator.faults import Fault, FaultPlan, Operation

type OpenShop = Callable[..., AbstractAsyncContextManager[Shop]]
ASK_TOMORROW = said(("detail_reattempt", BOOK_TOMORROW[1]), "confirm")
ONE_ANSWER_LOST = [
    Fault.LOST_RESPONSE,
    Fault.ERROR_BEFORE,
    Fault.ERROR_AFTER,
    Fault.MALFORMED,
    Fault.ERROR_IN_200,
    Fault.RATE_LIMIT,
    Fault.SLOW,
]


@pytest.fixture
def shops(engine: AsyncEngine, database_url: str) -> OpenShop:
    return partial(open_shop, engine, database_url)


@pytest.fixture
async def shop(shops: OpenShop) -> AsyncIterator[Shop]:
    async with shops() as shop:
        yield shop


# --- the shapes in the brief -------------------------------------------------------------


async def test_a_conversation_from_start_to_booking(shop: Shop) -> None:
    started = await shop.post_start()
    assert started.status_code == 200
    body = started.json()
    assert set(body) == {"conversation_id", "messages"}
    assert body["messages"] == [{"text": said(ABOUT, "open_not_reachable")}]

    conversation = body["conversation_id"]
    answer = await shop.browser.post(
        f"{START}/{conversation}/messages", json={"text": "tomorrow evening please"}
    )
    assert answer.json() == {"messages": [{"text": ASK_TOMORROW}]}
    assert shop.done == []
    assert await shop.say(conversation, "yes") == [BOOKED]
    assert shop.done == [BOOK_TOMORROW]


async def test_it_reads_the_courier_with_the_submitted_key_and_calls_it_rarely(shop: Shop) -> None:
    conversation = await shop.start()
    # The failed attempt, and the shipment: only that one says if they have opted out.
    assert [seen.path for seen in shop.road.seen] == ["/v1/ndr", f"/v1/shipments/{shop.awb}"]
    await shop.say(conversation, "tomorrow evening")
    await shop.say(conversation, "yes")
    assert [seen.method for seen in shop.road.seen] == ["GET", "GET", "POST"]


@pytest.mark.parametrize(
    ("language", "wish", "yes"),
    [
        (Language.EN, "tomorrow evening", "yes"),
        (Language.HINGLISH, "kal shaam ko aa jao", "haan sahi hai"),
        (Language.HI, "कल शाम को आ जाइए", "हाँ, सही है"),
        (Language.TA, "நாளை மாலை வாருங்கள்", "ஆம், சரி"),
    ],
)
async def test_every_language_is_answered_in_its_own_words(
    shop: Shop, language: Language, wish: str, yes: str
) -> None:
    conversation = await shop.start(shop.new_shipment(language=language.value))
    asked = said(("detail_reattempt", BOOK_TOMORROW[1]), "confirm", language=language)
    assert await shop.say(conversation, wish) == [asked]
    done = said(("done_reattempt", BOOK_TOMORROW[1]), language=language)
    assert await shop.say(conversation, yes) == [done]


@pytest.mark.parametrize(
    ("language", "answer", "yes"),
    [
        (Language.EN, "I never ordered this", "yes"),
        (Language.HINGLISH, "maine order nahi kiya", "haan"),
        (Language.HI, "मैंने ऑर्डर नहीं किया", "हाँ"),
        (Language.TA, "நான் ஆர்டர் செய்யவில்லை", "ஆம்"),
    ],
)
async def test_who_never_ordered_it_is_not_told_that_they_refused_it(
    shop: Shop, language: Language, answer: str, yes: str
) -> None:
    awb = shop.new_shipment(
        reason_code="CUSTOMER_REFUSED",
        courier_remark="Customer says not ordered",
        language=language.value,
    )
    started = (await shop.post_start(awb)).json()
    first = said(ABOUT, "open_not_ordered", "ask_deliver_or_return", language=language)
    assert started["messages"] == [{"text": first}]
    asked = await shop.say(started["conversation_id"], answer)
    assert asked == [said("detail_return", "confirm", language=language)]
    assert shop.done_for(awb) == []
    done = await shop.say(started["conversation_id"], yes)
    assert done == [said("done_return", language=language)]
    assert [name for name, _ in shop.done_for(awb)] == ["rto"]


async def test_the_endpoints_do_not_exist_unless_they_are_switched_on(shop: Shop) -> None:
    api = create_app(shop.settings.model_copy(update={"eval_enabled": False}))
    transport = httpx.ASGITransport(api)
    async with httpx.AsyncClient(transport=transport, base_url="http://api.test") as browser:
        answer = await browser.post(START, json={"awb": shop.awb, "tms_api_key": shop.api_key})
    assert answer.status_code == 404


# --- a courier that fails ----------------------------------------------------------------

ASKS = {
    Operation.REATTEMPT: ("CUSTOMER_NOT_REACHABLE", "tomorrow evening", BOOK_TOMORROW[1]),
    Operation.ADDRESS: ("ADDRESS_ISSUE", ADDRESS_TEXT, NEW_ADDRESS),
    Operation.PREPAID: ("COD_NOT_READY", "I will pay online", {"mode": "prepaid"}),
    Operation.RTO: ("CUSTOMER_REFUSED", "cancel it, I never ordered this", None),
}
FIRST_WORDS = {
    Operation.REATTEMPT: BOOKED,
    Operation.ADDRESS: said(
        ("done_address", {"address": ", ".join(NEW_ADDRESS.values())}), "ask_day_slot"
    ),
    Operation.PREPAID: said("done_prepaid", "ask_day_slot"),
    Operation.RTO: said("done_return"),
}


@pytest.mark.parametrize("operation", ASKS)
@pytest.mark.parametrize("fault", ONE_ANSWER_LOST)
async def test_a_failure_of_the_courier_never_books_twice(
    shops: OpenShop, operation: Operation, fault: Fault
) -> None:
    reason, wish, payload = ASKS[operation]
    async with shops(failing(fault, [1, 2], operation), reason_code=reason) as shop:
        conversation = await shop.start()
        await shop.say(conversation, wish)
        assert await shop.say(conversation, "yes") == [FIRST_WORDS[operation]]
        assert [op for op, _ in shop.done] == [operation.value]
        if payload:
            assert shop.done[0][1] == payload


@pytest.mark.parametrize("fault", ONE_ANSWER_LOST)
async def test_stop_reaches_the_courier_once_whatever_fails(shops: OpenShop, fault: Fault) -> None:
    async with shops(failing(fault, [1, 2], Operation.OPT_OUT)) as shop:
        conversation = await shop.start()
        assert await shop.say(conversation, "STOP") == [STOPPED]
        assert shop.done == [("opt-out", {})]


@pytest.mark.parametrize("fault", [Fault.LOST_RESPONSE, Fault.ERROR_AFTER, Fault.ERROR_BEFORE])
async def test_a_long_failure_is_admitted_and_the_result_follows_later(
    shop: Shop, fault: Fault
) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(fault))
    assert await shop.say(conversation, "yes") == [RECEIVED]

    shop.faults()
    await shop.worker(passes=3)
    assert shop.done == [BOOK_TOMORROW]
    assert await shop.bot_texts(conversation) == [ASK_TOMORROW, RECEIVED, BOOKED]
    # The tool has no other way to see the news, so it comes with the next answer, once.
    booked = said(("already_booked", BOOK_TOMORROW[1]))
    assert await shop.say(conversation, "ok thanks") == [BOOKED, booked]
    assert await shop.say(conversation, "ok") == [booked]


async def test_a_full_minute_of_rate_limit_is_waited_out(shop: Shop) -> None:
    assert shop.time
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    for _ in range(40):
        # The tester uses the same key for other calls.
        shop.tms._tenants[shop.api_key].window.retry_after(shop.time.clock.now())
    assert await shop.say(conversation, "yes") == [BOOKED]
    assert shop.done == [BOOK_TOMORROW]


async def test_an_answer_never_takes_longer_than_the_deadline(shop: Shop) -> None:
    assert shop.time
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.ERROR_BEFORE))
    before = shop.time.timer()
    await shop.say(conversation, "yes")
    assert shop.time.timer() - before <= shop.settings.eval_deadline_seconds


async def test_a_courier_that_refuses_every_write_costs_no_minute(shop: Shop) -> None:
    """As on 26 December: reads work, and every write is answered with a 500."""
    assert shop.time
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.faults(always(Fault.ERROR_BEFORE, Operation.REATTEMPT, Operation.OPT_OUT))
    for words in ("yes", "when will it come?", "STOP"):
        before = shop.time.timer()
        answer = await shop.say(conversation, words)
        assert shop.time.timer() - before < 30, words
        assert BOOKED not in answer
    assert shop.done == []


async def test_a_start_survives_lost_answers_and_says_so_when_it_cannot(shop: Shop) -> None:
    shop.faults(failing(Fault.LOST_RESPONSE, [1, 2]))
    assert (await shop.post_start()).status_code == 200
    shop.faults(always(Fault.ERROR_BEFORE))
    answer = await shop.post_start(shop.new_shipment())
    assert answer.status_code == 503
    assert answer.json()["error"]["code"] == "courier_unavailable"


# --- the courier says no -----------------------------------------------------------------


async def test_an_unserved_or_short_pincode_is_never_written(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        conversation = await shop.start()
        short = await shop.say(conversation, ADDRESS_TEXT.replace("400021", "40002"))
        assert short == [said(("pincode_bad_format", {"pincode": "40002"}))]
        unserved = await shop.say(conversation, "999999")
        assert unserved == [said(("pincode_not_served", {"pincode": "999999"}))]
        await shop.say(conversation, "yes")
        assert shop.done == []
        assert await shop.say(conversation, "sorry, 400021") == [
            said(("detail_address", {"address": ", ".join(NEW_ADDRESS.values())}), "confirm")
        ]
        await shop.say(conversation, "yes")
        assert shop.done == [("address", NEW_ADDRESS)]


async def test_a_pincode_that_only_the_write_refuses_is_asked_again(shops: OpenShop) -> None:
    async with shops(
        always(Fault.ERROR_BEFORE, Operation.PINCODE), reason_code="ADDRESS_ISSUE"
    ) as shop:
        conversation = await shop.start()
        await shop.say(conversation, ADDRESS_TEXT.replace("400021", "999999"))
        assert await shop.say(conversation, "yes") == [
            said(("pincode_not_served", {"pincode": "999999"}))
        ]
        assert shop.done == []


async def test_the_stop_goes_out_at_once_when_the_write_before_it_is_refused(
    shops: OpenShop,
) -> None:
    async with shops(
        always(Fault.ERROR_BEFORE, Operation.PINCODE), reason_code="ADDRESS_ISSUE"
    ) as shop:
        conversation = await shop.start()
        await shop.say(conversation, ADDRESS_TEXT.replace("400021", "999999"))
        assert await shop.say(conversation, "yes. STOP") == [STOPPED]
        # No worker has run.
        assert shop.done == [("opt-out", {})]


async def test_stopped_at_the_courier_means_silence_here(shop: Shop) -> None:
    conversation = await shop.start()
    await shop.say(conversation, "tomorrow evening")
    shop.tms._tenants[shop.api_key].shipments[shop.awb].opted_out = True
    assert await shop.say(conversation, "yes") == []
    assert await shop.say(conversation, "hello?") == []
    assert (await shop.post_start()).json()["messages"] == []


async def test_opted_out_at_the_courier_before_the_first_start_means_silence(shop: Shop) -> None:
    shop.tms._tenants[shop.api_key].shipments[shop.awb].opted_out = True
    started = await shop.post_start()
    assert started.status_code == 200
    assert started.json()["messages"] == []
    assert await shop.say(started.json()["conversation_id"], "tomorrow evening") == []
    assert len(shop.road.seen) == 2
    assert shop.done == []


# --- how a shipment stands at the start --------------------------------------------------


async def write_at_the_courier(shop: Shop, action: str, body: dict[str, str]) -> None:
    async with httpx.AsyncClient(base_url=shop.settings.tms_base_url) as courier:
        answer = await courier.post(
            f"/v1/shipments/{shop.awb}/{action}",
            json=body,
            headers={"Authorization": f"Bearer {shop.api_key}"},
        )
        assert answer.status_code == 200


async def test_a_booked_shipment_is_called_booked_and_can_be_changed(shop: Shop) -> None:
    await write_at_the_courier(shop, "reattempt", BOOK_TOMORROW[1])
    started = (await shop.post_start()).json()
    booked = ("already_booked", BOOK_TOMORROW[1])
    assert started["messages"] == [{"text": said(ABOUT_SETTLED, "open_greeting", booked)}]
    conversation = started["conversation_id"]
    await shop.say(conversation, "make it the morning")
    await shop.say(conversation, "yes")
    assert shop.done[1:] == [("reattempt", {"date": "2026-12-22", "slot": "morning"})]


async def test_a_returned_shipment_says_so_and_a_change_of_mind_goes_to_a_person(
    shop: Shop,
) -> None:
    await write_at_the_courier(shop, "rto", {"reason": "refused"})
    started = (await shop.post_start()).json()
    assert started["messages"] == [
        {"text": said(ABOUT_SETTLED, "open_greeting", "return_already_sent")}
    ]
    conversation = started["conversation_id"]
    assert await shop.say(conversation, "bring it tomorrow evening") == [said("handover")]
    assert [op for op, _ in shop.done] == ["rto"]


async def test_a_shipment_with_nothing_open_says_so(shop: Shop) -> None:
    shipment = shop.tms._tenants[shop.api_key].shipments[shop.awb]
    shipment.status, shipment.ndr_open = "DELIVERED", False
    messages = (await shop.post_start()).json()["messages"]
    assert messages == [{"text": said(ABOUT_SETTLED, "open_greeting", "no_open_problem")}]


async def test_after_stop_a_new_start_stays_silent(shop: Shop) -> None:
    await shop.say(await shop.start(), "STOP")
    again = await shop.post_start()
    assert again.status_code == 200
    assert again.json()["messages"] == []
    assert await shop.say(again.json()["conversation_id"], "tomorrow evening") == []
    assert shop.done == [("opt-out", {})]


# --- starting twice ----------------------------------------------------------------------


async def test_a_repeated_start_gives_the_same_conversation(shop: Shop) -> None:
    first, second = await asyncio.gather(shop.post_start(), shop.post_start())
    third = await shop.post_start()
    assert first.json() == second.json() == third.json()
    assert await shop.count(Conversation, Conversation.id == first.json()["conversation_id"]) == 1


async def test_a_new_start_after_a_reply_replaces_the_old_conversation(shop: Shop) -> None:
    old = await shop.start()
    await shop.say(old, "tomorrow evening")
    new = await shop.start()
    assert new != old
    answer = await shop.browser.post(f"{START}/{old}/messages", json={"text": "yes"})
    assert answer.status_code == 409
    assert answer.json()["error"]["code"] == "conversation_ended"
    assert shop.done == []
    assert len(await shop.say(new, "tomorrow evening")) == 1


async def test_a_stop_in_a_replaced_conversation_still_counts(shop: Shop) -> None:
    old = await shop.start()
    await shop.say(old, "tomorrow evening")
    new = await shop.start()
    assert await shop.say(old, "yes. STOP") == [STOPPED]
    assert shop.done == [("opt-out", {})]
    assert await shop.say(new, "tomorrow evening") == []


async def test_a_new_start_waits_for_an_unfinished_write(shop: Shop) -> None:
    old = await shop.start()
    await shop.say(old, "tomorrow evening")
    shop.faults(always(Fault.ERROR_BEFORE, Operation.REATTEMPT))
    assert await shop.say(old, "yes") == [RECEIVED]
    assert (await shop.post_start()).status_code == 503
    shop.faults()
    assert shop.time
    shop.time.clock.advance(301)
    started = (await shop.post_start()).json()
    booked = ("already_booked", BOOK_TOMORROW[1])
    assert started["messages"] == [{"text": said(ABOUT_SETTLED, "open_greeting", booked)}]
    assert shop.done == [BOOK_TOMORROW]


async def test_a_start_waits_for_a_yes_that_comes_in_between(
    shops: OpenShop, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The yes is decided after the start has looked for unfinished writes."""
    async with shops(real_time=True) as shop:
        old = await shop.start()
        await shop.say(old, "tomorrow evening")
        shop.faults(FaultPlan(script=always(Fault.SLOW).script, slow_seconds=1.0))
        finish = shop.engine._finish_writes
        answers: list[asyncio.Task[list[str]]] = []

        async def then_comes_a_yes(*args: Any) -> None:
            await finish(*args)
            if not answers:
                answers.append(asyncio.create_task(shop.say(old, "yes")))
                while not shop.road.writes:
                    await asyncio.sleep(0.02)

        monkeypatch.setattr(shop.engine, "_finish_writes", then_comes_a_yes)
        started = await shop.post_start()
        assert started.status_code == 200
        assert await answers[0]
        [(op, booking)] = shop.done
        assert op == "reattempt"
        text = said(ABOUT_SETTLED, "open_greeting", ("already_booked", booking))
        assert started.json()["messages"] == [{"text": text}]


async def test_a_new_start_also_finishes_what_a_refused_write_leads_to(shops: OpenShop) -> None:
    async with shops(reason_code="ADDRESS_ISSUE") as shop:
        assert shop.time
        old = await shop.start()
        shop.faults(always(Fault.ERROR_BEFORE))
        await shop.say(old, ADDRESS_TEXT.replace("400021", "999999"))
        await shop.say(old, "yes. STOP")
        assert shop.done == []
        shop.faults()
        shop.time.clock.advance(301)
        # The courier refuses the address, and only then can the opt-out go.
        assert (await shop.post_start()).json()["messages"] == []
        assert shop.done == [("opt-out", {})]


# --- bad requests ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "status", "code"),
    [
        ({"tms_api_key": "wrong"}, 401, "bad_tms_key"),
        ({"tms_api_key": ""}, 401, "bad_tms_key"),
        ({"tms_api_key": "नमस्ते\n"}, 401, "bad_tms_key"),
        ({"tms_api_key": 5}, 422, "invalid_request"),
        ({"awb": "DLVSIM9999"}, 404, "unknown_shipment"),
        ({"awb": ""}, 404, "unknown_shipment"),
        ({"awb": "../../ndr"}, 404, "unknown_shipment"),
        ({"awb": "\ud800\u0000"}, 404, "unknown_shipment"),
        ({"awb": "A" * 100_000}, 404, "unknown_shipment"),
        ({"awb": None}, 422, "invalid_request"),
        ({"awb": ["x"]}, 422, "invalid_request"),
    ],
)
async def test_a_bad_start_gets_a_clean_answer(
    shop: Shop, change: dict[str, Any], status: int, code: str
) -> None:
    body = {"awb": shop.awb, "tms_api_key": shop.api_key} | change
    answer = await shop.browser.post(START, content=json.dumps(body), headers=JSON)
    assert (answer.status_code, answer.json()["error"]["code"]) == (status, code)


JSON = {"Content-Type": "application/json"}


async def test_fields_we_do_not_know_do_not_break_a_request(shop: Shop) -> None:
    body = {"awb": shop.awb, "tms_api_key": shop.api_key, "trace": {"id": 1}}
    started = await shop.browser.post(START, json=body)
    assert started.status_code == 200
    conversation = started.json()["conversation_id"]
    answer = await shop.browser.post(
        f"{START}/{conversation}/messages", json={"text": "tomorrow evening", "id": 7, "meta": None}
    )
    assert answer.json() == {"messages": [{"text": ASK_TOMORROW}]}


@pytest.mark.parametrize("body", ["", "{", "[]", '{"text": 5}', '{"text": null}', "{}", '"x"'])
async def test_a_message_in_the_wrong_form_is_refused(shop: Shop, body: str) -> None:
    conversation = await shop.start()
    answer = await shop.browser.post(f"{START}/{conversation}/messages", content=body, headers=JSON)
    assert (answer.status_code, answer.json()["error"]["code"]) == (422, "invalid_request")


@pytest.mark.parametrize("conversation", ["x", "a" * 43, "%00" * 43, "ü" * 43, "a" * 5000])
async def test_an_unknown_conversation_is_a_404(shop: Shop, conversation: str) -> None:
    answer = await shop.browser.post(f"{START}/{conversation}/messages", json={"text": "hi"})
    assert (answer.status_code, answer.json()["error"]["code"]) == (404, "unknown_conversation")


async def test_a_conversation_of_another_channel_is_unknown_here(shop: Shop) -> None:
    chat = await shop.open_chat(await shop.our_tenant())
    answer = await shop.browser.post(f"{START}/{chat}/messages", json={"text": "hi"})
    assert answer.status_code == 404


@pytest.mark.parametrize("words", ["", "   \n\t", "\u200b", "\u0000", "¿¿"])
async def test_nothing_readable_is_asked_again(shop: Shop, words: str) -> None:
    conversation = await shop.start()
    asked = [said("not_understood", "ask_day_slot")]
    assert await shop.say(conversation, words) == asked


async def test_folded_hands_are_no_riddle(shop: Shop) -> None:
    conversation = await shop.start()
    assert await shop.say(conversation, "🙏🙏") == [said("ask_day_slot")]


@pytest.mark.parametrize(
    "words",
    [
        "a" * 100_000,
        "stopp1ng " * 10_000,
        "नमस्ते " * 15_000,
        "?!" * 50_000,
        "delivxry tomorrxw " * 6_000,
        "dont " * 20_000,
        " \n" * 50_000 + "x",
    ],
)
async def test_a_huge_message_is_answered_quickly_and_not_kept_whole(
    shop: Shop, words: str
) -> None:
    conversation = await shop.start()
    async with asyncio.timeout(5):
        assert await shop.say(conversation, words) == [said("message_too_long")]
    kept = Message.conversation_id == conversation
    assert await shop.count(Message, kept, Message.author == "customer") == 1


@pytest.mark.parametrize(
    "words",
    [
        "bla bla bla. " * 5_000 + "STOP",
        "stop " * 20_000,
        "bla bla bla. " * 40 + "STOP. " + "bla bla bla. " * 40,
        "STOP messaging me " + "I have told you people so many times already " * 15,
        "bla " * 200 + "\nstop\n" + "bla " * 200,
    ],
    ids=["end", "nothing else", "middle", "beginning", "own line"],
)
async def test_a_stop_inside_a_very_long_message_counts(shop: Shop, words: str) -> None:
    conversation = await shop.start()
    assert await shop.say(conversation, words) == [STOPPED]
    assert shop.done == [("opt-out", {})]


async def test_broken_unicode_does_not_break_a_message(shop: Shop) -> None:
    conversation = await shop.start()
    body = '{"text": "tomorrow\\u0000 evening \\ud83d please"}'
    answer = await shop.browser.post(f"{START}/{conversation}/messages", content=body, headers=JSON)
    assert answer.json() == {"messages": [{"text": ASK_TOMORROW}]}
