"""The client's own case: "Some say I never ordered this. Sometimes the brother ordered it."

Who ordered the parcel says nothing about whether they want it. So nothing is booked, nothing is
sent back, and the customer gets our question instead of "I did not understand".
"""

import time
from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    Aside,
    BrandPolicy,
    Decision,
    DecisionContext,
    Intent,
    Language,
    PincodeStatus,
    Reason,
    Understanding,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.decisions.state import expects_address
from secondknock.understanding.asides import aside
from secondknock.understanding.pipeline import read_with_rules
from secondknock.understanding.who_ordered import says_who_ordered

CONTEXT = DecisionContext(datetime(2027, 1, 5, 10, 0, tzinfo=IST), "Pune", pincode=PincodeStatus.OK)
REFUSED = open_conversation(Reason.REFUSED, Language.EN, BrandPolicy())

SOMEBODY_DID = (
    "my brother ordered it",
    "maybe my brother ordered",
    "Oh sorry, my wife ordered this for me",
    "someone at home might have ordered it",
    "it was ordered by my son",
    "yes i ordered it",
    "mere bhai ne order kiya tha",
    "bhai ne mangwaya hoga",
    "shayad wife ne order kiya",
    "haan maine hi order kiya tha",
    "मेरे भाई ने ऑर्डर किया था",
    "शायद पत्नी ने मंगवाया होगा",
    "en thambi order pannan",
    "naan than order pannen",
    "என் தம்பி ஆர்டர் பண்ணான்",
    "அம்மா தான் ஆர்டர் பண்ணாங்க",
    "maine nahi mere bhai ne order kiya tha",
    "maine nahi, mere bhai ne kiya tha",
    "mere bhai ne order kiya tha, maine nahi",
    "not me, my brother ordered it",
    "it wasn't me, my wife did",
    "मैंने नहीं, मेरे भाई ने ऑर्डर किया था",
    "naan illa, en thambi order pannan",
    "நான் இல்ல, என் தம்பி ஆர்டர் பண்ணான்",
)
NOBODY_DID = (
    "i did not order this",
    "nobody at home ordered it",
    "ghar me kisi ne order nahi kiya",
    "maine order nahi kiya",
    "my brother ordered it but we dont want it",
)


def _read(decision: Decision, words: str) -> Understanding:
    today = CONTEXT.now.date()
    return read_with_rules(words, expects_address(decision.state), today, decision.replies)


def _keys(decision: Decision) -> list[str]:
    return [reply.key for reply in decision.replies]


@pytest.mark.parametrize("words", SOMEBODY_DID)
def test_somebody_ordered_it_so_we_ask_what_to_do(words: str) -> None:
    assert aside(words) is Aside.ORDERED
    answer = decide(REFUSED.state, _read(REFUSED, words), CONTEXT)
    assert answer.writes == ()
    assert "not_understood" not in _keys(answer)
    assert answer.state.pending is None


@pytest.mark.parametrize("words", SOMEBODY_DID)
def test_it_takes_back_a_return_that_waited_for_a_yes(words: str) -> None:
    shown = decide(REFUSED.state, _read(REFUSED, "I never ordered this"), CONTEXT)
    assert _keys(shown)[-2:] == ["detail_return", "confirm"]
    answer = decide(shown.state, _read(shown, words), CONTEXT)
    assert _keys(answer) == ["ask_deliver_or_return"]
    # A "yes" now is no yes to the return that we showed before.
    assert decide(answer.state, _read(answer, "yes"), CONTEXT).writes == ()


@pytest.mark.parametrize("words", NOBODY_DID)
def test_nobody_ordered_it_still_offers_the_return(words: str) -> None:
    assert aside(words) is not Aside.ORDERED
    read = _read(REFUSED, words)
    assert Intent.CANCEL in read.intents
    answer = decide(REFUSED.state, read, CONTEXT)
    assert answer.writes == ()
    assert _keys(answer)[-2:] == ["detail_return", "confirm"]


@pytest.mark.parametrize(
    "words",
    [
        "my brother ordered it, send it tomorrow morning",
        "bhai ne order kiya tha kal bhej do",
        "my brother cancelled it",
        "my brother will order it",
        "did my brother order it?",
        "maine nahi, mere bhai ne order kiya tha, wapas bhej do",
        "maine nahi, bhai ne bhi nahi kiya",
        "maine nahi kiya",
        "stop",
    ],
)
def test_a_message_with_anything_else_in_it_is_read_by_the_rules(words: str) -> None:
    assert aside(words) is not Aside.ORDERED


@pytest.mark.parametrize(
    "piece", ["this order ", "maybe ", "online ", "ye ", "my brother ", "maine nahi "]
)
def test_a_long_message_is_read_at_once(piece: str) -> None:
    started = time.perf_counter()
    assert not says_who_ordered("my brother ordered " + piece * 200 + "x")
    assert time.perf_counter() - started < 0.5
