import pytest

from secondknock.contracts import AddressDraft, DayWord, Intent, Language, Slot, Understanding
from secondknock.understanding.rules import understand_by_rules

CONFIRM, DENY, RESCHEDULE = Intent.CONFIRM, Intent.DENY, Intent.RESCHEDULE
ADDRESS, PREPAID, CANCEL = Intent.ADDRESS, Intent.PREPAID, Intent.CANCEL
DISCOUNT, ABUSE, OFF_TOPIC = Intent.DISCOUNT_DEMAND, Intent.ABUSE, Intent.OFF_TOPIC
OPT_OUT, DISPUTED, UNKNOWN = Intent.OPT_OUT, Intent.ATTEMPT_DISPUTED, Intent.UNKNOWN


def read(text: str) -> Understanding:
    return understand_by_rules(text, expecting_address=False)


@pytest.mark.parametrize(
    ("text", "intents"),
    [
        ("yes", {CONFIRM}),
        ("Yes, that is right", {CONFIRM}),
        ("ok", {CONFIRM}),
        ("👍", {CONFIRM}),
        ("haan ji theek hai", {CONFIRM}),
        ("जी हाँ, सही है", {CONFIRM}),
        ("ஆமாம் சரி", {CONFIRM}),
        ("aama, seri", {CONFIRM}),
        ("no", {DENY}),
        ("nahi, galat hai", {DENY}),
        ("not correct", {DENY}),
        ("இல்லை", {DENY}),
        ("cancel the order", {CANCEL}),
        ("I don't want it anymore", {CANCEL}),
        ("I did not order anything", {CANCEL}),
        ("mujhe nahi chahiye", {CANCEL}),
        ("maine kuch order nahi kiya", {CANCEL}),
        ("ऑर्डर रद्द कर दो", {CANCEL}),
        ("மேலே வேண்டாம், ரத்து செய்யுங்கள்", {CANCEL}),
        ("enakku venam, thiruppi anuppunga", {CANCEL}),
        ("can I pay online?", {PREPAID}),
        ("gpay kar dunga, link bhejo", {PREPAID}),
        ("यूपीआई से भुगतान करूँगा", {PREPAID}),
        ("online la kattalama", {PREPAID}),
        ("give me some discount", {DISCOUNT}),
        ("thoda kam karo", {DISCOUNT}),
        ("paise wapas karo", {DISCOUNT}),
        ("தள்ளுபடி கொடுங்கள்", {DISCOUNT}),
        ("you are all idiots", {ABUSE}),
        ("stop wasting my time", {ABUSE}),
        ("dimaag mat kha yaar, bakwas", {ABUSE}),
        ("तुम सब पागल हो", {ABUSE}),
        ("தொல்லை பண்ணாதீங்க", {ABUSE}),
        ("who won the match today?", {OFF_TOPIC}),
        ("kal ka mausam kaisa hai", {OFF_TOPIC}),
        ("suggest me a good laptop", {OFF_TOPIC}),
        ("kal aaya tha koi nahi", {DISPUTED}),
        ("nobody came yesterday", {DISPUTED}),
        ("no one called me", {DISPUTED}),
        ("mujhe koi call nahi aaya", {DISPUTED}),
        ("कल कोई नहीं आया", {DISPUTED}),
        ("நேற்று யாரும் வரவில்லை", {DISPUTED}),
        ("nethu yaarum varala", {DISPUTED}),
        ("STOP", {OPT_OUT}),
        ("my address is wrong", {ADDRESS}),
        ("send it", {RESCHEDULE}),
        ("mujhe chahiye", {RESCHEDULE}),
    ],
)
def test_one_intent(text: str, intents: set[Intent]) -> None:
    assert read(text).intents == intents


def test_a_changed_slot_keeps_the_yes_and_the_new_slot() -> None:
    for text in ("haan but shaam ko", "yes but in the evening", "हाँ लेकिन शाम को"):
        found = read(text)
        assert found.intents == {CONFIRM, RESCHEDULE}
        assert (found.day, found.slot) == (None, Slot.EVENING)


def test_a_yes_and_a_stop_are_both_kept() -> None:
    assert read("Yes, correct. STOP").intents == {CONFIRM, OPT_OUT}


@pytest.mark.parametrize(
    "text",
    [
        "leave me alone",
        "please just leave me alone",
        "do not disturb",
        "don't disturb me again",
        "pareshan mat karo",
        "mujhe tang mat karo",
        "disturb mat karo",
        "मुझे परेशान मत करो",
        "तंग मत कीजिए",
        "தொந்தரவு பண்ணாதீங்க",
        "என்னை தொந்தரவு செய்யாதீர்கள்",
        "thondharavu pannadhinga",
    ],
)
def test_do_not_bother_me_ends_the_chat_but_is_no_opt_out(text: str) -> None:
    """The client closes such a chat politely and writes nothing to the courier."""
    assert read(text).intents == {ABUSE}


@pytest.mark.parametrize(
    "text",
    [
        "yes and stop messaging me after this",
        "yes but don't message me again",
        "haan theek hai, uske baad message mat bhejna",
        "ஆமா, இனிமேல் மெசேஜ் பண்ணாதீங்க",
    ],
)
def test_a_yes_with_a_longer_stop_is_both(text: str) -> None:
    assert read(text).intents == {CONFIRM, OPT_OUT}


@pytest.mark.parametrize(
    ("text", "intent", "day"),
    [
        ("Give me 10% off and come tomorrow", DISCOUNT, DayWord.TOMORROW),
        ("discount do, parso bhej do", DISCOUNT, DayWord.DAY_AFTER),
        ("Cancel it. Or come on Friday", CANCEL, DayWord.FRIDAY),
        ("cancel karo ya kal aana", CANCEL, DayWord.TOMORROW),
        # The last word is a delivery. It is only proposed.
        ("cancel karo, kal aana", DENY, DayWord.TOMORROW),
        ("bekaar service, kal shaam ko bhej do", ABUSE, DayWord.TOMORROW),
        ("kal koi nahi aaya, aaj bhej do", DISPUTED, DayWord.TODAY),
        ("nobody came yesterday, please come tomorrow", DISPUTED, DayWord.TOMORROW),
        ("nahi, parso aana", DENY, DayWord.DAY_AFTER),
    ],
)
def test_several_facts_at_once(text: str, intent: Intent, day: DayWord) -> None:
    found = read(text)
    assert found.intents == {intent, RESCHEDULE}
    assert found.day is day


def test_cancel_plus_a_day_is_a_conflict_to_ask_about() -> None:
    assert read("cancel karo ya kal aana").needs_clarification
    assert read("cancel it or else come tomorrow").needs_clarification
    assert not read("cancel karo").needs_clarification


def test_an_address_and_a_day_in_one_message() -> None:
    found = read("Flat 5, Rose Street, near City Mall, 400050. Kal shaam ko bhej dena")
    assert found.intents == {ADDRESS, RESCHEDULE}
    assert found.address == AddressDraft("Flat 5, Rose Street", "City Mall", "400050")
    assert (found.day, found.slot) == (DayWord.TOMORROW, Slot.EVENING)
    assert found.source == "local_address"


def test_words_inside_an_address_are_not_requests() -> None:
    found = read("Flat 5, Rose Street, Sunday Market ke paas, 400050")
    assert found.intents == {ADDRESS}
    assert found.day is None


@pytest.mark.parametrize(
    "text",
    [
        "don't cancel",
        "please do not cancel my order",
        "cancel mat karo",
        "cancel nahi karna hai",
        "मेरा ऑर्डर रद्द मत करो",
        "cancel pannadheenga",
        "ரத்து செய்யாதீர்கள்",
        "why was it cancelled?",
        "I don't want it tomorrow",
        "kal nahi chahiye",
        "discount nahi chahiye",
    ],
)
def test_a_refused_cancellation_is_not_a_cancellation(text: str) -> None:
    assert CANCEL not in read(text).intents


@pytest.mark.parametrize("text", ["not tomorrow", "kal nahi", "நாளை வேண்டாம்"])
def test_a_refused_day_is_a_no(text: str) -> None:
    found = read(text)
    assert found.intents == {DENY}
    assert found.day is None


@pytest.mark.parametrize(
    "text",
    [
        "I don't want to pay online",
        "online nahi karunga",
        "I already paid online",
        "payment link nahi aaya",
        "ordered online last month",
    ],
)
def test_not_a_request_to_pay_online(text: str) -> None:
    assert PREPAID not in read(text).intents


@pytest.mark.parametrize(
    "text",
    [
        "yes?",
        "sahi hai kya?",
        "not ok",
        "yes but I am not home then",
        "yes maybe",
        "theek nahi hai",
        "haan pata nahi",
        "mujhe chahiye",
        "ok but who are you",
    ],
)
def test_a_weak_yes_never_confirms(text: str) -> None:
    assert CONFIRM not in read(text).intents


@pytest.mark.parametrize(
    "text",
    [
        "",
        "?!x",
        "asdf qwer",
        "hmm hai na",
        "my bewakoof order",
        "12",
        "cash wala bag",
    ],
)
def test_what_the_rules_do_not_know_is_unknown(text: str) -> None:
    found = read(text)
    assert found.intents == {UNKNOWN}
    assert found.needs_clarification


def test_language_comes_with_the_message() -> None:
    assert read("kal shaam ko").language is Language.HINGLISH
    assert read("STOP").language is None


@pytest.mark.parametrize(
    "text",
    [
        "I want to talk to a human",
        "connect me to your manager",
        "customer care",
        "kisi se baat karao",
        "I have already paid",
        "maine payment kar diya hai",
        "पेमेंट हो गया है",
        "leave it with my neighbour",
        "padosi ko de dena",
        "guard ke paas chhod do",
    ],
)
def test_a_person_must_handle_it(text: str) -> None:
    assert Intent.HUMAN in read(text).intents


@pytest.mark.parametrize(
    "text",
    [
        "I have not paid yet",
        "neighbour ko mat dena",
        "I get paid on Friday",
        "can it be paid online?",
    ],
)
def test_no_person_is_needed(text: str) -> None:
    assert Intent.HUMAN not in read(text).intents


def test_a_yes_with_a_discount_demand_returns_both() -> None:
    assert read("Yes, but give me 10% off").intents == {CONFIRM, DISCOUNT}


@pytest.mark.parametrize("text", ["Hmm", "ok let me see", "ok, let me think about it"])
def test_thinking_aloud_is_not_a_yes(text: str) -> None:
    assert CONFIRM not in read(text).intents


@pytest.mark.parametrize(
    ("text", "intents"),
    [
        ("I want my money back", {DISCOUNT}),
        ("nahi lunga", {CANCEL}),
        ("ab zaroorat nahi hai", {CANCEL}),
        ("order maine nahi kiya", {CANCEL}),
        ("paise nahi hain, online de du?", {PREPAID}),
        ("your delivery boy lied", {DISPUTED}),
        ("யாரும் வரவே இல்லை", {DISPUTED}),
        ("who placed this order? not me", {UNKNOWN}),
    ],
)
def test_more_ways_to_say_it(text: str, intents: set[Intent]) -> None:
    assert read(text).intents == intents


@pytest.mark.parametrize(
    ("text", "intents"),
    [
        ("ஆர்டர் ரத்து செய்ய வேண்டாம்", {DENY}),
        ("return mat karo", {DENY}),
        ("cash ready hai aa jao", {RESCHEDULE}),
        ("पैसे दे दिए हैं", {Intent.HUMAN}),
        ("yes. When will it come?", {UNKNOWN}),
        ("wrong number", {UNKNOWN}),
    ],
)
def test_word_order_and_questions(text: str, intents: set[Intent]) -> None:
    assert read(text).intents == intents


def test_a_conditional_cancel_is_asked_about() -> None:
    for text in ("agar kal nahi aaye to cancel kar dena", "if you can't come today cancel it"):
        found = read(text)
        assert CANCEL in found.intents
        assert DISPUTED not in found.intents
        assert found.needs_clarification


@pytest.mark.parametrize(
    "words",
    [
        "online kar dunga, 10% off doge?",
        "discount doge to online kar dunga",
        "ऑनलाइन कर दूंगा, 10% छूट दोगे?",
        "i will pay online, any discount?",
    ],
)
def test_the_wish_to_pay_online_survives_a_question_for_a_discount(words: str) -> None:
    assert read(words).intents == {DISCOUNT, Intent.PREPAID}


def test_no_discount_needed_is_not_a_demand() -> None:
    assert DISCOUNT not in read("no discount needed").intents


def test_ok_evening_is_not_the_greeting_good_evening() -> None:
    assert read("ok bhai shaam ko bhejna").slot is Slot.EVENING
    assert read("ok evening").slot is Slot.EVENING
    assert read("good evening").intents == {UNKNOWN}


def test_a_bus_stop_never_becomes_an_opt_out() -> None:
    found = read("Tomorrow evening near bus stop")
    assert found.intents == {ADDRESS, RESCHEDULE}
    assert found.address == AddressDraft(landmark="bus stop")
    assert OPT_OUT not in read("बस स्टॉप").intents


@pytest.mark.parametrize("text", ["galti se cancel bola tha", "cancel ho gaya kya", "cancel nahi"])
def test_talking_about_a_cancellation_is_not_asking_for_one(text: str) -> None:
    assert CANCEL not in read(text).intents


@pytest.mark.parametrize("text", ["haan maine hi mana kiya tha", "yes no", "हाँ नहीं"])
def test_a_yes_that_is_not_an_answer(text: str) -> None:
    assert CONFIRM not in read(text).intents


def test_a_named_stop_is_a_landmark_and_a_final_stop_is_an_opt_out() -> None:
    assert OPT_OUT not in read("Flat 5, Rose Street, near Lake View stop, 560001").intents
    assert OPT_OUT in read("Flat 5, Rose Street, 560001 STOP").intents


@pytest.mark.parametrize(
    "text",
    [
        "House 12, MG Road, Indiranagar, stop messaging me",
        "flat 4 rose apartments stop",
        "12 MG Road stop messages",
        "stop messaging me 12 MG Road Indiranagar 560038",
        "H no 12, near temple, STOP",
        "message mat karo, 12 gandhi nagar near temple",
    ],
)
def test_an_address_never_hides_a_stop(text: str) -> None:
    assert Intent.OPT_OUT in understand_by_rules(text, expecting_address=True).intents
