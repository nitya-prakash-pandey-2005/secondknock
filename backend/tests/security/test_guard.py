"""Layer two: `assert_safe` must stop what `mask` missed, without trusting `mask`."""

import inspect
import logging
import re
import time
import unicodedata

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from secondknock.safety import guard, masking
from secondknock.safety.guard import BlockRule, UnsafeOutbound, assert_safe
from secondknock.safety.masking import KnownValues, mask

NOBODY = KnownValues(name=None, phone=None, address_parts=())
RAVI = KnownValues(
    name="Ravi Kumar",
    phone="+91 90000 00012",
    address_parts=("302, Shanti Apartments", "12 Main Road", "Zeenagar", "560001"),
)

HINDI_TENS = "अट्ठानवे शून्य इक्कीस तैंतीस छियासठ सतहत्तर"


def is_blocked(text: str, known: KnownValues = NOBODY) -> bool:
    try:
        assert_safe(text, known)
    except UnsafeOutbound:
        return True
    return False


@pytest.mark.parametrize(
    "text",
    [
        "1234",
        "1 2 3 4",
        "1-2.3/4",
        "1, 2, 3, 4",
        "12\n34",
        "१२३४",
        "௧௨௩௪",
        "১২৩৪",
        "１２３４",
        "1२௩4",
        "1\u200b2\u200c3\u20604",
        "①②③④",
        "1\ufe0f\u20e32\ufe0f\u20e33\ufe0f\u20e34\ufe0f\u20e3",
        "abc1234def",
        "9 O O 1",
        "9OO1",
        "4821 is the code",
    ],
)
def test_four_digits_in_any_script_and_with_any_separator(text: str) -> None:
    with pytest.raises(UnsafeOutbound) as caught:
        assert_safe(text, NOBODY)
    assert caught.value.rule is BlockRule.DIGITS


@pytest.mark.parametrize(
    "text",
    [
        "900 phir 000 phir 001 phir 2",
        "200 phir 000 phir 12",
        "nau ek do teen",
        "nauu ek ddo teen",
        "aru ezhu ettu onbadhu",
        "नौ एक दो तीन",
        "ஒன்பது ஒன்று இரண்டு மூன்று",
        HINDI_TENS,
        "900 nau 000",
    ],
)
def test_numbers_cut_up_or_spoken(text: str) -> None:
    assert is_blocked(text)


@pytest.mark.parametrize(
    "text",
    [
        "zyx@okaxis",
        "zyx@example.com",
        "zyx ＠ okaxis",
        "zyx at gmail dot com",
        "https://maps.example/x",
        "wa.me/x",
        "www.example.com",
    ],
)
def test_accounts_and_links(text: str) -> None:
    assert is_blocked(text)


@pytest.mark.parametrize(
    "text",
    [
        "Ravi here",
        "ravi",
        "KUMAR",
        "raviji",
        "r a v i here",
        "R.a.v.i",
        "Rávi",
        "xkumarx",
        "रवि बोल रहा हूँ",
        "ரவி பேசுகிறேன்",
        "ரவிக்கு கொடுங்க",
        "shanti ke ghar",
        "शांति के घर",
        "12 main",
        "main road",
        "mainroad",
        "302 number",
        "zeenagar",
    ],
)
def test_any_known_value(text: str) -> None:
    with pytest.raises(UnsafeOutbound) as caught:
        assert_safe(text, RAVI)
    assert caught.value.rule is BlockRule.KNOWN_VALUE


@pytest.mark.parametrize(
    ("name", "typed"),
    [
        ("Priya", "प्रिया"),
        ("Krishna", "कृष्ण"),
        ("Lakshmi", "लक्ष्मी"),
        ("Lakshmi", "Laxmi"),
        ("Jyoti", "jyothi"),
        ("Asha", "आशा"),
        ("Deepak", "दीपक"),
        ("Karthik", "கார்த்திக்"),
        ("Saravanan", "சரவணனுக்கு"),
        ("रवि", "ravi"),
    ],
)
def test_known_name_in_another_script_or_spelling(name: str, typed: str) -> None:
    assert is_blocked(f"{typed} here", KnownValues(name, None, ()))


def test_ambiguous_name_is_blocked_here_because_mask_leaves_it() -> None:
    das = KnownValues("Das", None, ())
    assert mask("das bol raha hu", das) == "das bol raha hu"
    assert is_blocked("das bol raha hu", das)


def test_generic_address_word_alone_is_not_personal() -> None:
    known = KnownValues(None, None, ("A", "Main"))
    assert_safe("main ghar par nahi hu, a new slot please", known)
    assert_safe("raviwar ko nahi", KnownValues("Ravi", None, ()))
    assert_safe("रविवार को नहीं", KnownValues("Ravi", None, ()))
    assert_safe("कल करना", KnownValues("Karan", None, ()))
    assert_safe("मुझे इस हफ्ते चाहिए", KnownValues("Isha", None, ()))


@pytest.mark.parametrize(
    "text",
    [
        "flat 12 me aana",
        "house no 7",
        "sector 21",
        "मकान नंबर 12",
        "shiv mandir ke paas",
        "near the temple",
        "मंदिर के पास",
        "my name is Zyx",
        "mera naam Zyx hai",
        "C-9, Zeeville",
        "Zyx Store ke paas",
        "Zyx Store அருகில்",
        "2nd floor, Zeeville",
        "H.No. 12/4",
        "Zeeville, [PINCODE]",
    ],
)
def test_unknown_address_or_name_after_a_cue(text: str) -> None:
    assert is_blocked(text)


def test_placeholders_can_be_sent() -> None:
    known = KnownValues("Name Phone", None, ("Address Number",))
    assert_safe("[NAME] [PHONE] [ADDRESS] [NUMBER] kal 4 baje", known)
    assert_safe("mera naam [NAME] hai", known)


def test_customer_cannot_invent_a_placeholder() -> None:
    assert is_blocked("[RAVI] here", RAVI)


@pytest.mark.parametrize("text", ["Ravi 4", "9000000012", "zyx@okaxis", "302 Shanti"])
def test_exception_does_not_contain_the_value(text: str) -> None:
    with pytest.raises(UnsafeOutbound) as caught:
        assert_safe(text, RAVI)
    shown = f"{caught.value!s} {caught.value!r} {caught.value.args}".lower()
    for value in ("ravi", "9000", "zyx", "okaxis", "302", "shanti"):
        assert value not in shown


def test_internal_error_means_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_: object) -> None:
        raise RuntimeError("canary 9000000012")

    monkeypatch.setattr(guard, "_find_problem", broken)
    with pytest.raises(UnsafeOutbound) as caught:
        assert_safe("kal shaam 4 baje", NOBODY)
    assert caught.value.rule is BlockRule.INTERNAL_ERROR
    assert "9000" not in logging.Formatter().formatException(
        (UnsafeOutbound, caught.value, caught.value.__traceback__)
    )
    assert caught.value.__context__ is None


@pytest.mark.parametrize("wrong", [None, 5, b"kal"])
def test_wrong_type_is_blocked(wrong: object) -> None:
    with pytest.raises(UnsafeOutbound):
        assert_safe(wrong, NOBODY)  # type: ignore[arg-type]


def test_guard_takes_nothing_from_layer_one_except_the_input_type() -> None:
    names = re.findall(r"^from secondknock\.\S+ import (.+)$", inspect.getsource(guard), re.M)
    assert names == ["KnownValues"]
    shared = [
        name
        for name, value in vars(guard).items()
        if isinstance(value, re.Pattern) and any(value == other for other in vars(masking).values())
    ]
    assert shared == []


# --- Generated numbers ---------------------------------------------------------------

DIGIT_SCRIPTS = ["0123456789", "०१२३४५६७८९", "௦௧௨௩௪௫௬௭௮௯", "０１２３４５６７８９", "০১২৩৪৫৬৭৮৯"]
SEPARATORS = st.text(alphabet=" -./()+,_\n\t:;*|\u200b\u200c\u200d\u2060\u00a0\ufe0f–—", max_size=4)
# No digits and no number words, so any digit left over came from the phone.
SURROUNDINGS = ["", "call karo", "मुझे कॉल करो", "கூப்பிடுங்க", "please call", "pls", "₹", "("]


@st.composite
def written_phones(draw: st.DrawFn) -> str:
    digits = draw(st.sampled_from("6789")) + draw(st.text("0123456789", min_size=9, max_size=9))
    prefix = draw(st.sampled_from(["", "0", "91", "+91", "0091"]))
    phone = "".join(
        draw(st.sampled_from(DIGIT_SCRIPTS))[int(c)] + draw(SEPARATORS) if c.isdigit() else c
        for c in prefix + digits
    )
    before, after = draw(st.sampled_from(SURROUNDINGS)), draw(st.sampled_from(SURROUNDINGS))
    space = draw(st.sampled_from(["", " "]))
    return f"{before}{space}{phone}{space}{after}"


@given(text=written_phones())
def test_random_phones_never_leave(text: str) -> None:
    assert is_blocked(text)
    masked = mask(text, NOBODY)
    if not is_blocked(masked):
        assert sum(unicodedata.digit(c, None) is not None for c in masked) < 4


@given(text=written_phones())
@example(text="900 0000012://")
def test_random_phones_are_masked_well_enough_to_send(text: str) -> None:
    masked = mask(text, NOBODY)
    assert not any(unicodedata.digit(c, None) is not None for c in masked)
    assert_safe(masked, NOBODY)


@given(
    text=st.text(max_size=500),
    name=st.none() | st.text(max_size=30),
    phone=st.none() | st.text(max_size=20),
    parts=st.lists(st.text(max_size=30), max_size=4),
)
def test_no_input_crashes(text: str, name: str | None, phone: str | None, parts: list[str]) -> None:
    # Called one level down: assert_safe would hide a crash as "blocked".
    guard._find_problem(text, KnownValues(name, phone, tuple(parts)))


@pytest.mark.parametrize(
    "unit",
    ["9", "9 ", " ", "a", "a ", "a.", "@", "nau ", "O", "O9", "रवि ", "ı́", "near ", "\u200b"],
)
def test_hostile_500_characters_finish_quickly(unit: str) -> None:
    started = time.perf_counter()
    is_blocked((unit * 500)[:500], RAVI)
    assert time.perf_counter() - started < 0.25
