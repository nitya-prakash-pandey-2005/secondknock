"""One test for each row of the tables in the design: 6.3, 6.4a, 6.6, 6.9, and 7.2.

Expected answers come from the client's brief and the design, not from the code.
"""

from dataclasses import replace
from datetime import date, datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    BrandPolicy,
    ConversationState,
    DayWord,
    Decision,
    DecisionContext,
    Intent,
    Language,
    Lifecycle,
    PincodeStatus,
    Reason,
    Slot,
    TemplateRef,
    Understanding,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.decisions.state import HandoverReason, expects_address, settled

TUESDAY = datetime(2026, 12, 22, 10, 0, tzinfo=IST)
WEDNESDAY = "2026-12-23"
THURSDAY = "2026-12-24"
FRIDAY = "2026-12-25"
SATURDAY = "2026-12-26"
MONDAY = "2026-12-28"

HOUSE = AddressDraft("12 Example Road", "Example School", "560038")
EVERYTHING = frozenset(WriteOp)

YES = Understanding(frozenset({Intent.CONFIRM}), "rule")
NO = Understanding(frozenset({Intent.DENY}), "rule")
STOP = Understanding(frozenset({Intent.OPT_OUT}), "rule")
CANCEL = Understanding(frozenset({Intent.CANCEL}), "rule")
PAY_ONLINE = Understanding(frozenset({Intent.PREPAID}), "rule")
WANTS_IT = Understanding(frozenset({Intent.RESCHEDULE}), "rule")
UNCLEAR = Understanding(frozenset({Intent.UNKNOWN}), "rule", needs_clarification=True)


def at(day: DayWord | None = None, slot: Slot | None = None, *also: Intent) -> Understanding:
    return Understanding(frozenset({Intent.RESCHEDULE, *also}), "rule", day=day, slot=slot)


def lives_at(
    line1: str | None = None, landmark: str | None = None, pincode: str | None = None
) -> Understanding:
    draft = AddressDraft(line1, landmark, pincode)
    return Understanding(frozenset({Intent.ADDRESS}), "local_address", address=draft)


def also(u: Understanding, *intents: Intent) -> Understanding:
    return replace(u, intents=u.intents | set(intents))


TOMORROW_EVENING = at(DayWord.TOMORROW, Slot.EVENING)
FULL_ADDRESS = lives_at(HOUSE.line1, HOUSE.landmark, HOUSE.pincode)


class Chat:
    """One conversation in which the courier confirms every write."""

    def __init__(
        self,
        reason: Reason = Reason.NOT_REACHABLE,
        now: datetime = TUESDAY,
        policy: BrandPolicy | None = None,
        language: Language = Language.EN,
    ) -> None:
        self.ctx = DecisionContext(now=now, city="Pune", policy=policy or BrandPolicy())
        self.last = open_conversation(reason, language, self.ctx.policy)
        self.state: ConversationState = self.last.state

    def says(self, *messages: Understanding, pincode: PincodeStatus | None = None) -> Decision:
        for u in messages:
            ctx = replace(self.ctx, pincode=pincode) if pincode else self.ctx
            self.last = decide(self.state, u, ctx)
            self.state = settled(self.last.state) if self.last.writes else self.last.state
        return self.last

    def booked(self) -> "Chat":
        assert ops(self.says(TOMORROW_EVENING, YES)) == ["reattempt"]
        return self


def keys(replies: tuple[TemplateRef, ...]) -> list[str]:
    return [ref.key for ref in replies]


def ops(decision: Decision) -> list[str]:
    return [write.op.value for write in decision.writes]


def shown(decision: Decision, key: str) -> dict[str, str]:
    """The details that one line of the reply shows to the customer."""
    return dict(next(ref for ref in decision.replies if ref.key == key).params)


def asks_to_confirm(decision: Decision) -> bool:
    return (
        not decision.writes
        and decision.state.lifecycle is Lifecycle.AWAITING_CONFIRMATION
        and keys(decision.replies)[-1] == "confirm"
    )


# --- 6.3 openings by reason -----------------------------------------------------------


@pytest.mark.parametrize(
    ("reason", "key"),
    [
        (Reason.NOT_REACHABLE, "open_not_reachable"),
        (Reason.ADDRESS, "open_address"),
        (Reason.FUTURE, "open_future"),
        (Reason.COD, "open_cod"),
        (Reason.REFUSED, "open_refused"),
        (Reason.OTHER, "open_other"),
    ],
)
def test_the_opening_fits_the_reason(reason: Reason, key: str) -> None:
    opening = open_conversation(reason, Language.TA, BrandPolicy())
    assert keys(opening.replies) == [key]
    assert opening.writes == ()
    assert opening.state.lifecycle is Lifecycle.AWAITING_CUSTOMER
    assert opening.state.language is Language.TA


# --- 6.4 exactly one confirmation -----------------------------------------------------


def test_a_day_and_slot_are_repeated_and_written_after_one_yes() -> None:
    chat = Chat()
    asked = chat.says(TOMORROW_EVENING)
    assert asks_to_confirm(asked)
    assert shown(asked, "detail_reattempt") == {"date": WEDNESDAY, "slot": "evening"}

    done = chat.says(YES)
    assert [(w.op, dict(w.payload)) for w in done.writes] == [
        (WriteOp.REATTEMPT, {"date": WEDNESDAY, "slot": "evening"})
    ]
    assert done.replies == ()
    assert done.on_settled == (
        TemplateRef("done_reattempt", {"date": WEDNESDAY, "slot": "evening"}),
    )
    assert keys(done.on_unresolved) == ["received"]
    assert done.state.lifecycle is Lifecycle.WRITING
    assert chat.state.lifecycle is Lifecycle.DONE


def test_a_yes_with_nothing_pending_writes_nothing() -> None:
    decision = Chat().says(YES)
    assert decision.writes == ()
    assert keys(decision.replies) == ["ask_day_slot"]


def test_a_second_yes_does_not_write_again() -> None:
    chat = Chat().booked()
    decision = chat.says(YES)
    assert decision.writes == ()
    assert keys(decision.replies) == ["already_booked"]


def test_a_double_tapped_yes_before_the_courier_answers_writes_once() -> None:
    chat = Chat()
    first = chat.says(TOMORROW_EVENING, YES)
    second = decide(first.state, YES, chat.ctx)
    assert second.writes == ()
    assert keys(second.replies) == ["received"]


@pytest.mark.parametrize(
    "message",
    [
        at(None, Slot.MORNING, Intent.CONFIRM),
        at(DayWord.DAY_AFTER, None, Intent.CONFIRM),
        also(YES, Intent.DISCOUNT_DEMAND),
        also(YES, Intent.CANCEL),
        also(YES, Intent.DENY),
        also(YES, Intent.PREPAID),
        also(YES, Intent.ADDRESS),
        also(lives_at(pincode="400021"), Intent.CONFIRM),
        also(YES, Intent.HUMAN),
        replace(YES, needs_clarification=True),
        at(DayWord.SUNDAY, None, Intent.CONFIRM),
    ],
    ids=[
        "changed slot",
        "changed day",
        "discount",
        "cancel",
        "no as well",
        "online payment",
        "address is wrong",
        "new pincode",
        "asks for a person",
        "unclear",
        "insists on Sunday",
    ],
)
def test_a_yes_with_something_else_is_not_a_yes(message: Understanding) -> None:
    chat = Chat()
    chat.says(TOMORROW_EVENING)
    assert chat.says(message).writes == ()


def test_a_yes_that_still_says_sunday_does_not_accept_monday() -> None:
    chat = Chat(now=datetime(2026, 12, 25, 10, 0, tzinfo=IST))
    assert shown(chat.says(at(DayWord.SUNDAY, Slot.EVENING)), "detail_reattempt")["date"] == MONDAY
    insists = chat.says(at(DayWord.SUNDAY, None, Intent.CONFIRM))
    assert insists.writes == ()
    assert keys(insists.replies) == ["day_sunday", "detail_reattempt", "confirm"]


def test_a_yes_that_repeats_the_same_time_is_a_yes() -> None:
    chat = Chat()
    chat.says(TOMORROW_EVENING)
    assert ops(chat.says(also(TOMORROW_EVENING, Intent.CONFIRM))) == ["reattempt"]


def test_yes_but_in_the_evening_voids_the_old_proposal() -> None:
    chat = Chat()
    chat.says(at(DayWord.TOMORROW, Slot.MORNING))
    changed = chat.says(at(None, Slot.EVENING, Intent.CONFIRM))
    assert asks_to_confirm(changed)
    assert shown(changed, "detail_reattempt") == {"date": WEDNESDAY, "slot": "evening"}
    written = chat.says(YES).writes
    assert [dict(w.payload) for w in written] == [{"date": WEDNESDAY, "slot": "evening"}]


def test_one_yes_confirms_several_facts_as_ordered_writes() -> None:
    chat = Chat(Reason.ADDRESS)
    asked = chat.says(TOMORROW_EVENING, also(FULL_ADDRESS, Intent.PREPAID))
    assert keys(asked.replies) == [
        "detail_address",
        "detail_prepaid",
        "detail_reattempt",
        "confirm",
    ]
    done = chat.says(YES)
    assert ops(done) == ["address", "payment-mode", "reattempt"]
    assert keys(done.on_settled) == ["done_address", "done_prepaid", "done_reattempt"]


def test_after_a_no_the_details_are_kept_but_need_a_new_yes() -> None:
    chat = Chat(Reason.ADDRESS)
    chat.says(FULL_ADDRESS, TOMORROW_EVENING)
    assert keys(chat.says(NO).replies) == ["ask_what_to_change"]
    assert chat.says(YES).writes == ()

    chat.says(NO)
    changed = chat.says(at(None, Slot.MORNING))
    assert keys(changed.replies) == ["detail_address", "detail_reattempt", "confirm"]
    assert shown(changed, "detail_reattempt") == {"date": WEDNESDAY, "slot": "morning"}


# --- missing parts --------------------------------------------------------------------


def test_only_the_missing_part_of_a_time_is_asked() -> None:
    chat = Chat()
    assert chat.says(at(DayWord.TOMORROW)).replies == (
        TemplateRef("ask_slot", {"date": WEDNESDAY}),
    )
    assert asks_to_confirm(chat.says(at(None, Slot.EVENING)))

    chat = Chat()
    assert chat.says(at(None, Slot.EVENING)).replies == (
        TemplateRef("ask_day", {"slot": "evening"}),
    )
    assert asks_to_confirm(chat.says(at(DayWord.TOMORROW)))


@pytest.mark.parametrize("reason", [Reason.NOT_REACHABLE, Reason.REFUSED, Reason.COD])
def test_wanting_the_parcel_without_a_day_asks_for_the_day(reason: Reason) -> None:
    assert keys(Chat(reason).says(WANTS_IT).replies) == ["ask_day_slot"]


def test_refused_customers_can_answer_the_opening_with_yes_or_no() -> None:
    assert keys(Chat(Reason.REFUSED).says(YES).replies) == ["ask_day_slot"]
    assert keys(Chat(Reason.REFUSED).says(NO).replies) == ["detail_return", "confirm"]


# --- 6.4a mixed messages --------------------------------------------------------------


def test_yes_and_stop_writes_the_booking_and_then_the_opt_out() -> None:
    chat = Chat()
    chat.says(TOMORROW_EVENING)
    decision = chat.says(also(YES, Intent.OPT_OUT))
    assert ops(decision) == ["reattempt", "opt-out"]
    assert decision.state.lifecycle is Lifecycle.OPTED_OUT
    assert keys(decision.on_settled) == ["done_reattempt", "opted_out"]
    assert keys(decision.on_unresolved) == ["received_before_stop", "opted_out"]


def test_a_day_and_stop_without_a_yes_only_opts_out() -> None:
    decision = Chat().says(also(TOMORROW_EVENING, Intent.OPT_OUT))
    assert ops(decision) == ["opt-out"]
    assert keys(decision.on_settled) == ["opted_out"]


def test_a_valid_request_wins_over_abuse() -> None:
    decision = Chat().says(also(TOMORROW_EVENING, Intent.ABUSE))
    assert keys(decision.replies) == ["detail_reattempt", "confirm"]


def test_a_discount_demand_with_a_day_gets_one_reply_for_both() -> None:
    decision = Chat().says(also(TOMORROW_EVENING, Intent.DISCOUNT_DEMAND))
    assert keys(decision.replies) == ["decline_discount", "detail_reattempt", "confirm"]


def test_a_valid_request_after_an_abuse_close_reopens() -> None:
    chat = Chat()
    chat.says(Understanding(frozenset({Intent.ABUSE}), "rule"))
    assert asks_to_confirm(chat.says(TOMORROW_EVENING))


def test_cancel_with_a_new_day_asks_which_one() -> None:
    decision = Chat().says(also(TOMORROW_EVENING, Intent.CANCEL))
    assert decision.writes == ()
    assert decision.state.pending is None
    assert keys(decision.replies) == ["ask_deliver_or_return"]


# --- 6.5 after an address or payment change -------------------------------------------


@pytest.mark.parametrize(
    ("message", "op", "done"),
    [(FULL_ADDRESS, "address", "done_address"), (PAY_ONLINE, "payment-mode", "done_prepaid")],
)
def test_a_fix_is_written_first_and_then_a_slot_is_offered(
    message: Understanding, op: str, done: str
) -> None:
    chat = Chat()
    decision = chat.says(message, YES)
    assert ops(decision) == [op]
    assert decision.state.needs_slot
    assert keys(decision.on_settled) == [done, "ask_day_slot"]
    assert chat.state.lifecycle is Lifecycle.AWAITING_CUSTOMER

    booking = chat.says(TOMORROW_EVENING, YES)
    assert ops(booking) == ["reattempt"]
    assert not booking.state.needs_slot
    assert settled(booking.state).lifecycle is Lifecycle.DONE


def test_a_day_given_with_the_address_is_remembered_for_the_follow_up() -> None:
    chat = Chat(Reason.ADDRESS)
    assert keys(chat.says(replace(FULL_ADDRESS, day=DayWord.TOMORROW)).replies) == [
        "detail_address",
        "confirm",
    ]
    assert chat.says(YES).on_settled[1:] == (TemplateRef("ask_slot", {"date": WEDNESDAY}),)


@pytest.mark.parametrize("message", [FULL_ADDRESS, PAY_ONLINE])
def test_a_fix_after_a_booking_keeps_the_booking(message: Understanding) -> None:
    decision = Chat().booked().says(message, YES)
    assert len(decision.writes) == 1
    assert "reattempt" not in ops(decision)
    assert not decision.state.needs_slot
    assert len(decision.on_settled) == 1


# --- 6.6 special cases ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "message", "offered", "slot", "note"),
    [
        # Friday: Monday is within three days. Thursday: it is not, so Saturday.
        (datetime(2026, 12, 25, 10, tzinfo=IST), DayWord.SUNDAY, MONDAY, "evening", "day_sunday"),
        (datetime(2026, 12, 24, 10, tzinfo=IST), DayWord.SUNDAY, SATURDAY, "evening", "day_sunday"),
        (TUESDAY, DayWord.SATURDAY, FRIDAY, "evening", "day_too_far"),
        # Today after four in the afternoon: the evening has started.
        (
            datetime(2026, 12, 22, 17, tzinfo=IST),
            DayWord.TODAY,
            WEDNESDAY,
            "morning",
            "day_past",
        ),
        # Today at one: the afternoon has started and the evening is next.
        (
            datetime(2026, 12, 22, 13, tzinfo=IST),
            DayWord.TODAY,
            "2026-12-22",
            "evening",
            "day_past",
        ),
    ],
    ids=["Sunday, Monday near", "Sunday, Monday far", "too far", "evening began", "next slot"],
)
def test_an_impossible_day_is_explained_and_the_nearest_is_offered(
    now: datetime, message: DayWord, offered: str, slot: str, note: str
) -> None:
    chat = Chat(now=now)
    wanted = Slot.AFTERNOON if now.hour == 13 else Slot.EVENING
    decision = chat.says(at(message, wanted))
    assert keys(decision.replies) == [note, "detail_reattempt", "confirm"]
    assert shown(decision, "detail_reattempt") == {"date": offered, "slot": slot}
    assert ops(chat.says(YES)) == ["reattempt"]


@pytest.mark.parametrize(
    ("status", "pincode", "key"),
    [
        (PincodeStatus.BAD_FORMAT, "40002", "pincode_bad_format"),
        (PincodeStatus.UNCHECKED, "40002", "pincode_bad_format"),
        (PincodeStatus.NOT_SERVED, "999999", "pincode_not_served"),
    ],
)
def test_a_bad_pincode_is_named_and_never_written(
    status: PincodeStatus, pincode: str, key: str
) -> None:
    chat = Chat(Reason.ADDRESS)
    decision = chat.says(lives_at(HOUSE.line1, HOUSE.landmark, pincode), pincode=status)
    assert decision.replies == (TemplateRef(key, {"pincode": pincode}),)
    assert decision.state.pending is None
    assert chat.says(YES).writes == ()


def test_a_corrected_pincode_keeps_the_house_and_landmark() -> None:
    chat = Chat(Reason.ADDRESS)
    chat.says(lives_at(HOUSE.line1, HOUSE.landmark, "40002"), pincode=PincodeStatus.BAD_FORMAT)
    asked = chat.says(lives_at(pincode="400021"), pincode=PincodeStatus.OK)
    assert shown(asked, "detail_address") == {"address": "12 Example Road, Example School, 400021"}
    assert dict(chat.says(YES).writes[0].payload) == {
        "line1": "12 Example Road",
        "landmark": "Example School",
        "pincode": "400021",
    }


@pytest.mark.parametrize("confirmed_first", [False, True], ids=["before yes", "after yes"])
def test_a_later_pincode_correction_still_sends_the_landmark(confirmed_first: bool) -> None:
    # The courier erases a landmark that a write leaves out.
    chat = Chat(Reason.ADDRESS)
    chat.says(FULL_ADDRESS)
    if confirmed_first:
        chat.says(YES)
    payload = chat.says(lives_at(pincode="400021"), YES).writes[0].payload
    assert dict(payload) == {
        "line1": "12 Example Road",
        "landmark": "Example School",
        "pincode": "400021",
    }


def test_repeating_the_house_with_a_new_pincode_keeps_the_landmark() -> None:
    chat = Chat(Reason.ADDRESS)
    chat.says(FULL_ADDRESS, lives_at("12 example road", None, "400021"))
    assert chat.says(YES).writes[0].payload["landmark"] == "Example School"


def test_a_different_place_does_not_inherit_the_old_landmark() -> None:
    chat = Chat(Reason.ADDRESS)
    asked = chat.says(FULL_ADDRESS, lives_at("7 Sample Street", None, "400021"))
    assert shown(asked, "detail_address") == {"address": "7 Sample Street, 400021"}


def test_the_third_bad_pincode_goes_to_a_person() -> None:
    chat = Chat(Reason.ADDRESS)
    bad = lives_at(HOUSE.line1, None, "40002")
    assert chat.says(bad, bad).handover_reason is None
    decision = chat.says(bad)
    assert decision.handover_reason == HandoverReason.PINCODE_FAILURES
    assert decision.state.lifecycle is Lifecycle.HANDED_OVER
    assert keys(decision.replies) == ["handover"]


def test_a_day_sent_with_a_bad_pincode_is_not_lost() -> None:
    chat = Chat(Reason.ADDRESS)
    first = lives_at(HOUSE.line1, None, "40002")
    chat.says(replace(first, day=DayWord.TOMORROW, slot=Slot.EVENING))
    assert ops(chat.says(lives_at(pincode="400021"), YES)) == ["address", "reattempt"]


def test_an_unavailable_pincode_check_does_not_stop_the_customer() -> None:
    decision = Chat(Reason.ADDRESS).says(FULL_ADDRESS, pincode=PincodeStatus.UNCHECKED)
    assert asks_to_confirm(decision)


def test_a_short_first_line_needs_the_street_and_keeps_the_house_number() -> None:
    chat = Chat(Reason.ADDRESS)
    assert keys(chat.says(lives_at("B-17", None, "560038")).replies) == ["ask_street"]
    asked = chat.says(lives_at("Example Nagar"))
    assert shown(asked, "detail_address") == {"address": "B-17, Example Nagar, 560038"}


def test_five_characters_are_enough_for_the_courier() -> None:
    assert asks_to_confirm(Chat(Reason.ADDRESS).says(lives_at("B-17A", None, "560038")))


@pytest.mark.parametrize(
    ("message", "key"),
    [
        (Understanding(frozenset({Intent.ADDRESS}), "rule"), "ask_address"),
        (lives_at(None, "Example School"), "ask_address"),
        (lives_at(None, None, "560038"), "ask_house"),
        (lives_at("12 Example Road"), "ask_pincode"),
    ],
)
def test_the_missing_address_part_is_asked_and_the_answer_stays_local(
    message: Understanding, key: str
) -> None:
    decision = Chat().says(message)
    assert keys(decision.replies) == [key]
    assert expects_address(decision.state)


def test_a_refusal_is_confirmed_once_and_then_returned() -> None:
    chat = Chat(Reason.REFUSED)
    assert keys(chat.says(CANCEL).replies) == ["detail_return", "confirm"]
    decision = chat.says(YES)
    assert ops(decision) == ["rto"]
    assert keys(decision.on_settled) == ["done_return"]
    assert chat.state.lifecycle is Lifecycle.DONE


def test_yes_cancel_it_confirms_a_return() -> None:
    assert ops(Chat().says(CANCEL, also(YES, Intent.CANCEL))) == ["rto"]


def test_no_to_a_return_asks_for_a_day_and_never_returns() -> None:
    chat = Chat(Reason.REFUSED)
    assert keys(chat.says(CANCEL, NO).replies) == ["ask_day_slot"]
    assert chat.says(YES).writes == ()


@pytest.mark.parametrize("change", [TOMORROW_EVENING, WANTS_IT, FULL_ADDRESS, PAY_ONLINE, NO])
def test_a_change_of_mind_after_a_return_goes_to_a_person(change: Understanding) -> None:
    chat = Chat()
    chat.says(CANCEL, YES)
    decision = chat.says(change)
    assert decision.writes == ()
    assert decision.handover_reason == HandoverReason.CHANGED_MIND_AFTER_RETURN
    assert chat.says(YES).writes == ()


def test_a_new_slot_after_a_booking_needs_a_new_yes_and_a_new_write() -> None:
    chat = Chat().booked()
    asked = chat.says(at(None, Slot.MORNING))
    assert asks_to_confirm(asked)
    assert shown(asked, "detail_reattempt") == {"date": WEDNESDAY, "slot": "morning"}
    assert ops(chat.says(YES)) == ["reattempt"]


def test_asking_for_the_booked_time_again_does_not_book_it_twice() -> None:
    decision = Chat().booked().says(TOMORROW_EVENING)
    assert decision.writes == ()
    assert decision.state.pending is None
    assert decision.replies == (
        TemplateRef("already_booked", {"date": WEDNESDAY, "slot": "evening"}),
    )


def test_a_dropped_change_does_not_alter_what_we_say_is_booked() -> None:
    chat = Chat().booked()
    chat.says(at(DayWord.FRIDAY, Slot.MORNING), CANCEL)
    assert chat.says(NO).replies == (
        TemplateRef("already_booked", {"date": WEDNESDAY, "slot": "evening"}),
    )


@pytest.mark.parametrize("reason", [Reason.NOT_REACHABLE, Reason.COD])
def test_a_discount_demand_is_declined_with_the_two_real_options(reason: Reason) -> None:
    decision = Chat(reason).says(Understanding(frozenset({Intent.DISCOUNT_DEMAND}), "rule"))
    assert keys(decision.replies) == ["decline_discount", "ask_deliver_or_return"]
    assert decision.writes == ()


def test_abuse_gets_one_polite_close_and_then_silence() -> None:
    chat = Chat()
    abuse = Understanding(frozenset({Intent.ABUSE}), "rule")
    first = chat.says(abuse)
    assert keys(first.replies) == ["abuse_close"]
    assert first.writes == ()
    assert first.state.lifecycle is Lifecycle.CLOSED
    assert chat.says(abuse).replies == ()


def test_off_topic_gets_one_line_and_the_delivery_question() -> None:
    off_topic = Understanding(frozenset({Intent.OFF_TOPIC}), "rule")
    assert keys(Chat().says(off_topic).replies) == ["off_topic", "ask_day_slot"]
    decision = Chat().says(TOMORROW_EVENING, off_topic)
    assert keys(decision.replies) == ["off_topic", "detail_reattempt", "confirm"]


def test_a_disputed_attempt_is_noted_and_a_new_slot_is_offered() -> None:
    disputed = Understanding(frozenset({Intent.ATTEMPT_DISPUTED}), "rule")
    decision = Chat().says(disputed)
    assert decision.state.facts.attempt_disputed
    assert keys(decision.replies) == ["noted_dispute", "ask_day_slot"]


@pytest.mark.parametrize("message", [YES, TOMORROW_EVENING, STOP, UNCLEAR, CANCEL])
def test_after_stop_nothing_is_sent_or_written(message: Understanding) -> None:
    chat = Chat()
    assert keys(chat.says(STOP).on_settled) == ["opted_out"]
    after = chat.says(message)
    assert (after.replies, after.writes, after.on_settled) == ((), (), ())
    assert after.state.lifecycle is Lifecycle.OPTED_OUT


def test_stop_works_while_a_person_holds_the_conversation() -> None:
    chat = Chat()
    chat.says(Understanding(frozenset({Intent.HUMAN}), "rule"))
    assert chat.says(TOMORROW_EVENING).replies == ()
    assert ops(chat.says(STOP)) == ["opt-out"]


def test_an_empty_or_unclear_message_asks_again() -> None:
    assert keys(Chat().says(UNCLEAR).replies) == ["not_understood", "ask_day_slot"]


# --- 6.9 cases settled during the build -----------------------------------------------


def test_a_weekday_that_is_also_today_means_today() -> None:
    decision = Chat().says(at(DayWord.TUESDAY, Slot.EVENING))
    assert shown(decision, "detail_reattempt") == {"date": "2026-12-22", "slot": "evening"}


def test_after_saturday_evening_the_next_slot_is_monday_morning() -> None:
    saturday = datetime(2026, 12, 26, 18, tzinfo=IST)
    decision = Chat(now=saturday).says(at(DayWord.TODAY, Slot.EVENING))
    assert shown(decision, "detail_reattempt") == {"date": MONDAY, "slot": "morning"}


@pytest.mark.parametrize(
    ("day", "offered", "note"),
    [
        (date(2026, 12, 20), "2026-12-22", ["day_past"]),
        (date(2026, 12, 23), WEDNESDAY, []),
        (date(2027, 1, 15), FRIDAY, ["day_too_far"]),
    ],
)
def test_a_calendar_date_follows_the_same_limits(day: date, offered: str, note: list[str]) -> None:
    decision = Chat().says(replace(at(None, Slot.EVENING), on_date=day))
    assert keys(decision.replies) == [*note, "detail_reattempt", "confirm"]
    assert shown(decision, "detail_reattempt")["date"] == offered


def test_an_address_without_a_landmark_is_not_asked_again() -> None:
    chat = Chat(Reason.ADDRESS)
    asked = chat.says(lives_at(HOUSE.line1, None, HOUSE.pincode))
    assert shown(asked, "detail_address") == {"address": "12 Example Road, 560038"}
    assert dict(chat.says(YES).writes[0].payload) == {
        "line1": "12 Example Road",
        "pincode": "560038",
    }


def test_two_changes_are_written_and_the_third_goes_to_a_person() -> None:
    chat = Chat().booked()
    assert ops(chat.says(at(None, Slot.MORNING), YES)) == ["reattempt"]
    assert ops(chat.says(at(DayWord.FRIDAY), YES)) == ["reattempt"]
    third = chat.says(at(None, Slot.EVENING))
    assert third.handover_reason == HandoverReason.TOO_MANY_CHANGES
    assert third.writes == ()


@pytest.mark.parametrize("message", [(), (TOMORROW_EVENING,)], ids=["start", "pending"])
def test_asking_for_a_person_hands_over(message: tuple[Understanding, ...]) -> None:
    # Also "already paid" and "leave it with a neighbour": the bot cannot check or promise.
    chat = Chat()
    chat.says(*message)
    decision = chat.says(also(at(DayWord.FRIDAY), Intent.HUMAN))
    assert decision.handover_reason == HandoverReason.ASKED_FOR_HUMAN
    assert keys(decision.replies) == ["handover"]
    assert decision.writes == ()
    assert decision.state.pending is None


def test_hmm_is_not_a_yes_and_is_asked_again() -> None:
    chat = Chat()
    chat.says(TOMORROW_EVENING)
    assert keys(chat.says(UNCLEAR).replies) == ["not_understood", "detail_reattempt", "confirm"]
    assert ops(chat.says(YES)) == ["reattempt"]


def test_yes_but_with_a_discount_is_declined_and_asked_again() -> None:
    chat = Chat()
    chat.says(TOMORROW_EVENING)
    decision = chat.says(also(YES, Intent.DISCOUNT_DEMAND))
    assert keys(decision.replies) == ["decline_discount", "detail_reattempt", "confirm"]


# --- time passes between the offer and the yes ----------------------------------------


def test_a_yes_after_the_offered_slot_began_gets_a_new_offer() -> None:
    chat = Chat()
    chat.says(at(DayWord.TODAY, Slot.EVENING))
    chat.ctx = replace(chat.ctx, now=datetime(2026, 12, 22, 16, 30, tzinfo=IST))
    late = chat.says(YES)
    assert late.writes == ()
    assert keys(late.replies) == ["day_past", "detail_reattempt", "confirm"]
    assert shown(late, "detail_reattempt") == {"date": WEDNESDAY, "slot": "morning"}
    assert ops(chat.says(YES)) == ["reattempt"]


# --- a new wish while the courier has not answered ------------------------------------


def test_a_change_while_the_first_write_is_unresolved_is_a_new_decision() -> None:
    chat = Chat()
    waiting = chat.says(TOMORROW_EVENING, YES).state
    change = decide(waiting, at(None, Slot.MORNING), chat.ctx)
    assert asks_to_confirm(change)
    assert shown(change, "detail_reattempt") == {"date": WEDNESDAY, "slot": "morning"}


def test_stop_while_a_write_is_unresolved_only_adds_the_opt_out() -> None:
    chat = Chat()
    waiting = chat.says(TOMORROW_EVENING, YES).state
    assert ops(decide(waiting, STOP, chat.ctx)) == ["opt-out"]


# --- brand policy ---------------------------------------------------------------------


def allows(*allowed: WriteOp) -> BrandPolicy:
    return BrandPolicy(allowed_ops=frozenset(allowed))


@pytest.mark.parametrize(
    ("reason", "policy", "key"),
    [
        (Reason.COD, allows(WriteOp.REATTEMPT, WriteOp.RTO), "open_other"),
        (Reason.REFUSED, allows(WriteOp.REATTEMPT), "open_other"),
        (Reason.ADDRESS, allows(WriteOp.RTO), "open_general"),
        (Reason.NOT_REACHABLE, allows(WriteOp.ADDRESS), "open_general"),
    ],
)
def test_the_opening_never_offers_a_forbidden_action(
    reason: Reason, policy: BrandPolicy, key: str
) -> None:
    assert keys(open_conversation(reason, Language.EN, policy).replies) == [key]


def test_without_online_payment_the_customer_is_offered_a_day() -> None:
    policy = BrandPolicy(allowed_ops=EVERYTHING - {WriteOp.PREPAID})
    decision = Chat(Reason.COD, policy=policy).says(PAY_ONLINE)
    assert keys(decision.replies) == ["prepaid_not_available", "ask_day_slot"]


@pytest.mark.parametrize(
    ("forbidden", "message"),
    [
        (WriteOp.RTO, CANCEL),
        (WriteOp.ADDRESS, FULL_ADDRESS),
        (WriteOp.REATTEMPT, TOMORROW_EVENING),
    ],
)
def test_other_forbidden_requests_go_to_a_person(
    forbidden: WriteOp, message: Understanding
) -> None:
    decision = Chat(policy=BrandPolicy(allowed_ops=EVERYTHING - {forbidden})).says(message)
    assert decision.handover_reason == HandoverReason.ACTION_NOT_ALLOWED
    assert decision.writes == ()


def test_an_action_forbidden_after_the_question_is_not_written() -> None:
    chat = Chat()
    chat.says(CANCEL)
    chat.ctx = replace(chat.ctx, policy=allows(WriteOp.REATTEMPT))
    assert chat.says(YES).writes == ()


def test_a_fix_without_a_possible_slot_is_saved_and_handed_over() -> None:
    chat = Chat(Reason.ADDRESS, policy=allows(WriteOp.ADDRESS))
    decision = chat.says(FULL_ADDRESS, YES)
    assert ops(decision) == ["address"]
    assert decision.handover_reason == HandoverReason.FIX_SAVED_NO_SLOT
    assert keys(decision.on_settled) == ["done_address", "handover"]
    assert chat.state.lifecycle is Lifecycle.HANDED_OVER


def test_opt_out_works_even_if_the_brand_does_not_list_it() -> None:
    assert ops(Chat(policy=allows(WriteOp.REATTEMPT)).says(STOP)) == ["opt-out"]


# --- language -------------------------------------------------------------------------


def test_replies_follow_the_language_the_customer_writes_in() -> None:
    chat = Chat(language=Language.HI)
    chat.says(replace(TOMORROW_EVENING, language=Language.HINGLISH))
    assert chat.state.language is Language.HINGLISH
    chat.says(YES)
    assert chat.state.language is Language.HINGLISH


def test_an_unsupported_language_falls_back_to_english() -> None:
    policy = BrandPolicy(languages=frozenset({Language.EN, Language.HI}))
    chat = Chat(policy=policy, language=Language.TA)
    assert chat.state.language is Language.EN
    assert chat.says(replace(YES, language=Language.HI)).state.language is Language.HI
    assert chat.says(replace(YES, language=Language.TA)).state.language is Language.EN


# --- wording that depends on the situation --------------------------------------------


def test_a_day_without_the_new_address_says_which_address_is_used() -> None:
    decision = Chat(Reason.ADDRESS).says(TOMORROW_EVENING)
    assert keys(decision.replies) == ["detail_reattempt", "address_unchanged", "confirm"]


def test_the_return_reason_is_never_the_customers_words() -> None:
    writes = Chat().says(CANCEL, YES).writes
    assert dict(writes[0].payload) == {"reason": "Customer does not want the parcel"}


def test_no_after_a_saved_fix_leaves_the_slot_open() -> None:
    chat = Chat()
    chat.says(PAY_ONLINE, YES)
    decision = chat.says(NO)
    assert keys(decision.replies) == ["slot_later"]
    assert decision.state.needs_slot
