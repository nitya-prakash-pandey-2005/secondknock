"""What a guest may read of a conversation. Every name, number and address here is made up."""

from itertools import product

import pytest

from secondknock.contracts import Language, TemplateRef, Tone
from secondknock.db.models import Role
from secondknock.desk_privacy import HIDDEN, View, asks_for_address, without_secrets
from secondknock.ingest.intake import MADE_UP_NAMES
from secondknock.replies.render import catalogue, placeholders, render, render_message
from secondknock.safety.masking import KnownValues

KNOWN = KnownValues("Rosalind Quibble", None, ("Flat 12, Example Heights", "Test Lake", "400021"))
GUEST = View(Role.VIEWER, KNOWN)
AGENT = View(Role.AGENT, KNOWN)
STAFF = [Role.AGENT, Role.ADMIN]
CONVERSATION_ID = "aB3_" * 10 + "xyz"


def read(text: str, *, may_be_address: bool = False, view: View = GUEST) -> str:
    return view.message("customer", None, text, may_be_address=may_be_address)


@pytest.mark.parametrize(
    "number",
    [
        "9000000012",
        "+91 90000 00012",
        "0091-9000000012",
        "09000000012",
        "90000-00012",
        "9 0 0 0 0 0 0 0 1 2",
        "९०००००००१२",
        "௯௦௦௦௦௦௦௦௧௨",
        "nine zero zero zero zero zero zero zero one two",
    ],
)
def test_nobody_reads_a_phone_number(number: str) -> None:
    for view in (GUEST, AGENT):
        shown = read(f"call {number} please", view=view)
        assert number not in shown
        assert HIDDEN in shown


def test_nobody_reads_a_conversation_id() -> None:
    text = f"see https://chat.test/c/{CONVERSATION_ID}"
    for view in (GUEST, AGENT):
        assert CONVERSATION_ID not in read(text, view=view)


@pytest.mark.parametrize("text", ["12345", "499.00", "Order 2026-12-22", "", "नमस्ते", "🙂"])
def test_other_text_stays_as_it_is_for_staff(text: str) -> None:
    assert without_secrets(text) == text


@pytest.mark.parametrize("role", STAFF)
def test_staff_see_the_name_and_the_address(role: Role) -> None:
    view = View(role, KNOWN)
    assert view.name("Rosalind Quibble") == "Rosalind Quibble"
    assert view.address("Flat 12, Example Heights") == "Flat 12, Example Heights"
    text = "I am Rosalind Quibble, Flat 12, Example Heights"
    assert read(text, view=view, may_be_address=True) == text


def test_a_guest_sees_one_letter_of_a_name_and_nothing_of_an_address() -> None:
    assert GUEST.name("Rosalind Quibble") == f"R{HIDDEN}"
    assert GUEST.name("  Rosalind") == f"R{HIDDEN}"
    assert GUEST.name("") == HIDDEN
    assert GUEST.address("Flat 12") == HIDDEN
    # Nothing there: the screen must be able to say so.
    assert (GUEST.name(None), GUEST.address(None), GUEST.address("")) == (None, None, "")


@pytest.mark.parametrize("name", sorted(MADE_UP_NAMES))
def test_a_guest_reads_the_names_that_the_demo_made_up(name: str) -> None:
    assert GUEST.name(name) == name
    # Somebody whose name only looks like one of them is a person.
    for other in (f"{name} Quibble", name.split()[0], name.lower()):
        assert GUEST.name(other) == other[0] + HIDDEN


def test_an_unknown_part_of_a_courier_action_counts_as_private() -> None:
    wish = {"date": "2026-12-22", "slot": "evening", "line1": "Flat 12", "city": "Mumbai"}
    hidden = {"line1": HIDDEN, "city": HIDDEN}
    assert GUEST.wanted(wish) == {"date": "2026-12-22", "slot": "evening"} | hidden
    assert AGENT.wanted(wish) == wish


@pytest.mark.parametrize(
    "text",
    ["Yes", "tomorrow evening please", "kal shaam ko", "कल शाम", "நாளை மாலை", "STOP", "5 baje"],
)
def test_a_guest_can_follow_an_ordinary_conversation(text: str) -> None:
    assert read(text) == text


@pytest.mark.parametrize(
    "text",
    [
        "I am Rosalind",
        "ROSALIND here, tomorrow",
        "R0salind Quibble",
        "This is Zebulon speaking",  # a name that we do not know
        "Varadharajan here",  # begins with a word of our vocabulary
        "मेरा नाम ज़ेबुलोन है",
        "என் பெயர் செபுலோன்",
        "write to zebulon@example.com",
    ],
)
def test_a_guest_reads_no_name(text: str) -> None:
    shown = read(text).casefold()
    assert HIDDEN in shown
    for name in ("rosalind", "r0salind", "quibble", "zebulon", "varadh", "ज़ेबुलोन", "செபுலோன்"):
        assert name not in shown


@pytest.mark.parametrize(
    "text",
    [
        "Flat 7, Marigold Towers, Pin 400021",
        "it is near Marigold Towers",
        "Marigold road, opposite the bakery",
        "House no 7",
        "main Marigold mein hoon",
        "फ्लैट 7, मैरीगोल्ड टावर",
        "Test Lake",
        "400021",
        "४०००२१",
    ],
)
@pytest.mark.parametrize("may_be_address", [True, False])
def test_a_guest_reads_no_piece_of_an_address(text: str, may_be_address: bool) -> None:
    shown = read(text, may_be_address=may_be_address).casefold()
    assert HIDDEN in shown
    for piece in ("7", "marigold", "bakery", "मैरीगोल्ड", "lake", "4000", "४०००"):
        assert piece not in shown


@pytest.mark.parametrize(
    "text",
    [
        "please help, my parcel has not arrived yet",
        "aapne kal ka bola tha, madad kijiye",
        "உதவி வேண்டும்",
    ],
)
def test_a_guest_reads_words_that_we_use_ourselves(text: str) -> None:
    assert HIDDEN not in read(text)


def test_our_questions_for_an_address_show_no_landmark() -> None:
    for text in ("near the temple", "opposite the school", "behind the big shop"):
        assert HIDDEN in read(text)


def test_after_a_question_for_the_address_one_strange_word_hides_everything() -> None:
    assert read("yes tomorrow Marigold", may_be_address=False) == f"yes tomorrow {HIDDEN}"
    assert read("yes tomorrow Marigold", may_be_address=True) == HIDDEN
    assert read("yes tomorrow", may_be_address=True) == "yes tomorrow"


def test_a_very_long_message_is_hidden_as_a_whole() -> None:
    assert read("yes " * 125) == "yes " * 125
    assert read("yes " * 126) == HIDDEN


@pytest.mark.parametrize("key", ["open_address", "ask_pincode", "day_sunday+ask_address"])
def test_the_bot_can_ask_for_an_address(key: str) -> None:
    assert asks_for_address("bot", key)


def test_only_a_person_or_an_address_question_asks_for_an_address() -> None:
    assert asks_for_address("human", None)
    assert not asks_for_address("bot", "ask_day_slot")


@pytest.mark.parametrize("language", list(Language))
def test_our_own_sentences_show_a_guest_everything_but_the_address(language: Language) -> None:
    words = catalogue(language)
    values = {"address": "Flat 7, Marigold", "pincode": "400021"}
    public = {"date": "2026-12-22", "slot": "evening", "amount": "499", "brand": "Example Shop"}
    tones: tuple[Tone, ...] = ("neutral", "warm")
    for (key, template), tone in product(words.replies.items(), tones):
        params = {name: (values | public)[name] for name in placeholders(template)}
        first, second = TemplateRef(key, params), TemplateRef("confirm")
        text = render_message([first, second], language, tone)
        shown = GUEST.message("bot", f"{key}+confirm", text, may_be_address=False)
        if values.keys().isdisjoint(params):
            assert shown == text
        else:
            assert HIDDEN in shown
            assert "Marigold" not in shown
            assert "400021" not in shown
            # The words around it are ours, so they stay.
            assert shown.endswith(render(second, language, tone))
        assert AGENT.message("bot", f"{key}+confirm", text, may_be_address=False) == text


def test_a_sentence_that_we_cannot_place_is_hidden() -> None:
    line = "The new address is Flat 7, Marigold."
    for key in ("done_address", "no_such_reply", None, "done_address+confirm"):
        assert GUEST.message("bot", key, line, may_be_address=False) == HIDDEN


def test_what_a_person_wrote_is_masked_like_a_customer_message() -> None:
    shown = GUEST.message("human", None, "Dear Zebulon, tomorrow", may_be_address=False)
    assert "Zebulon" not in shown
