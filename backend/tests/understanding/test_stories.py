"""People tell us what happened instead of naming a day. The phrases are in `stories.toml`.

Each one goes through the real rules and the real decision, and the test looks at what the
customer would read. None of them may start a write.
"""

import tomllib
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    ConversationState,
    DecisionContext,
    Intent,
    Language,
    Lifecycle,
    Reason,
    TemplateRef,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.decisions.state import HandoverReason as Why
from secondknock.decisions.state import expects_address, settled
from secondknock.understanding.pipeline import read_with_rules
from secondknock.understanding.stories import Story, far_day, leaves_us_the_choice, what_they_tell

TUESDAY = datetime(2026, 12, 22, 10, tzinfo=IST)
STORIES: dict[str, list[str]] = tomllib.loads(
    (Path(__file__).parent / "stories.toml").read_text(encoding="utf-8")
)
A_DAY = [(day, text) for day, texts in STORIES.items() if day[:1].isdigit() for text in texts]


@dataclass
class Chat:
    reason: Reason = Reason.NOT_REACHABLE
    said: list[tuple[TemplateRef, ...]] = field(default_factory=list)
    writes: list[WriteIntent] = field(default_factory=list)
    why: str | None = None

    def __post_init__(self) -> None:
        opening = open_conversation(self.reason, Language.EN, BrandPolicy())
        self.state: ConversationState = opening.state
        self.said.append(opening.replies)

    def say(self, *messages: str) -> "Chat":
        for text in messages:
            read = read_with_rules(text, expects_address(self.state), TUESDAY.date(), self.said[-1])
            decision = decide(self.state, read, DecisionContext(TUESDAY, "Pune"))
            self.state = decision.state
            self.why = decision.handover_reason
            self.writes += decision.writes
            if decision.writes:
                self.state = settled(self.state)
            self.said.append(decision.on_settled if decision.writes else decision.replies)
        return self

    @property
    def keys(self) -> list[str]:
        return [ref.key for ref in self.said[-1]]

    @property
    def days(self) -> list[str]:
        return [ref.params["date"] for ref in self.said[-1] if "date" in ref.params]


def test_the_table_covers_every_kind_of_story() -> None:
    assert len(STORIES) == 10
    assert sum(map(len, STORIES.values())) > 400


@pytest.mark.parametrize("text", STORIES["a person"])
def test_a_person_takes_over(text: str) -> None:
    chat = Chat().say(text)
    assert chat.keys == ["handover"]
    assert chat.state.lifecycle is Lifecycle.HANDED_OVER
    assert not chat.writes
    # Nobody of them asked for a person, so the desk must not say so.
    assert chat.why in {Why.SAYS_THEY_HAVE_IT, Why.WRONG_NUMBER, Why.NEEDS_HELP}


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("talk to agent", Why.ASKED_FOR_HUMAN),
        ("manager se baat karni hai", Why.ASKED_FOR_HUMAN),
        ("mujhe insaan se baat karni hai", Why.ASKED_FOR_HUMAN),
        ("I already received the parcel", Why.SAYS_THEY_HAVE_IT),
        ("parcel mil gaya, agent se baat karao", Why.SAYS_THEY_HAVE_IT),
        ("பார்சல் கிடைச்சிடுச்சு", Why.SAYS_THEY_HAVE_IT),
        ("I have already paid", Why.SAYS_THEY_PAID),
        ("maine online pay kar diya hai", Why.SAYS_THEY_PAID),
        ("पैसे दे दिए थे", Why.SAYS_THEY_PAID),
        ("ஏற்கனவே பணம் கட்டிட்டேன்", Why.SAYS_THEY_PAID),
        ("wrong number", Why.WRONG_NUMBER),
        ("गलत नंबर है", Why.WRONG_NUMBER),
        ("the parcel is damaged", Why.NEEDS_HELP),
        ("my number has changed", Why.NEEDS_HELP),
        ("give it to my neighbour", Why.NEEDS_HELP),
        ("गार्ड को दे देना", Why.NEEDS_HELP),
    ],
)
def test_the_desk_learns_why_a_person_is_needed(text: str, why: Why) -> None:
    assert Chat().say(text).why == why


def test_no_other_message_carries_such_a_reason() -> None:
    read = read_with_rules("tomorrow evening", False, TUESDAY.date(), ())
    assert read.told is None


@pytest.mark.parametrize("text", STORIES["another address"])
def test_another_place_needs_another_address(text: str) -> None:
    assert Chat().say(text).keys == ["ask_address"]


@pytest.mark.parametrize("text", STORIES["which day"] + STORIES["which other day"])
def test_only_the_day_is_missing(text: str) -> None:
    assert Chat().say(text).keys == ["ask_day_slot"]


@pytest.mark.parametrize("text", STORIES["which day after all"])
def test_who_has_no_parcel_yet_is_asked_for_a_day(text: str) -> None:
    keys = Chat().say(text).keys
    assert keys[-1] == "ask_day_slot"
    assert "not_understood" not in keys


@pytest.mark.parametrize("text", STORIES["too far away"])
def test_a_day_too_far_away_gets_the_last_possible_one(text: str) -> None:
    chat = Chat().say(text)
    assert "day_too_far" in chat.keys
    assert chat.days == ["2026-12-25"]


@pytest.mark.parametrize(("day", "text"), A_DAY)
def test_the_day_is_worked_out(day: str, text: str) -> None:
    chat = Chat().say(text)
    assert chat.days == [day]
    assert not {"not_understood", "day_too_far"} & set(chat.keys)


@pytest.mark.parametrize("text", STORIES["no story"])
def test_what_only_sounds_like_a_story(text: str) -> None:
    keys = set(Chat().say(text).keys)
    assert not keys & {"handover", "ask_address", "day_too_far"}


@pytest.mark.parametrize("reason", Reason)
@pytest.mark.parametrize("text", [text for texts in STORIES.values() for text in texts])
def test_a_story_alone_writes_nothing(text: str, reason: Reason) -> None:
    assert not Chat(reason).say(text).writes


@pytest.mark.parametrize("text", ["wrong number", "yeh galat number hai", "गलत नंबर है"])
def test_a_stranger_cannot_send_the_parcel_back(text: str) -> None:
    chat = Chat(Reason.REFUSED).say(text)
    assert chat.keys == ["handover"]
    assert not chat.say("yes", "haan").writes


@pytest.mark.parametrize(
    "text",
    ["tomorrow not possible", "kal nahi ho payega", "I have a meeting tomorrow, not possible"],
)
def test_who_refuses_a_day_is_not_offered_a_return(text: str) -> None:
    assert Chat(Reason.REFUSED).say(text).keys == ["ask_day_slot"]


def test_the_van_never_goes_to_the_old_place() -> None:
    """The day that they named with the new place is kept until we know where that place is."""
    chat = Chat().say("deliver to my office tomorrow morning")
    assert chat.keys == ["ask_address"]
    assert not chat.writes
    chat.say("Flat 9, Rose Villa, Hill Road, 400050")
    assert chat.keys[-1] == "confirm"
    assert "detail_address" in chat.keys
    chat.say("yes")
    assert WriteOp.ADDRESS in [write.op for write in chat.writes]


@pytest.mark.parametrize(
    ("text", "story"),
    [
        ("I already received the parcel", Story.HAS_IT),
        ("did I already receive the parcel?", None),
        ("mil gaya", Story.HAS_IT),
        ("nahi mila", Story.NEVER_CAME),
        ("I got your message", None),
        ("wrong number", Story.WRONG_NUMBER),
        ("the parcel is damaged", Story.FOR_A_PERSON),
        ("the parcel is not damaged", None),
        ("it was damaged so I did not take it", Story.FOR_A_PERSON),
        ("send it to my office", Story.ANOTHER_PLACE),
        ("I bought it from another shop", None),
        ("dusri jagah se le liya", None),
        ("my wife will take it", Story.SOMEONE_ELSE_TAKES_IT),
        ("can my wife take it?", Story.FOR_A_PERSON),
        ("koi na koi ghar pe hoga", None),
        ("", None),
    ],
)
def test_what_they_tell(text: str, story: Story | None) -> None:
    assert what_they_tell(text) is story


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("next week", date(2026, 12, 28)),
        ("weekend", date(2026, 12, 26)),
        ("after 10 days", date(2027, 1, 1)),
        ("do hafte baad", date(2027, 1, 5)),
        ("I am away for 5 days", date(2026, 12, 27)),
        ("0 days", None),
        ("not next week", None),
        ("tomorrow", None),
    ],
)
def test_far_day(text: str, day: date | None) -> None:
    assert far_day(text, TUESDAY.date()) == day


@pytest.mark.parametrize(
    ("text", "either"),
    [
        ("Thursday or Friday", True),
        ("kal ya parso", True),
        ("tomorrow or not at all", False),
        ("Thursday or Friday?", False),
        ("either thursday morning or friday evening, will tell", False),
        ("thursday or friday, I will let you know", False),
        ("kal ya parso, bata dunga", False),
        ("कल या परसों, बता दूंगा", False),
        ("naalaikku illana naalai marunaal, solren", False),
        ("nobody came or called. Come tomorrow", False),
    ],
)
def test_leaves_us_the_choice(text: str, *, either: bool) -> None:
    assert leaves_us_the_choice(text) is either


def test_a_booked_delivery_is_not_lost_when_they_have_the_parcel() -> None:
    """They may mean another parcel, so a person looks, and the booking stays as it is."""
    chat = Chat().say("tomorrow evening", "yes", "I already received it")
    assert [write.op for write in chat.writes] == [WriteOp.REATTEMPT]
    assert chat.keys == ["handover"]


def test_the_reading_says_that_only_a_day_was_refused() -> None:
    asked = (TemplateRef("ask_day_slot"),)
    read = read_with_rules("not tomorrow", False, TUESDAY.date(), asked)
    assert read.declines_a_time
    read = read_with_rules("cancel it", False, TUESDAY.date(), asked)
    assert not read.declines_a_time
    assert Intent.CANCEL in read.intents
