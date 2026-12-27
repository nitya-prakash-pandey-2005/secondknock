"""Taking a yes back, without a database. The expected answers come from the design, sections 7
and 8: one decision at most one action, and the truth about it."""

from dataclasses import replace
from datetime import date, datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    ConversationState,
    DayWord,
    DecisionContext,
    Facts,
    Intent,
    Language,
    Lifecycle,
    Pending,
    Reason,
    Slot,
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.state import record
from secondknock.decisions.withdrawal import (
    Ending,
    Refusal,
    Withdrawal,
    let_go,
    on_withdrawn,
    refused_after_booking,
    refused_before_booking,
    undo,
    what_is_refused,
    withdrawal,
)

TUESDAY = datetime(2026, 12, 22, 10, 0, tzinfo=IST)
CTX = DecisionContext(now=TUESDAY, city="Pune")
EVENING = WriteIntent(WriteOp.REATTEMPT, {"date": "2026-12-23", "slot": "evening"})
ADDRESS = WriteIntent(WriteOp.ADDRESS, {"line1": "12 Example Road", "pincode": "560038"})
RTO = WriteIntent(WriteOp.RTO, {"reason": "refused"})
BOOKING = frozenset({WriteOp.REATTEMPT})


def writing(*writes: WriteIntent, facts: Facts | None = None) -> ConversationState:
    return ConversationState(
        Lifecycle.WRITING,
        Reason.NOT_REACHABLE,
        Language.EN,
        facts=facts or Facts(),
        pending=Pending(writes),
    )


def meaning(*intents: Intent, slot: Slot | None = None, unclear: bool = False) -> Understanding:
    return Understanding(
        frozenset(intents),
        "rule",
        day=DayWord.TOMORROW if slot else None,
        slot=slot,
        needs_clarification=unclear,
    )


BOOKED = replace(
    writing(),
    lifecycle=Lifecycle.DONE,
    pending=None,
    facts=Facts(on_date=date(2026, 12, 23), slot=Slot.EVENING),
)


def test_a_booking_that_they_refuse_later_goes_to_a_person_with_the_truth() -> None:
    for state in (BOOKED, replace(BOOKED, lifecycle=Lifecycle.AWAITING_CUSTOMER)):
        decision = refused_after_booking(state, meaning(Intent.UNKNOWN), CTX, Refusal.VISIT)
        assert decision
        assert decision.handover_reason == "withdrawn_too_late"
        assert [ref.key for ref in decision.replies] == ["done_reattempt", "handover"]
        assert decision.replies[0].params == {"date": "2026-12-23", "slot": "evening"}


@pytest.mark.parametrize(
    ("state", "u", "refused"),
    [
        (BOOKED, meaning(Intent.UNKNOWN), None),
        (BOOKED, meaning(Intent.UNKNOWN), Refusal.RETURN),
        # They named another time, asked for a person or a return, or said STOP.
        (BOOKED, meaning(Intent.RESCHEDULE, slot=Slot.MORNING), Refusal.VISIT),
        (BOOKED, meaning(Intent.HUMAN), Refusal.VISIT),
        (BOOKED, meaning(Intent.CANCEL), Refusal.VISIT),
        (BOOKED, meaning(Intent.OPT_OUT), Refusal.VISIT),
        # Nothing is booked, the day is over, or a question of ours is open.
        (replace(BOOKED, facts=Facts()), meaning(Intent.UNKNOWN), Refusal.VISIT),
        (
            replace(BOOKED, facts=Facts(on_date=date(2026, 12, 21), slot=Slot.EVENING)),
            meaning(Intent.UNKNOWN),
            Refusal.VISIT,
        ),
        (
            replace(BOOKED, facts=replace(BOOKED.facts, cancel=True)),
            meaning(Intent.UNKNOWN),
            Refusal.VISIT,
        ),
        (
            replace(BOOKED, lifecycle=Lifecycle.AWAITING_CONFIRMATION, pending=Pending((ADDRESS,))),
            meaning(Intent.UNKNOWN),
            Refusal.VISIT,
        ),
        (replace(BOOKED, lifecycle=Lifecycle.HANDED_OVER), meaning(Intent.UNKNOWN), Refusal.VISIT),
        (replace(BOOKED, lifecycle=Lifecycle.OPTED_OUT), meaning(Intent.UNKNOWN), Refusal.VISIT),
    ],
)
def test_every_other_message_after_a_booking_is_for_decide(
    state: ConversationState, u: Understanding, refused: Refusal | None
) -> None:
    assert refused_after_booking(state, u, CTX, refused) is None


@pytest.mark.parametrize(
    "words",
    [
        "cancel the booking",
        "nahi nahi, ye booking cancel karo",
        "बुकिंग कैंसिल कर दो",
        "sorry, ippo book panna venam",
        "சாரி, இப்போ புக் பண்ண வேணாம்",
        "புக்கிங் வேணாம்",
    ],
)
def test_to_cancel_the_booking_is_no_wish_for_a_return(words: str) -> None:
    """The rules read "cancel" here. After a booking it speaks about the visit."""
    refused = what_is_refused(words)
    assert refused is Refusal.BOOKING
    decision = refused_after_booking(BOOKED, meaning(Intent.CANCEL), CTX, refused)
    assert decision
    assert decision.writes == ()
    assert decision.handover_reason == "withdrawn_too_late"
    assert [ref.key for ref in decision.replies] == ["done_reattempt", "handover"]
    # Without a booking the same words are for `decide`.
    assert refused_before_booking(OPEN, meaning(Intent.CANCEL), CTX, refused) is None


@pytest.mark.parametrize("words", ["सॉरी, अभी बुक मत करना", "बुक मत करो", "புக் பண்ணாதீங்க"])
def test_do_not_book_it_is_read_in_every_script(words: str) -> None:
    assert what_is_refused(words) is Refusal.VISIT


@pytest.mark.parametrize(
    ("words", "refused"),
    [
        ("cancel the order", None),
        ("order cancel karo", None),
        ("cancel the booking and return the parcel", None),
        ("is my booking cancelled?", None),
        ("booking cancel ho gayi?", None),
        ("बुक कर दो", None),
        ("புக் பண்ணுங்க", None),
        ("booking cancel mat karo", Refusal.RETURN),
    ],
)
def test_these_do_not_cancel_the_booking(words: str, refused: Refusal | None) -> None:
    assert what_is_refused(words) is refused


OPEN = replace(writing(), lifecycle=Lifecycle.AWAITING_CUSTOMER, pending=None)
ASKED = replace(writing(EVENING), lifecycle=Lifecycle.AWAITING_CONFIRMATION)


@pytest.mark.parametrize("intent", [Intent.UNKNOWN, Intent.DENY])
def test_do_not_send_it_answers_an_open_question(intent: Intent) -> None:
    """Nothing is booked yet, so nobody has to undo anything, and nothing may be booked now."""
    for state in (OPEN, replace(ASKED, not_understood=2)):
        decision = refused_before_booking(state, meaning(intent, unclear=True), CTX, Refusal.VISIT)
        assert decision
        assert [ref.key for ref in decision.replies] == ["ask_deliver_or_return"]
        assert decision.writes == ()
        assert decision.state.lifecycle is Lifecycle.AWAITING_CUSTOMER
        assert decision.state.not_understood == 0


def test_do_not_send_it_to_a_parcel_that_was_refused_offers_the_return() -> None:
    state = replace(OPEN, reason=Reason.REFUSED)
    decision = refused_before_booking(state, meaning(Intent.UNKNOWN), CTX, Refusal.VISIT)
    assert decision
    assert [ref.key for ref in decision.replies] == ["detail_return", "confirm"]
    assert decision.writes == ()


def test_do_not_send_it_back_keeps_the_parcel() -> None:
    state = replace(OPEN, reason=Reason.REFUSED)
    for intent in (Intent.UNKNOWN, Intent.DENY):
        decision = refused_before_booking(state, meaning(intent), CTX, Refusal.RETURN)
        assert decision
        assert [ref.key for ref in decision.replies] == ["ask_day_slot"]


@pytest.mark.parametrize(
    ("state", "u", "refused"),
    [
        (ASKED, meaning(Intent.UNKNOWN), None),
        # They named another time, asked for a person or a return, or said STOP.
        (ASKED, meaning(Intent.RESCHEDULE, slot=Slot.MORNING), Refusal.VISIT),
        (ASKED, meaning(Intent.HUMAN), Refusal.VISIT),
        (ASKED, meaning(Intent.CANCEL), Refusal.VISIT),
        (ASKED, meaning(Intent.OPT_OUT), Refusal.VISIT),
        (ASKED, replace(meaning(Intent.DENY), declines_a_time=True), Refusal.VISIT),
        # To "Shall we send it back?" it may mean both.
        (replace(ASKED, pending=Pending((RTO,))), meaning(Intent.UNKNOWN), Refusal.VISIT),
        # Something is booked or being written, or we no longer answer.
        (BOOKED, meaning(Intent.UNKNOWN), Refusal.VISIT),
        (replace(ASKED, facts=BOOKED.facts), meaning(Intent.UNKNOWN), Refusal.VISIT),
        (writing(EVENING), meaning(Intent.UNKNOWN), Refusal.VISIT),
        (replace(OPEN, lifecycle=Lifecycle.HANDED_OVER), meaning(Intent.UNKNOWN), Refusal.VISIT),
        (replace(OPEN, lifecycle=Lifecycle.OPTED_OUT), meaning(Intent.UNKNOWN), Refusal.VISIT),
    ],
)
def test_every_other_message_before_a_booking_is_for_decide(
    state: ConversationState, u: Understanding, refused: Refusal | None
) -> None:
    assert refused_before_booking(state, u, CTX, refused) is None


@pytest.mark.parametrize(
    "words",
    ["wapas mat bhejo", "वापस मत भेजो", "please wapas mat karna", "thiruppi anuppadhinga"],
)
def test_do_not_send_it_back_refuses_no_visit(words: str) -> None:
    assert what_is_refused(words) is not Refusal.VISIT


@pytest.mark.parametrize(
    "words",
    [
        "don't book it",
        "Dont come",
        "do not deliver it",
        "please don't send it tomorrow",
        "no, don't come, I am travelling",
        "don't do it",
        "mat bhejo",
        "nahi aana",
        "book mat karo",
        "मत भेजो",
        "anuppadheenga",
        "don't book it. I am away until 5 pm",
        "who is this? don't send it",
        "don't send it thanks",
    ],
)
def test_words_that_refuse_a_visit(words: str) -> None:
    assert what_is_refused(words) is Refusal.VISIT


@pytest.mark.parametrize(
    "words",
    [
        "yes",
        "no",
        "book it",
        "don't worry, come tomorrow",
        "why don't you come?",
        "don't send the link",
        "don't come before 5 pm",
        "5 baje se pehle mat aana",
        "don't come until 5",
        "I can't come down",
        "nobody came",
        "don't call me",
        "please come, don't forget",
        "did you not send it?",
        "is it not booked yet?",
    ],
)
def test_words_that_do_not(words: str) -> None:
    assert what_is_refused(words) is None


def test_a_refused_return_is_not_a_refused_visit() -> None:
    assert what_is_refused("don't cancel it") is Refusal.RETURN
    assert what_is_refused("cancel mat karo") is Refusal.RETURN


@pytest.mark.parametrize(
    ("u", "refused", "expected"),
    [
        (meaning(Intent.DENY), None, Withdrawal(BOOKING, for_good=True)),
        (meaning(Intent.UNKNOWN, unclear=True), Refusal.VISIT, Withdrawal(BOOKING, for_good=True)),
        (meaning(Intent.CANCEL), None, Withdrawal(BOOKING, for_good=False)),
        (
            meaning(Intent.RESCHEDULE, slot=Slot.MORNING),
            None,
            Withdrawal(BOOKING, for_good=False),
        ),
        # The same day again changes nothing, unless they say not to come then.
        (
            meaning(Intent.RESCHEDULE, slot=Slot.EVENING),
            None,
            Withdrawal(frozenset(), for_good=False),
        ),
        (
            meaning(Intent.RESCHEDULE, slot=Slot.EVENING),
            Refusal.VISIT,
            Withdrawal(BOOKING, for_good=True),
        ),
        (
            meaning(Intent.RESCHEDULE, unclear=True),
            None,
            Withdrawal(BOOKING, for_good=False),
        ),
        (meaning(Intent.PREPAID), None, Withdrawal(frozenset(), for_good=False)),
        (meaning(Intent.CONFIRM), None, None),
        (meaning(Intent.CONFIRM, Intent.DENY), None, None),
        (meaning(Intent.HUMAN), None, None),
        (meaning(Intent.UNKNOWN, unclear=True), None, None),
        (meaning(Intent.DENY), Refusal.RETURN, Withdrawal(frozenset(), for_good=True)),
    ],
)
def test_what_a_message_takes_back(
    u: Understanding, refused: Refusal | None, expected: Withdrawal | None
) -> None:
    assert withdrawal(writing(EVENING), u, CTX, BOOKING, refused=refused) == expected


def test_a_bare_no_counts_only_while_we_are_writing() -> None:
    no = meaning(Intent.DENY)
    for lifecycle in set(Lifecycle) - {Lifecycle.WRITING}:
        state = replace(writing(EVENING), lifecycle=lifecycle)
        assert withdrawal(state, no, CTX, BOOKING, refused=None) is None
        clear = withdrawal(state, no, CTX, BOOKING, refused=Refusal.VISIT)
        assert clear == Withdrawal(BOOKING, for_good=True)


def test_do_not_come_agrees_with_a_return() -> None:
    sending = frozenset({WriteOp.RTO})
    unknown = meaning(Intent.UNKNOWN, unclear=True)
    taken = withdrawal(writing(RTO), unknown, CTX, sending, refused=Refusal.VISIT)
    assert taken == Withdrawal(frozenset(), for_good=True)


def test_letting_go_keeps_the_old_day_as_a_wish_only() -> None:
    state = let_go(writing(ADDRESS, EVENING), [EVENING])
    assert state.lifecycle is Lifecycle.AWAITING_CUSTOMER
    assert state.pending == Pending((EVENING,))
    assert state.facts.address.pincode == "560038"
    assert (state.facts.on_date, state.needs_slot) == (None, True)


def test_undoing_gives_the_older_booking_back() -> None:
    before = writing(facts=Facts(on_date=date(2026, 12, 24), slot=Slot.MORNING))
    noted = record(before, [EVENING])
    assert noted.reschedules == 1
    assert undo(noted, [EVENING], (date(2026, 12, 24), Slot.MORNING)) == before
    assert undo(record(writing(), [EVENING]), [EVENING], None) == writing()


ENDING = Ending(
    writes=(EVENING,),
    done=(),
    too_late=(),
    for_good=True,
    is_awaited=True,
    has_newer_wish=False,
    others_open=False,
)
MOVED_ON = replace(ENDING, for_good=False, is_awaited=False)


def late(ending: Ending) -> Ending:
    """The courier had already done it."""
    return replace(ending, done=BOOKING, too_late=BOOKING)


def keys(state: ConversationState, ending: Ending) -> list[str]:
    return [ref.key for ref in on_withdrawn(state, ending, CTX).replies]


def test_every_ending_tells_the_truth() -> None:
    state = writing(EVENING)
    moved_on = replace(state, lifecycle=Lifecycle.AWAITING_CONFIRMATION)
    assert keys(state, ENDING) == ["request_stopped", "slot_later"]
    assert keys(state, late(ENDING)) == ["done_reattempt", "handover"]
    assert keys(state, replace(ENDING, others_open=True)) == []
    assert keys(moved_on, MOVED_ON) == []
    newer = replace(MOVED_ON, has_newer_wish=True)
    assert keys(moved_on, late(newer)) == ["done_reattempt"]


def test_after_stop_only_the_goodbye_and_the_desk_knows_the_rest() -> None:
    state = replace(writing(EVENING), lifecycle=Lifecycle.OPTED_OUT)
    decision = on_withdrawn(state, late(ENDING), CTX)
    assert decision.replies == ()
    assert decision.handover_reason == "withdrawn_too_late"
    with_stop = replace(ENDING, writes=(EVENING, WriteIntent(WriteOp.OPT_OUT)))
    assert keys(state, with_stop) == ["opted_out"]


def test_a_return_that_came_too_late_blocks_everything_else() -> None:
    ending = replace(
        ENDING, writes=(RTO,), done=(WriteOp.RTO,), too_late=(WriteOp.RTO,), for_good=True
    )
    decision = on_withdrawn(writing(RTO), ending, CTX)
    assert decision.state.facts.cancel
    assert decision.state.lifecycle is Lifecycle.HANDED_OVER
