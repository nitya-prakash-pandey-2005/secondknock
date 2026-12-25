"""The courier's remark names the part of the address that is wrong, so we ask only for that part.

The courier gets a whole address. The chat shows only what the customer has typed: whoever holds
the phone may not be the person who ordered.
"""

from dataclasses import dataclass, field, replace
from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    AddressPart,
    BrandPolicy,
    ConversationState,
    Decision,
    DecisionContext,
    Language,
    Lifecycle,
    PincodeStatus,
    Reason,
    TemplateRef,
    WriteOp,
)
from secondknock.decisions.decide import decide, on_rejected, open_conversation
from secondknock.decisions.state import complete_with, expects_address, is_pincode, settled
from secondknock.replies.render import render_message
from secondknock.tms.remarks import name_of_remark, wrong_part
from secondknock.understanding.pipeline import read_with_rules

NOW = datetime(2026, 12, 22, 10, tzinfo=IST)
STREET, OLD_PINCODE = "12 Example Road, Sample East", "400001"
HAS = AddressDraft(STREET, None, OLD_PINCODE)
HOUSE, LANDMARK, PINCODE = AddressPart.HOUSE, AddressPart.LANDMARK, AddressPart.PINCODE
REMARKS = {
    PINCODE: "Pincode mismatch",
    HOUSE: "Address incomplete, house number missing",
    LANDMARK: "Could not locate, landmark needed",
}


@dataclass
class Chat:
    """Real sentences, the real rules, and a courier that accepts every write."""

    wrong: AddressPart | None = None
    reason: Reason = Reason.ADDRESS
    language: Language = Language.EN
    has: AddressDraft = HAS
    policy: BrandPolicy = field(default_factory=BrandPolicy)
    texts: list[str] = field(default_factory=list)
    written: list[tuple[str, dict[str, str]]] = field(default_factory=list)

    def __post_init__(self) -> None:
        part = wrong_part(self.reason, name_of_remark(REMARKS[self.wrong] if self.wrong else None))
        assert part is self.wrong
        opening = open_conversation(self.reason, self.language, self.policy, part)
        self.state: ConversationState = opening.state
        self.show(opening.replies)

    def show(self, refs: tuple[TemplateRef, ...]) -> None:
        self.question = refs
        self.texts.append(render_message(refs, self.language))

    @property
    def keys(self) -> list[str]:
        return [ref.key for ref in self.question]

    @property
    def context(self) -> DecisionContext:
        return DecisionContext(
            NOW, "Mumbai", self.policy, courier_address=self.has, wrong_part=self.wrong
        )

    def say(self, *messages: str) -> "Chat":
        for text in messages:
            read = read_with_rules(text, expects_address(self.state), NOW.date(), self.question)
            check = PincodeStatus.UNCHECKED
            if read.address and read.address.pincode:
                fine = is_pincode(read.address.pincode)
                check = PincodeStatus.OK if fine else PincodeStatus.BAD_FORMAT
            self.take(decide(self.state, read, replace(self.context, pincode=check)))
        return self

    def take(self, decision: Decision) -> None:
        self.state = decision.state
        if not decision.writes:
            self.show(decision.replies)
            return
        for write in decision.writes:
            self.written.append((write.op.value, dict(write.payload)))
            if write.op is WriteOp.ADDRESS:
                self.has = AddressDraft(**write.payload)
        self.state = settled(self.state)
        self.show(decision.on_settled)

    def yes_but_the_courier_refuses(self, code: str) -> "Chat":
        read = read_with_rules("yes", expects_address(self.state), NOW.date(), self.question)
        confirmed = decide(self.state, read, self.context)
        assert [write.op for write in confirmed.writes] == [WriteOp.ADDRESS]
        self.take(on_rejected(confirmed.state, WriteOp.ADDRESS, code, self.context))
        return self

    @property
    def address(self) -> dict[str, str]:
        """The last address that the courier got."""
        return [payload for op, payload in self.written if op == WriteOp.ADDRESS.value][-1]


@pytest.mark.parametrize("language", Language)
@pytest.mark.parametrize("part", AddressPart)
def test_the_opening_asks_for_the_part_that_is_wrong(part: AddressPart, language: Language) -> None:
    chat = Chat(part, language=language)
    assert chat.keys == [f"open_address_{part}"]
    assert chat.texts[0] != render_message((TemplateRef("open_address"),), language)


def test_without_a_known_remark_the_opening_asks_for_all_of_it() -> None:
    assert Chat().keys == ["open_address"]


@pytest.mark.parametrize("reason", [r for r in Reason if r is not Reason.ADDRESS])
def test_a_remark_about_the_address_beside_another_reason_changes_nothing(reason: Reason) -> None:
    for remark in REMARKS.values():
        assert wrong_part(reason, name_of_remark(remark)) is None


@pytest.mark.parametrize(
    ("wrong", "messages", "address"),
    [
        (PINCODE, ["400069"], {"line1": STREET, "pincode": "400069"}),
        (PINCODE, ["पिनकोड 400069 है"], {"line1": STREET, "pincode": "400069"}),
        (PINCODE, ["4000", "400069"], {"line1": STREET, "pincode": "400069"}),
        (PINCODE, ["near City Mall", "400069"],
         {"line1": STREET, "landmark": "City Mall", "pincode": "400069"}),
        (PINCODE, ["pincode is right, house number is wrong", "302"],
         {"line1": f"302, {STREET}", "pincode": OLD_PINCODE}),
        (HOUSE, ["Flat 302, Rose Heights"],
         {"line1": f"Flat 302, Rose Heights, {STREET}", "pincode": OLD_PINCODE}),
        (HOUSE, ["302"], {"line1": f"302, {STREET}", "pincode": OLD_PINCODE}),
        (HOUSE, ["B-17"], {"line1": f"B-17, {STREET}", "pincode": OLD_PINCODE}),
        (HOUSE, ["house number 45 hai"],
         {"line1": f"house number 45, {STREET}", "pincode": OLD_PINCODE}),
        (HOUSE, ["near City Mall", "Flat 302"],
         {"line1": f"Flat 302, {STREET}", "landmark": "City Mall", "pincode": OLD_PINCODE}),
        # The courier's own "12 Example Road" makes way for the corrected one.
        (HOUSE, ["14 Example Road"],
         {"line1": "14 Example Road, Sample East", "pincode": OLD_PINCODE}),
        (HOUSE, ["Flat 302, 400069"], {"line1": f"Flat 302, {STREET}", "pincode": "400069"}),
        (LANDMARK, ["near City Mall"],
         {"line1": STREET, "landmark": "City Mall", "pincode": OLD_PINCODE}),
        (LANDMARK, ["Murugan kovil pakkathula"],
         {"line1": STREET, "landmark": "Murugan kovil", "pincode": OLD_PINCODE}),
        (LANDMARK, ["no landmark here", "302"],
         {"line1": f"302, {STREET}", "pincode": OLD_PINCODE}),
        # They name the part themselves.
        (None, ["only the pincode is wrong, it is 400069"],
         {"line1": STREET, "pincode": "400069"}),
        (None, ["pincode galat hai", "400069"], {"line1": STREET, "pincode": "400069"}),
        (None, ["400069", "the rest is same"], {"line1": STREET, "pincode": "400069"}),
        (None, ["Flat 302", "baaki sab same hai"],
         {"line1": f"Flat 302, {STREET}", "pincode": OLD_PINCODE}),
        # A house alone has no street, so nobody could deliver to it.
        (None, ["Flat 302, 400001"], {"line1": f"Flat 302, {STREET}", "pincode": OLD_PINCODE}),
    ],
)  # fmt: skip
def test_one_part_is_enough(
    wrong: AddressPart | None, messages: list[str], address: dict[str, str]
) -> None:
    chat = Chat(wrong).say(*messages)
    assert chat.keys == ["detail_address_part", "confirm"]
    assert not chat.written
    assert chat.say("yes").address == address
    assert chat.keys[0] == "done_address_part"


@pytest.mark.parametrize("wrong", [None, *AddressPart])
@pytest.mark.parametrize(
    ("message", "address"),
    [
        ("Flat 9, Rose Villa, Hill Road, 400050",
         {"line1": "Flat 9, Rose Villa, Hill Road", "pincode": "400050"}),
        ("Flat 9, Rose Villa, Hill Road, near City Mall, 400050",
         {"line1": "Flat 9, Rose Villa, Hill Road", "landmark": "City Mall", "pincode": "400050"}),
    ],
)  # fmt: skip
def test_whoever_types_a_whole_address_gets_it(
    wrong: AddressPart | None, message: str, address: dict[str, str]
) -> None:
    chat = Chat(wrong).say(message)
    assert chat.keys == ["detail_address", "confirm"]
    assert chat.say("yes").address == address


def test_another_street_beside_the_landmark_needs_its_pincode() -> None:
    chat = Chat(LANDMARK).say("Flat 9, Rose Villa, Hill Road, near City Mall")
    assert chat.keys == ["ask_pincode"]
    chat.say("400050", "yes")
    assert chat.address == {
        "line1": "Flat 9, Rose Villa, Hill Road",
        "landmark": "City Mall",
        "pincode": "400050",
    }


@pytest.mark.parametrize(
    ("wrong", "text"),
    [
        (PINCODE, OLD_PINCODE),
        (PINCODE, "the pincode is correct"),
        (PINCODE, "pincode sahi hai"),
        (None, "the address is right"),
    ],
)
def test_what_the_courier_has_already_is_not_written_again(
    wrong: AddressPart | None, text: str
) -> None:
    chat = Chat(wrong).say(text)
    assert chat.keys == ["ask_day_slot"]
    chat.say("tomorrow evening", "yes")
    assert [op for op, _ in chat.written] == ["reattempt"]


def test_a_correction_after_the_confirmed_part_keeps_the_rest_again() -> None:
    chat = Chat(PINCODE).say("400069", "yes", "sorry, pincode is 400070", "yes")
    assert chat.address == {"line1": STREET, "pincode": "400070"}
    # Now the customer corrects an address that they have confirmed, so 302 replaces the 12.
    chat.say("house number is wrong", "302", "yes")
    assert chat.address == {"line1": "302 Example Road, Sample East", "pincode": "400070"}


def test_a_wrong_part_after_a_booking_is_asked_for() -> None:
    chat = Chat(None, Reason.NOT_REACHABLE).say("tomorrow morning", "yes")
    assert chat.say("house number galat hai").keys == ["ask_only_house"]
    assert chat.say("302", "haan").address == {"line1": f"302, {STREET}", "pincode": OLD_PINCODE}


@pytest.mark.parametrize("wrong", [None, *AddressPart])
@pytest.mark.parametrize(
    "message",
    [
        "send it to my office",
        "naye ghar pe bhejna",
        "I have moved to a new house",
        "मेरी दुकान पर भेज दीजिए",
        "வேற அட்ரஸ்க்கு அனுப்புங்க",
    ],
)
def test_another_place_takes_nothing_from_the_old_address(
    wrong: AddressPart | None, message: str
) -> None:
    chat = Chat(wrong).say(message)
    assert chat.keys == ["ask_address"]
    assert chat.say("400050").keys == ["ask_house"]
    assert chat.say("Flat 9, Rose Villa, Hill Road").keys == ["detail_address", "confirm"]
    assert chat.say("yes").address == {
        "line1": "Flat 9, Rose Villa, Hill Road",
        "pincode": "400050",
    }


def test_a_landmark_beside_another_place_is_not_added_to_the_old_street() -> None:
    chat = Chat(LANDMARK).say("deliver to my shop, near City Mall")
    assert chat.keys == ["ask_address"]
    assert not chat.written


def test_the_day_beside_another_place_is_kept() -> None:
    chat = Chat(reason=Reason.NOT_REACHABLE).say("deliver to my office tomorrow morning")
    chat.say("Flat 9, Rose Villa, Hill Road, 400050", "yes")
    assert [op for op, _ in chat.written] == ["address", "reattempt"]


def test_after_the_move_one_part_can_be_corrected_again() -> None:
    chat = Chat(PINCODE).say("send it to my office", "Flat 9, Rose Villa, Hill Road, 400050", "yes")
    chat.say("sorry, pincode is 400051", "yes")
    assert chat.address == {"line1": "Flat 9, Rose Villa, Hill Road", "pincode": "400051"}


def test_who_names_the_wrong_part_is_asked_only_for_that() -> None:
    assert Chat().say("address badalna hai, pincode galat hai").keys == ["ask_only_pincode"]


def test_my_house_number_has_changed() -> None:
    assert Chat().say("my house number has changed").keys == ["ask_only_house"]


def test_one_yes_saves_the_part_and_the_day() -> None:
    chat = Chat(HOUSE).say("Flat 302", "tomorrow morning", "yes")
    assert [op for op, _ in chat.written] == ["address", "reattempt"]


def test_no_to_the_shown_part_writes_nothing() -> None:
    chat = Chat(PINCODE).say("400069", "no")
    assert not chat.written
    assert chat.state.lifecycle is Lifecycle.AWAITING_CUSTOMER


def test_without_the_street_of_the_courier_we_ask_for_it() -> None:
    chat = Chat(PINCODE, has=AddressDraft()).say("400069")
    assert chat.keys == ["ask_house"]
    chat.say("Flat 9, Rose Villa, Hill Road", "yes")
    assert chat.address == {"line1": "Flat 9, Rose Villa, Hill Road", "pincode": "400069"}


def test_a_brand_that_forbids_address_changes_writes_none() -> None:
    policy = BrandPolicy(allowed_ops=frozenset({WriteOp.REATTEMPT}))
    assert not Chat(PINCODE, policy=policy).say("400069", "yes", "yes").written


@pytest.mark.parametrize("code", ["BAD_PINCODE", "NOT_SERVICEABLE"])
def test_a_refused_pincode_of_the_courier_is_never_shown(code: str) -> None:
    """They gave a landmark, and the courier refuses the pincode that it had itself."""
    chat = Chat(LANDMARK).say("near City Mall").yes_but_the_courier_refuses(code)
    assert chat.keys == ["ask_pincode"]
    assert OLD_PINCODE not in chat.texts[-1]


def test_a_refused_street_keeps_only_what_they_typed() -> None:
    chat = Chat(LANDMARK).say("near City Mall").yes_but_the_courier_refuses("BAD_ADDRESS")
    assert chat.keys == ["ask_street"]
    assert chat.state.facts.address == AddressDraft(landmark="City Mall")


TALK = [
    "400069", "302", "Flat 302, Rose Heights", "near City Mall", "yes", "no", "the rest is same",
    "the address is wrong", "pincode galat hai", "house number is wrong", "no landmark here",
    "tomorrow evening", "what is my address?", "which pincode do you have?", "send me the address",
    "ok", "12", "wrong address", "the address is right", "hello",
]  # fmt: skip


@pytest.mark.parametrize("first", TALK)
@pytest.mark.parametrize("wrong", [None, *AddressPart])
def test_no_reply_ever_shows_what_only_the_courier_knew(
    wrong: AddressPart | None, first: str
) -> None:
    """Every pair of messages, and a yes after it."""
    for second in TALK:
        chat = Chat(wrong).say(first, second, "yes")
        shown = "\n".join(chat.texts)
        assert "Example Road" not in shown, second
        assert "Sample East" not in shown, second
        assert OLD_PINCODE not in shown, second
        for op, payload in chat.written:
            if op == WriteOp.ADDRESS.value:
                assert len(payload["line1"]) > len("Flat 302"), second
                assert is_pincode(payload["pincode"])


@pytest.mark.parametrize(
    ("courier", "typed", "line1"),
    [
        ("12 MG Road, Sample East", "Flat 302, 14 MG Road", "Flat 302, 14 MG Road, Sample East"),
        ("Flat 12, Lake Street", "Flat 302", "Flat 302, Lake Street"),
        ("12, Lake Street", "302", "302, Lake Street"),
        ("12 Lake Street", "Lotus Heights", "Lotus Heights, 12 Lake Street"),
        ("7 Main Road, Rose Nagar", "Plot 5, Rose Nagar", "Plot 5, Rose Nagar, 7 Main Road"),
    ],
)
def test_the_new_part_takes_the_place_of_the_same_part(
    courier: str, typed: str, line1: str
) -> None:
    whole = complete_with(
        AddressDraft(courier, None, OLD_PINCODE), AddressDraft(typed), adds_to_the_street=True
    )
    assert whole == AddressDraft(line1, None, OLD_PINCODE)
