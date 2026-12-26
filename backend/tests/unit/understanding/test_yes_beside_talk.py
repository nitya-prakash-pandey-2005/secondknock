"""A clear yes beside a complaint about the last attempt, a remark, or the shown time said again."""

from datetime import date

import pytest

from secondknock.contracts import Intent, TemplateRef
from secondknock.understanding.complaints import without_grumbling
from secondknock.understanding.pipeline import read_with_rules
from secondknock.understanding.words import fold

TODAY = date(2027, 1, 5)
SHOWN = (
    TemplateRef("detail_reattempt", {"date": "2027-01-06", "slot": "evening"}),
    TemplateRef("confirm"),
)


def says_yes(text: str) -> bool:
    """To exactly what was shown. "Yes, the 13th" is a yes and a new wish, so the bot shows that."""
    read = read_with_rules(text, False, TODAY, SHOWN)
    return Intent.CONFIRM in read.intents and not (
        read.needs_clarification or Intent.RESCHEDULE in read.intents
    )


@pytest.mark.parametrize(
    "text",
    [
        "the last delivery was a disaster, but ok",
        "Really upset about the missed attempt. Still, yes, Wednesday evening works.",
        "ok book it, but last time was late",
        "even though the previous attempt failed, I agree",
        "pichli baar delivery late thi lekin theek hai, bhej do",
        "delivery fail ho gayi, phir bhi haan",
        "पिछली बार डिलीवरी लेट थी, पर ठीक है",
        "pona thadava romba late, aana seri",
        "போன தடவை லேட் ஆயிடுச்சு, ஆனா சரி",
    ],
)
def test_grumbling_about_the_last_attempt_leaves_the_yes(text: str) -> None:
    assert says_yes(text)


@pytest.mark.parametrize(
    "text",
    [
        # The day we have shown is the problem
        "a bit late but ok, can it be earlier",
        "bad time, but maybe",
        "ok but that is late",
        "thoda der, haan",
        # More than grumbling
        "the parcel was broken last time but ok",
        "last delivery was bad, so cancel it",
        "worst service. whatever, ok",
        "you were late. bring it today",
        "yes but I will complain about the last delivery",
        # The yes limits itself after the grumbling
        "last time was late, ok but only after 8",
        "delivery failed but yes, if it is free",
    ],
)
def test_more_than_grumbling_is_asked_again(text: str) -> None:
    assert not says_yes(text)


@pytest.mark.parametrize(
    "text",
    [
        "yes, Wednesday evening 4 to 9 works",
        "haan, budhwar shaam 4 se 9 baje",
        "हां, बुधवार शाम 4-9 बजे",
        "ok Wednesday 6 evening",
        "yes Wednesday 6th 4-9pm",
        "Ok. My wife will be in.",
        "sure, no prob",
    ],
)
def test_the_shown_time_in_other_words_is_a_yes(text: str) -> None:
    assert says_yes(text)


@pytest.mark.parametrize(
    "text",
    [
        "yes Wednesday 7 evening",
        "yes Wednesday 13th",
        # 6 January 2027 is a Wednesday
        "yes, Thursday 6th evening",
        "yes, Wednesday 7th",
        "haan, guruvar 6 tarikh shaam",
        "haan, budhwar subah 7 se 11 baje",
        "yes, Wednesday 6 parcels",
        "Ok. My wife will be in Delhi.",
    ],
)
def test_another_time_or_another_place_is_no_yes(text: str) -> None:
    assert not says_yes(text)


@pytest.mark.parametrize(
    "text",
    [
        "sure, because your timing is perfect",
        "yes because you always come on time",
        "haan kyunki aap to kabhi late nahi hote",
        "ok, great timing",
    ],
)
def test_mocking_us_is_no_yes(text: str) -> None:
    assert not says_yes(text)


def test_only_the_grumbling_is_cut_off() -> None:
    text = "the driver was late last time. bring it to the gate, but call me"
    assert without_grumbling(fold(text)) == text
    # Nothing would be left to read.
    assert without_grumbling("the last delivery was late") == "the last delivery was late"
