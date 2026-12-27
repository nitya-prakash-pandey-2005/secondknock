"""A day that only our own question makes clear, and an address that needs only a landmark.

All of these came out of a test on the live site: the bot showed or booked a day that nobody had
asked for, or did not understand. Today is Sunday, 27 December 2026.
"""

import time
from datetime import date, datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    BrandPolicy,
    Decision,
    DecisionContext,
    Language,
    PincodeStatus,
    Reason,
    Understanding,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.decisions.state import expects_address
from secondknock.understanding.other_day import with_the_day_meant
from secondknock.understanding.pipeline import read_with_rules
from secondknock.understanding.the_rest import says_the_rest_is_right

SUNDAY = datetime(2026, 12, 27, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(
    SUNDAY,
    "Mumbai",
    pincode=PincodeStatus.OK,
    courier_address=AddressDraft("108, Civil Lines", None, "400013"),
)
TUESDAY, WEDNESDAY = date(2026, 12, 29), date(2026, 12, 30)


def _read(before: Decision, words: str) -> Understanding:
    return read_with_rules(words, expects_address(before.state), SUNDAY.date(), before.replies)


def _answer(before: Decision, words: str) -> Decision:
    return decide(before.state, _read(before, words), CONTEXT)


WHICH_DAY = open_conversation(Reason.NOT_REACHABLE, Language.EN, BrandPolicy())
MONDAY_EVENING = _answer(WHICH_DAY, "tomorrow evening")
ADDRESS = open_conversation(Reason.ADDRESS, Language.EN, BrandPolicy())


def _shown(decision: Decision) -> tuple[date, str] | None:
    for reply in decision.replies:
        if reply.key == "detail_reattempt":
            return date.fromisoformat(reply.params["date"]), reply.params["slot"]
    return None


def test_the_first_answer_shows_monday() -> None:
    assert _shown(MONDAY_EVENING) == (date(2026, 12, 28), "evening")


@pytest.mark.parametrize(
    "words",
    [
        "29",
        "oh sorry i meant 29",
        "ok 29",
        "yes 29",
        "no, 29",
        "make it 29",
        "29 kar do",
        "nahi 29",
        "29 please",
        "one day later",
        "1 day later please",
        "next day",
        "the day after that",
        "ek din baad",
        "uske agle din",
        "एक दिन बाद",
        "அடுத்த நாள்",
        "oru naal kalichu",
    ],
)
def test_the_day_moves_from_the_day_that_we_showed(words: str) -> None:
    answer = _answer(MONDAY_EVENING, words)
    assert answer.writes == ()
    assert _shown(answer) == (TUESDAY, "evening")
    [booked] = _answer(answer, "yes").writes
    assert booked.payload == {"date": "2026-12-29", "slot": "evening"}


def test_two_days_later() -> None:
    assert _shown(_answer(MONDAY_EVENING, "2 days later")) == (WEDNESDAY, "evening")


@pytest.mark.parametrize("words", ["29", "ok 29", "29 evening", "29 kar do"])
def test_a_bare_number_answers_which_day(words: str) -> None:
    assert _read(WHICH_DAY, words).on_date == TUESDAY


@pytest.mark.parametrize("words", ["5", "2", "12", "40", "flat 29", "29 rupees", "29 b"])
def test_other_numbers_are_no_day(words: str) -> None:
    assert _read(WHICH_DAY, words).on_date is None


def test_a_bare_number_is_no_day_when_we_ask_for_the_address() -> None:
    assert _read(ADDRESS, "29").on_date is None


@pytest.mark.parametrize(
    "words",
    [
        "any day except monday",
        "except monday evening",
        "any day other than monday",
        "monday ke alawa koi bhi din",
        "monday ko chhod ke",
        "सोमवार के अलावा कोई भी दिन",
    ],
)
def test_except_monday_never_offers_monday(words: str) -> None:
    for before in (WHICH_DAY, MONDAY_EVENING):
        answer = _answer(before, words)
        assert answer.writes == ()
        shown = _shown(answer)
        assert shown is None or shown[0] != date(2026, 12, 28)


@pytest.mark.parametrize(
    "words", ["yes", "haan", "tomorrow evening", "one day after tomorrow", "stop"]
)
def test_every_other_message_stays_as_it_is(words: str) -> None:
    assert with_the_day_meant(words, MONDAY_EVENING.replies) == words


@pytest.mark.parametrize(
    ("words", "landmark"),
    [
        ("address is correct but add landmark, opposite SBI ATM", "SBI ATM"),
        ("address sahi hai, landmark SBI ATM ke saamne", "SBI ATM"),
        ("address theek hai bas landmark add karo near Shiv Mandir", "Shiv Mandir"),
        ("same address, near City Mall", "City Mall"),
        ("पता सही है, एसबीआई एटीएम के सामने", "एसबीआई एटीएम"),
        ("முகவரி சரிதான், பெட்ரோல் பங்க் எதிரே", "பெட்ரோல் பங்க்"),
    ],
)
def test_a_landmark_is_added_to_the_address_of_the_courier(words: str, landmark: str) -> None:
    shown = _answer(ADDRESS, words)
    assert shown.writes == ()
    writes = _answer(shown, "yes").writes
    [address] = [write.payload for write in writes if write.op is WriteOp.ADDRESS]
    assert address["line1"] == "108, Civil Lines"
    assert address["pincode"] == "400013"
    assert landmark in address["landmark"]


@pytest.mark.parametrize(
    "words", ["address correct karo", "address theek kar do", "address is not correct"]
)
def test_a_wish_to_correct_the_address_is_no_praise(words: str) -> None:
    assert not says_the_rest_is_right(words)


@pytest.mark.parametrize("piece", ["ok ", "one day later ", "except ", "monday ke ", "29 "])
def test_a_long_message_is_read_at_once(piece: str) -> None:
    started = time.perf_counter()
    with_the_day_meant(piece * 100, MONDAY_EVENING.replies)
    says_the_rest_is_right("address " + piece * 100)
    assert time.perf_counter() - started < 1
