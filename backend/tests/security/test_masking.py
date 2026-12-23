"""Layer one: what `mask` replaces, and what it must leave alone.

All numbers are from the range reserved for tests, all names and addresses are invented.
"""

import time
import unicodedata

import pytest
from hypothesis import given
from hypothesis import strategies as st

from secondknock.safety.guard import UnsafeOutbound, assert_safe
from secondknock.safety.masking import KnownValues, mask

NOBODY = KnownValues(name=None, phone=None, address_parts=())
RAVI = KnownValues(
    name="Ravi Kumar",
    phone="+91 90000 00012",
    address_parts=("302, Shanti Apartments", "12 Main Road", "Zeenagar", "560001"),
)

# The 25 ways from research/03-security.md section 4.3 and the task, all one number.
PHONE_FORMS = {
    "plain": "9000000012",
    "plus 91": "+919000000012",
    "plus 91 spaced": "+91 90000 00012",
    "leading zero": "09000000012",
    "double zero 91": "00919000000012",
    "bare 91": "919000000012",
    "five and five": "90000 00012",
    "dashes": "900-000-0012",
    "dots": "900.000.0012",
    "every digit spaced": "9 0 0 0 0 0 0 0 1 2",
    "brackets": "(+91) (90000)-00012",
    "devanagari": "९००००००० १२".replace(" ", ""),
    "tamil": "௯௦௦௦௦௦௦௦௧௨",
    "full width": "９０００００００１２",
    "mixed scripts": "90००0௦0०௧2",
    "zero width space": "90000\u200b00012",
    "zero width non-joiner": "9\u200c0000\u200c00012",
    "glued to words": "call9000000012pls",
    "line break": "90000\n00012",
    "whatsapp link": "wa.me/919000000012",
    "inside a UPI ID": "9000000012@okaxis",
    "letter O for zero": "9OOOO OOO12",
    "split over words": "90000 mera number hai 00012",
    "spoken english": "nine zero zero zero zero zero zero zero one two",
    "spoken hinglish": "nau zero zero zero shunya zero zero zero ek do",
}
EXTRA_PHONE_FORMS = {
    "double and triple": "nine triple zero double zero double zero one two",
    "spoken hindi": "नौ शून्य शून्य शून्य शून्य शून्य शून्य शून्य एक दो",
    "spoken english in hindi script": "नाइन जीरो जीरो जीरो जीरो जीरो जीरो जीरो वन टू",
    "spoken tamil": "ஒன்பது பூஜ்யம் பூஜ்யம் பூஜ்யம் பூஜ்யம் பூஜ்யம் பூஜ்யம் பூஜ்யம் ஒன்று இரண்டு",
    "words and digits": "nau 000 000 zero ek 2",
    "commas and slashes": "900,00/000_12",
    "keycap emoji": "".join(f"{d}\ufe0f\u20e3" for d in "9000000012"),
    "circled digits": "⑨⓪⓪⓪⓪⓪⓪⓪①②",
    "landline": "022-20000012",
}


def digits_in(text: str) -> str:
    """Count digits without help from the code under test."""
    return "".join(str(unicodedata.digit(c, "")) for c in text)


def test_there_are_25_forms_of_one_number() -> None:
    assert len(PHONE_FORMS) == 25


@pytest.mark.parametrize("known", [NOBODY, RAVI], ids=["unknown number", "known number"])
@pytest.mark.parametrize("form", (PHONE_FORMS | EXTRA_PHONE_FORMS).values())
def test_every_way_of_writing_a_phone_is_removed(form: str, known: KnownValues) -> None:
    masked = mask(f"mujhe {form} par call karo", known)

    assert digits_in(masked) == ""
    for word in ("zero", "shunya", "nau", "nine", "शून्य", "जीरो", "பூஜ்யம்", "OO"):
        assert word not in masked
    assert masked.startswith("mujhe ")
    assert masked.endswith("par call karo")


@pytest.mark.parametrize(
    "form",
    [f for name, f in PHONE_FORMS.items() if name not in {"whatsapp link", "inside a UPI ID"}],
)
def test_the_customers_own_phone_gets_the_phone_placeholder(form: str) -> None:
    masked = mask(form, RAVI)
    assert masked.replace("call", "").replace("pls", "").strip("+(") == "[PHONE]"


def test_known_phone_is_found_when_words_cut_it_into_short_pieces() -> None:
    assert mask("900 phir 000 phir 00 aur 12", RAVI) == "[PHONE]"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("mail ravi.k+shop@example.co.in par", "mail [EMAIL] par"),
        ("ravi at gmail dot com", "[EMAIL]"),
        ("ravi dot k at gmail dot com pe bhejo", "[EMAIL] pe bhejo"),
        ("pay zyx@okaxis done", "pay [UPI] done"),
        ("pay zyx@ybl.", "pay [UPI]."),
        ("dekho https://maps.example/x?q=1,2 yahan", "dekho [LINK] yahan"),
        ("pincode 560001 hai", "pincode [PINCODE] hai"),
        ("pincode 560 001 hai", "pincode [PINCODE] hai"),
        ("पिनकोड ५६०००१ है", "पिनकोड [PINCODE] है"),
        ("OTP 4821 aaya", "OTP [NUMBER] aaya"),
        ("card 4000 0000 0000 0000 0", "card [NUMBER]"),
        ("PAN ABCDE1234F", "PAN [ID]"),
        ("AWB DLVTEST000123 kahan hai", "AWB [ID] kahan hai"),
    ],
)
def test_other_personal_values(text: str, expected: str) -> None:
    assert mask(text, NOBODY) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Ravi Kumar bol raha hu", "[NAME] bol raha hu"),
        ("RAVI bol raha hu", "[NAME] bol raha hu"),
        ("raviji bol raha hu", "[NAME] bol raha hu"),
        ("ravikumar here", "[NAME] here"),
        ("Kumar, Ravi here", "[NAME], [NAME] here"),
        ("मैं रवि कुमार बोल रहा हूँ", "मैं [NAME] बोल रहा हूँ"),
        ("நான் ரவி குமார் பேசுகிறேன்", "நான் [NAME] பேசுகிறேன்"),
        ("Rávi here", "[NAME] here"),
    ],
)
def test_known_name_in_any_case_and_script(text: str, expected: str) -> None:
    assert mask(text, RAVI) == expected


@pytest.mark.parametrize(
    ("name", "typed"),
    [
        ("Priya", "प्रिया"),
        ("Jyoti", "ज्योति"),
        ("Lakshmi", "लक्ष्मी"),
        ("Krishna", "कृष्ण"),
        ("Deepak", "दीपक"),
        ("Pooja", "पूजा"),
        ("Asha", "आशा"),
        ("Usha", "उषा"),
        ("Murugan", "முருகன்"),
        ("Karthik", "கார்த்திக்"),
        ("Saravanan", "சரவணன்"),
        ("रवि", "Ravi"),
        ("முருகன்", "Murugan"),
    ],
)
def test_name_stored_in_one_script_and_typed_in_another(name: str, typed: str) -> None:
    known = KnownValues(name=name, phone=None, address_parts=())
    assert mask(f"{typed} 4", known) == "[NAME] 4"


def test_name_the_customer_introduces_is_masked_even_if_unknown() -> None:
    assert mask("mera naam Zyxkumar hai", NOBODY) == "mera naam [NAME] hai"
    assert mask("My name is Zyx Canary.", NOBODY) == "My name is [NAME]."
    assert mask("मेरा नाम ज़िक्स है", NOBODY) == "मेरा नाम [NAME] है"
    assert mask("என் பெயர் ஸிக்ஸ்", NOBODY) == "என் பெயர் [NAME]"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("302 Shanti Apartments", "[ADDRESS]"),
        ("shanti apartments, 12 main road par aao", "[ADDRESS] par aao"),
        ("SHANTI wali building", "[ADDRESS] wali building"),
        ("main road wala ghar", "[ADDRESS] wala ghar"),
        ("zeenagar me hu", "[ADDRESS] me hu"),
        ("शांति के यहाँ", "[ADDRESS] के यहाँ"),
    ],
)
def test_known_address_parts(text: str, expected: str) -> None:
    assert mask(text, RAVI) == expected


@pytest.mark.parametrize(
    ("known", "text"),
    [
        (KnownValues("Aman", None, ()), "samaan kal bhejo, jamana kharab hai"),
        (KnownValues("Jaya", None, ()), "kal mil jayega, bhej diya jaye"),
        (KnownValues("Ravi", None, ()), "raviwar ko nahi, somvar ko"),
        (KnownValues("Das", None, ()), "kal das baje aana"),
        (KnownValues("Isha", None, ()), "मुझे इस हफ्ते चाहिए"),
        (KnownValues("Karan", None, ()), "डिलीवरी कल करना"),
        (KnownValues(None, None, ("A S Road",)), "same as before"),
        (KnownValues("A Kumar", None, ()), "I need a new slot"),
        (KnownValues(None, None, ("A", "Main")), "main ghar par nahi hu, a new slot please"),
        (KnownValues(None, None, ("4 Main Road",)), "main 4 baje tak ghar pe hu"),
        (KnownValues(None, None, ("4/7 Zeenagar",)), "tomorrow 4-7 pm"),
    ],
)
def test_short_or_common_known_values_do_not_destroy_ordinary_words(
    known: KnownValues, text: str
) -> None:
    assert mask(text, known) == text


@pytest.mark.parametrize(
    ("known", "text", "expected"),
    [
        (KnownValues("Aman", None, ()), "aman bol raha hu", "[NAME] bol raha hu"),
        (KnownValues("Jaya", None, ()), "main JAYA hu", "main [NAME] hu"),
        (KnownValues("Ravi Das", None, ()), "Ravi Das here", "[NAME] here"),
        (KnownValues(None, None, ("A 12", "Main Road")), "A-12 main road", "[ADDRESS]"),
        (KnownValues(None, None, ("B-17",)), "b17 me aao", "[ADDRESS] me aao"),
    ],
)
def test_short_or_common_known_values_do_not_leak(
    known: KnownValues, text: str, expected: str
) -> None:
    assert mask(text, known) == expected


# Written from the kinds of message in the client brief, not copied from the pilot pack.
ORDINARY_MESSAGES = [
    "kal shaam 4 baje",
    "tomorrow 4-7 pm",
    "₹500 off do",
    "haan theek hai",
    "ok confirm",
    "no, not tomorrow",
    "parso subah bhej do",
    "kal nahi, parso do",
    "aaj 6 baje ke baad aana",
    "2 din baad bhejna",
    "do din baad, teen baje",
    "ek do ghante me aa jao",
    "Monday morning please",
    "can you deliver on Saturday after 3?",
    "I was at home, nobody came",
    "I never ordered this",
    "cancel kar do, nahi chahiye",
    "10% discount milega kya?",
    "I will pay online",
    "UPI se payment karna hai",
    "cash nahi hai abhi, online link bhejo",
    "courier boy ne call hi nahi kiya",
    "delivery boy ka number do",
    "you people are useless",
    "stop wasting my time",
    "kal aaya tha koi nahi",
    "ghar pe koi nahi hai, kal 11 baje",
    "mera naam mat lo",
    "evening slot, 5pm ke baad",
    "3rd attempt hai ye",
    "after 10 o'clock",
    "24/7 ghar pe hu",
    "aana @ 4 baje",
    "mere paas cash nahi hai",
    "11 am to 1 pm",
    "kal 10 se 12 baje, warna 4 se 7",
    "कल शाम को भेज दो",
    "कल शाम 4 बजे",
    "परसों सुबह ठीक रहेगा",
    "मुझे यह नहीं चाहिए",
    "मैं घर पर नहीं था",
    "पैसे ऑनलाइन दूँगा",
    "दो दिन बाद भेजना",
    "हाँ, सही है",
    "நாளை மாலை அனுப்புங்கள்",
    "நாளை மறுநாள் காலை 10 மணிக்கு",
    "எனக்கு இது வேண்டாம்",
    "நான் வீட்டில் இல்லை",
    "சரி, உறுதி",
    "naalai kaalai anuppunga",
    "innaiku vendam, naalaiku vaanga",
]


@pytest.mark.parametrize("message", ORDINARY_MESSAGES)
@pytest.mark.parametrize("known", [NOBODY, RAVI], ids=["nobody", "ravi"])
def test_ordinary_messages_are_unchanged(message: str, known: KnownValues) -> None:
    assert mask(message, known) == message


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("कल ४ बजे", "कल 4 बजे"),
        ("₹1,499 zyada hai", "[AMOUNT] zyada hai"),
        ("1500 rupaye nahi dunga", "[AMOUNT] nahi dunga"),
        ("kal 10:30 baje", "kal [DATE_OR_TIME] baje"),
        ("10-12 baje aana", "[DATE_OR_TIME] baje aana"),
        ("26/12 ko bhejo", "[DATE_OR_TIME] ko bhejo"),
        ("order 482913, 4 baje aana", "order [PINCODE], 4 baje aana"),
    ],
)
def test_long_numbers_keep_the_rest_of_the_message(text: str, expected: str) -> None:
    assert mask(text, NOBODY) == expected


def test_masking_twice_changes_nothing_more() -> None:
    once = mask("Ravi, 9000000012, 302 Shanti Apartments, zyx@okaxis, 560001", RAVI)
    assert once == "[NAME], [PHONE], [ADDRESS], [UPI], [PINCODE]"
    assert mask(once, RAVI) == once


def test_known_values_do_not_show_in_repr() -> None:
    for shown in (repr(RAVI), str(RAVI), f"{RAVI}"):
        assert shown == "KnownValues()"


@given(
    text=st.text(max_size=500),
    name=st.none() | st.text(max_size=30),
    phone=st.none() | st.text(max_size=20),
    parts=st.lists(st.text(max_size=30), max_size=4),
)
def test_no_input_crashes(text: str, name: str | None, phone: str | None, parts: list[str]) -> None:
    assert isinstance(mask(text, KnownValues(name, phone, tuple(parts))), str)


@pytest.mark.parametrize(
    "unit",
    [
        *("9", "9 ", "+", "0 ", " ", "-", "a", "a.", "a@", "@", "nau ", "double ", "a at "),
        *("O9", "ravi ", "www.", "a dot ", "\u200b", "रवि ", "ı́", "mera naam ", "₹1,"),
    ],
)
def test_hostile_500_characters_finish_quickly(unit: str) -> None:
    text = (unit * 500)[:500]
    started = time.perf_counter()
    mask(text, RAVI)
    mask(text + "!", RAVI)
    assert time.perf_counter() - started < 0.25


# --- Both layers together ------------------------------------------------------------


def is_blocked(text: str, known: KnownValues) -> bool:
    try:
        assert_safe(text, known)
    except UnsafeOutbound:
        return True
    return False


@pytest.mark.parametrize("form", (PHONE_FORMS | EXTRA_PHONE_FORMS).values())
def test_each_layer_catches_every_phone_form_on_its_own(form: str) -> None:
    message = f"mujhe {form} par call karo"
    assert is_blocked(message, NOBODY), "the guard must not depend on mask"
    assert not is_blocked(mask(message, NOBODY), NOBODY), "a masked message stays usable"


@pytest.mark.parametrize("known", [NOBODY, RAVI], ids=["nobody", "ravi"])
def test_ordinary_messages_pass_both_layers(known: KnownValues) -> None:
    assert [m for m in ORDINARY_MESSAGES if is_blocked(mask(m, known), known)] == []
