""" "Changed my mind, I'll keep it", when we have just asked whether it should go back.

A return cannot be undone, so the next yes must not be a yes to it. The sentences are our own.
"""

from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    Decision,
    DecisionContext,
    Language,
    Reason,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.pipeline import read_with_rules

TUESDAY = datetime(2027, 1, 5, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(TUESDAY, "Pune")
REFUSED = open_conversation(Reason.REFUSED, Language.EN, BrandPolicy())


def _say(before: Decision, words: str) -> Decision:
    read = read_with_rules(words, False, TUESDAY.date(), before.replies)
    return decide(before.state, read, CONTEXT)


RETURN = _say(REFUSED, "I don't want it, return it")


@pytest.mark.parametrize(
    "words",
    [
        "changed my mind, i'll keep it",
        "Changed my mind, I will keep the parcel. Can you bring it?",
        "I changed my mind and we will keep it",
    ],
)
def test_who_keeps_it_never_sends_it_back_with_the_next_yes(words: str) -> None:
    asked = _say(RETURN, words)
    assert asked.writes == ()
    assert "detail_return" not in [reply.key for reply in asked.replies]
    assert _say(asked, "yes").writes == ()


@pytest.mark.parametrize("words", ["i dont want to keep it", "I don't think I'll keep it"])
def test_who_does_not_keep_it_is_asked_about_the_return_again(words: str) -> None:
    assert "detail_return" in [reply.key for reply in _say(RETURN, words).replies]


def test_a_yes_still_sends_it_back() -> None:
    assert [write.op for write in _say(RETURN, "yes").writes] == [WriteOp.RTO]
