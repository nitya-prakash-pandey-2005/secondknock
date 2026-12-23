"""Rules that hold for every conversation, tried on thousands of random ones."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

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
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.decide import decide, on_rejected, on_silence, open_conversation
from secondknock.decisions.state import settled
from secondknock.replies.render import render_message
from secondknock.safety.promises import find_promises

START = datetime(2026, 12, 21, 0, 0, tzinfo=IST)
CODES = [
    "BAD_PINCODE",
    "NOT_SERVICEABLE",
    "BAD_ADDRESS",
    "SUNDAY",
    "BAD_DATE",
    "BAD_SLOT",
    "OPTED_OUT",
    "OTHER",
]

addresses = st.builds(
    AddressDraft,
    line1=st.sampled_from([None, "", "B-17", "12 Example Road", "Sample {Nagar}"]),
    landmark=st.sampled_from([None, "Example School"]),
    pincode=st.sampled_from([None, "40002", "400021", "560038"]),
)
random_messages = st.builds(
    Understanding,
    intents=st.frozensets(st.sampled_from(list(Intent)), min_size=1, max_size=3),
    source=st.just("llm"),
    day=st.none() | st.sampled_from(list(DayWord)),
    on_date=st.none() | st.dates(date(2026, 12, 1), date(2027, 1, 31)),
    slot=st.none() | st.sampled_from(list(Slot)),
    address=st.none() | addresses,
    language=st.none() | st.sampled_from(list(Language)),
    needs_clarification=st.booleans(),
)
# Purely random messages rarely agree on anything, so plain ones are mixed in.
plain_messages = st.sampled_from(
    [
        Understanding(frozenset({Intent.CONFIRM}), "rule"),
        Understanding(frozenset({Intent.DENY}), "rule"),
        Understanding(frozenset({Intent.CANCEL}), "rule"),
        Understanding(frozenset({Intent.PREPAID}), "rule"),
        Understanding(frozenset({Intent.CONFIRM, Intent.OPT_OUT}), "rule"),
        Understanding(
            frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, slot=Slot.EVENING
        ),
        Understanding(frozenset({Intent.RESCHEDULE}), "rule", slot=Slot.MORNING),
        Understanding(
            frozenset({Intent.ADDRESS}),
            "local_address",
            address=AddressDraft("12 Example Road", None, "400021"),
        ),
    ]
)
messages = plain_messages | random_messages
policies = st.just(BrandPolicy()) | st.builds(
    BrandPolicy,
    allowed_ops=st.frozensets(st.sampled_from(list(WriteOp))),
    languages=st.frozensets(st.sampled_from(list(Language))),
)


@dataclass(frozen=True)
class Turn:
    message: Understanding
    pincode: PincodeStatus
    hours: int
    # The courier's answer to a write: all confirmed, still unknown, or a refusal code.
    courier: str
    # Most proposals would never be accepted by chance, so a yes often follows.
    then_yes: bool


YES = Understanding(frozenset({Intent.CONFIRM}), "rule")
turns = st.lists(
    st.builds(
        Turn,
        message=messages,
        pincode=st.sampled_from(list(PincodeStatus)),
        hours=st.integers(0, 30),
        courier=st.sampled_from(["confirmed", "confirmed", "confirmed", "unknown", *CODES]),
        then_yes=st.booleans(),
    ),
    min_size=1,
    max_size=14,
)


@dataclass
class Run:
    """Plays a conversation and keeps what the courier really accepted."""

    state: ConversationState
    policy: BrandPolicy
    now: datetime = START
    accepted: list[WriteIntent] = field(default_factory=list)

    def play(self, turn: Turn) -> None:
        self.now += timedelta(hours=turn.hours)
        self.receive(turn.message, turn)
        if turn.then_yes:
            self.receive(YES, turn)

    def receive(self, message: Understanding, turn: Turn) -> None:
        ctx = DecisionContext(self.now, "Pune", self.policy, turn.pincode)
        before = self.state
        decision = decide(before, message, ctx)
        check_replies(decision)
        self.check_writes(before, message, decision)
        if before.lifecycle is Lifecycle.OPTED_OUT:
            assert decision == Decision(before)
        self.state = decision.state
        if decision.writes:
            self.answer(decision, turn.courier, ctx)
        for reminded in (False, True):
            silence = on_silence(self.state, reminded)
            check_replies(silence)
            assert silence.writes == ()

    def check_writes(
        self, before: ConversationState, message: Understanding, decision: Decision
    ) -> None:
        asked = [write for write in decision.writes if write.op is not WriteOp.OPT_OUT]
        if asked:
            assert before.lifecycle is Lifecycle.AWAITING_CONFIRMATION
            assert before.pending is not None
            assert Intent.CONFIRM in message.intents
            assert not message.intents & {Intent.DENY, Intent.DISCOUNT_DEMAND}
            assert tuple(asked) == before.pending.writes
            assert {write.op for write in asked} <= self.policy.allowed_ops
            # A return is final: the courier would accept more, so we must not send it.
            assert WriteOp.RTO not in {write.op for write in self.accepted}
        if len(asked) < len(decision.writes):
            assert Intent.OPT_OUT in message.intents
            assert decision.writes[-1].op is WriteOp.OPT_OUT
        for write in asked:
            if write.op is WriteOp.REATTEMPT:
                self.check_day(write)
            if write.op is WriteOp.ADDRESS:
                assert len(write.payload["line1"]) >= 5
                assert len(write.payload["pincode"]) == 6

    def check_day(self, write: WriteIntent) -> None:
        day = date.fromisoformat(write.payload["date"])
        assert 0 <= (day - self.now.date()).days <= 3
        assert day.weekday() != 6
        booked = [w for w in self.accepted if w.op is WriteOp.REATTEMPT]
        assert not booked or booked[-1] != write
        assert len(booked) <= self.policy.max_reschedules

    def answer(self, decision: Decision, courier: str, ctx: DecisionContext) -> None:
        if courier == "unknown":
            # The outbox keeps trying, so treat the writes as sent.
            self.accepted += decision.writes
            return
        if courier == "confirmed":
            self.accepted += decision.writes
            self.state = settled(decision.state)
            return
        *earlier, refused = decision.writes
        self.accepted += earlier
        after = on_rejected(decision.state, refused.op, courier, ctx)
        check_replies(after)
        # Only a waiting opt-out may follow a refusal without a new yes.
        assert all(write.op is WriteOp.OPT_OUT for write in after.writes)
        self.state = settled(after.state)


def check_replies(decision: Decision) -> None:
    """Every reply can be shown in every language and promises nothing."""
    for refs in (decision.replies, decision.on_settled, decision.on_unresolved):
        for language in Language:
            assert find_promises(render_message(refs, language)) == []
    if decision.writes:
        assert decision.replies == ()
        assert decision.on_settled
        assert decision.on_unresolved
        assert not any(ref.key.startswith("done_") for ref in decision.on_unresolved)


@settings(max_examples=1500, deadline=None)
@given(reason=st.sampled_from(list(Reason)), policy=policies, turns=turns)
def test_no_conversation_breaks_a_rule(
    reason: Reason, policy: BrandPolicy, turns: Sequence[Turn]
) -> None:
    opening = open_conversation(reason, Language.HI, policy)
    check_replies(opening)
    run = Run(opening.state, policy)
    for turn in turns:
        run.play(turn)


def test_the_random_conversations_really_reach_every_write() -> None:
    """Guards the test above: a property over conversations that never write proves nothing."""
    seen: set[WriteOp] = set()

    @settings(max_examples=600, deadline=None, derandomize=True)
    @given(turns=turns)
    def collect(turns: Sequence[Turn]) -> None:
        state = open_conversation(Reason.OTHER, Language.EN, BrandPolicy()).state
        run = Run(state, BrandPolicy())
        for turn in turns:
            run.play(turn)
        seen.update(write.op for write in run.accepted)

    collect()
    assert seen == set(WriteOp)
