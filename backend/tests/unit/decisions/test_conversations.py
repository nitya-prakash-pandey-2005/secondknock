"""Whole conversations: real sentences, the real rules, and the simulated courier.

Nothing is faked between the customer's words and the courier's records. Only the pincode
check is done here, because it belongs to the caller of `decide`.
"""

import tomllib
from datetime import datetime, timedelta
from importlib.resources import files

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    DecisionContext,
    Intent,
    Language,
    Lifecycle,
    PincodeStatus,
    Reason,
)
from secondknock.decisions.decide import decide, on_rejected, open_conversation
from secondknock.decisions.state import expects_address, is_pincode, settled
from secondknock.replies.render import render_message
from secondknock.understanding.rules import understand_by_rules
from tms_simulator import courier
from tms_simulator.faults import Operation

MONDAY = datetime(2026, 12, 21, 10, 0, tzinfo=IST)


class Phone:
    """A customer's side of one conversation about one simulated shipment."""

    def __init__(self, reason: Reason, language: Language, now: datetime = MONDAY) -> None:
        self.now = now
        address = courier.Address("Flat 1, Example Street", "Pune", "411021", "Old landmark")
        self.shipment = courier.Shipment(
            courier.Ndr(
                ndr_id="NDR1",
                awb="DLV1",
                brand="Example",
                reason_code=reason.value,
                courier_remark="",
                attempted_at=now - timedelta(hours=1),
                customer_name="Example Name",
                phone="9000000001",
                preferred_language=language.value,
                address=address,
            ),
            address,
        )
        opening = open_conversation(reason, language, BrandPolicy())
        self.state = opening.state
        self.inbox = [render_message(opening.replies, self.state.language)]

    def send(self, text: str) -> str:
        """Send a message and return the answer, after any courier writes."""
        u = understand_by_rules(text, expects_address(self.state), self.now.date())
        ctx = DecisionContext(
            self.now, "Pune", pincode=_check(u.address.pincode if u.address else None)
        )
        decision = decide(self.state, u, ctx)
        self.state = decision.state
        replies = decision.replies
        if decision.writes:
            replies = decision.on_settled
            for write in decision.writes:
                try:
                    operation = Operation(write.op.value)
                    courier.write(self.shipment, operation, write.payload, None, self.now)
                except courier.Refused as refused:
                    rejected = on_rejected(self.state, write.op, refused.code, ctx)
                    assert not rejected.writes
                    self.state, replies = rejected.state, rejected.replies
                    break
            else:
                self.state = settled(self.state)
        answer = render_message(replies, self.state.language)
        self.inbox.append(answer)
        return answer

    @property
    def effects(self) -> list[tuple[str, dict[str, object]]]:
        return [(effect.operation.value, dict(effect.payload)) for effect in self.shipment.effects]


def _check(pincode: str | None) -> PincodeStatus:
    if pincode is None:
        return PincodeStatus.UNCHECKED
    if not is_pincode(pincode):
        return PincodeStatus.BAD_FORMAT
    served = pincode in courier.SERVED_PINCODES
    return PincodeStatus.OK if served else PincodeStatus.NOT_SERVED


BOOKED_TUESDAY_EVENING = [("reattempt", {"date": "2026-12-22", "slot": "evening"})]


@pytest.mark.parametrize(
    ("language", "request_text", "yes"),
    [
        (Language.EN, "please deliver tomorrow evening", "yes"),
        (Language.HINGLISH, "kal shaam ko bhej do", "haan"),
        (Language.HI, "कल शाम को भेज दीजिए", "हाँ"),
        (Language.TA, "நாளை மாலை அனுப்புங்கள்", "ஆம்"),
    ],
)
def test_a_booking_in_each_language(language: Language, request_text: str, yes: str) -> None:
    phone = Phone(Reason.NOT_REACHABLE, language)
    phone.send(request_text)
    assert phone.effects == []
    phone.send(yes)
    assert phone.effects == BOOKED_TUESDAY_EVENING
    assert phone.state.lifecycle is Lifecycle.DONE
    assert phone.state.language is language


def test_haan_but_shaam_ko_books_the_evening_after_a_second_yes() -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.HINGLISH)
    phone.send("kal subah bhej do")
    assert "shaam" in phone.send("Haan but shaam ko")
    assert phone.effects == []
    phone.send("haan")
    assert phone.effects == BOOKED_TUESDAY_EVENING


def test_a_wrong_pincode_and_its_correction_store_the_whole_address() -> None:
    phone = Phone(Reason.ADDRESS, Language.HINGLISH)
    answer = phone.send("Address galat hai. Flat 7, Sample Heights, City Mall ke paas, 40002")
    assert "40002" in answer
    assert "Flat 7, Sample Heights" in phone.send("Sorry, 400021 hai")
    assert phone.effects == []
    phone.send("haan sahi hai")
    stored = phone.shipment.address
    assert (stored.line1, stored.landmark, stored.pincode) == (
        "Flat 7, Sample Heights",
        "City Mall",
        "400021",
    )
    # An address change books nothing, so a slot is offered next.
    assert phone.shipment.next_attempt is None
    phone.send("kal shaam ko bhej do")
    phone.send("haan")
    assert phone.shipment.next_attempt == {"date": "2026-12-22", "slot": "evening"}


def test_yes_correct_stop_books_and_then_opts_out() -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.EN)
    phone.send("tomorrow evening please")
    phone.send("Yes, correct. STOP")
    assert [name for name, _ in phone.effects] == ["reattempt", "opt-out"]
    assert phone.send("tomorrow morning") == ""
    assert len(phone.effects) == 2


def test_a_return_and_a_change_of_mind_never_reach_the_courier_twice() -> None:
    phone = Phone(Reason.REFUSED, Language.EN)
    phone.send("I don't want it")
    phone.send("yes")
    assert [name for name, _ in phone.effects] == ["rto"]
    phone.send("Actually I want it, deliver tomorrow evening")
    phone.send("yes")
    assert [name for name, _ in phone.effects] == ["rto"]
    assert phone.state.lifecycle is Lifecycle.HANDED_OVER


def test_midnight_between_the_offer_and_the_yes() -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.EN, now=MONDAY)
    phone.send("today evening")
    phone.now = datetime(2026, 12, 22, 0, 5, tzinfo=IST)
    phone.send("yes")
    assert phone.effects == []
    phone.send("yes")
    assert phone.effects == BOOKED_TUESDAY_EVENING


@pytest.mark.parametrize(
    "doubt",
    [
        "Yes, wait",
        "haan baad mein",
        "yes but only if he calls first",
        "yes but the address is old",
        "right, and who are you?",
        "ok I got the parcel already",
    ],
)
def test_a_yes_with_a_doubt_books_nothing_and_a_plain_one_then_does(doubt: str) -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.EN)
    phone.send("tomorrow evening")
    phone.send(doubt)
    assert phone.effects == []
    phone.send("tomorrow evening")
    phone.send("yes please")
    assert phone.effects == BOOKED_TUESDAY_EVENING


@pytest.mark.parametrize(
    "correction", ["actually no make it evening", "nahi, shaam ko", "no, evening"]
)
def test_a_correction_is_proposed_again(correction: str) -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.EN)
    phone.send("tomorrow morning")
    phone.send(correction)
    assert phone.effects == []
    phone.send("yes")
    assert phone.effects == BOOKED_TUESDAY_EVENING


@pytest.mark.parametrize("short_yes", ["ji", "जी", "y", "go ahead", "kar do", "பண்ணுங்க"])
def test_a_short_yes_books(short_yes: str) -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.EN)
    phone.send("22 December evening")
    phone.send(short_yes)
    assert phone.effects == BOOKED_TUESDAY_EVENING


@pytest.mark.parametrize("short_yes", ["ji", "go ahead", "kar do"])
def test_a_short_yes_without_an_open_question_books_nothing(short_yes: str) -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.EN)
    phone.send(short_yes)
    assert phone.effects == []
    assert phone.state.lifecycle is Lifecycle.AWAITING_CUSTOMER


def test_any_time_is_proposed_and_confirmed() -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.EN)
    phone.send("tomorrow")
    assert "evening" in phone.send("anytime")
    phone.send("yes")
    assert phone.effects == BOOKED_TUESDAY_EVENING


def test_a_right_address_and_a_lazy_driver() -> None:
    phone = Phone(Reason.ADDRESS, Language.EN)
    assert "Which day" in phone.send("The address is correct, your driver is lazy")
    phone.send("tomorrow evening")
    phone.send("yes")
    assert phone.effects == BOOKED_TUESDAY_EVENING


def test_ordinary_questions_do_not_end_the_conversation() -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.EN)
    for question in ("who is this?", "what is in the parcel?", "how much do I have to pay?"):
        phone.send(question)
    phone.send("tomorrow evening")
    assert "not confirmed yet" in phone.send("is it confirmed?")
    phone.send("yes")
    assert "booked for" in phone.send("is it confirmed?")
    assert phone.effects == BOOKED_TUESDAY_EVENING


# --- the replies ask for words that we understand -------------------------------------


@pytest.mark.parametrize("language", list(Language))
def test_the_words_we_tell_customers_to_write_are_understood(language: Language) -> None:
    path = files("secondknock.replies") / "templates" / f"{language.value}.toml"
    replies = tomllib.loads(path.read_text(encoding="utf-8"))["replies"]

    yes = {"en": "Yes", "hinglish": "Haan", "hi": "हाँ", "ta": "ஆம்"}[language.value]
    assert yes in replies["confirm"]
    assert understand_by_rules(yes, False).intents == {Intent.CONFIRM}

    def quoted(key: str) -> str:
        return str(replies[key]).rsplit(":", 1)[1].strip(" .।")

    assert Intent.HUMAN in understand_by_rules(quoted("abuse_close"), False).intents
    assert Intent.RESCHEDULE in understand_by_rules(quoted("return_already_sent"), False).intents
    assert Intent.OPT_OUT in understand_by_rules("STOP", False).intents


def test_a_language_change_is_followed() -> None:
    phone = Phone(Reason.NOT_REACHABLE, Language.HI)
    phone.send("kal shaam ko bhej do")
    assert phone.state.language is Language.HINGLISH
