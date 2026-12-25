"""How customers really type a wish: without commas, with an excuse in the middle, with typos.

Every group has its opposite. Reading a wish too eagerly costs a wrong proposal, so what only looks
like a wish must stay one of the lines under NOT.
"""

from datetime import date

import pytest

from secondknock.contracts import Intent, Slot, TemplateRef, Understanding
from secondknock.understanding.pipeline import read_with_rules

# A Wednesday.
TODAY = date(2027, 1, 20)
THURSDAY, FRIDAY, SATURDAY = date(2027, 1, 21), date(2027, 1, 22), date(2027, 1, 23)
MONDAY = date(2027, 1, 25)

OPENING = (TemplateRef("ask_day_slot"),)
BOOKING = (
    TemplateRef("detail_reattempt", {"date": "2027-01-22", "slot": "evening"}),
    TemplateRef("confirm"),
)
RETURN = (TemplateRef("detail_return"), TemplateRef("confirm"))
PREPAID = (TemplateRef("detail_prepaid"), TemplateRef("confirm"))
CHOICE = (TemplateRef("ask_deliver_or_return"),)

M, A, E = Slot.MORNING, Slot.AFTERNOON, Slot.EVENING


def read(text: str, question: tuple[TemplateRef, ...] = OPENING) -> Understanding:
    return read_with_rules(text, False, TODAY, question)


def day_of(u: Understanding) -> date | None:
    """The date that a day word means on this Wednesday."""
    words = {"today": TODAY, "tomorrow": THURSDAY, "day_after": FRIDAY, "monday": MONDAY}
    words |= {"thursday": THURSDAY, "friday": FRIDAY, "saturday": SATURDAY}
    return u.on_date or (words[u.day.value] if u.day else None)


# --- the wish and the excuse in one breath -------------------------------------------------


@pytest.mark.parametrize(
    ("text", "day", "slot"),
    [
        ("i was at the office can you come tomorrow evening", THURSDAY, E),
        ("friday evening my phone was switched off sorry", FRIDAY, E),
        ("tomorrow morning i was at a funeral", THURSDAY, M),
        ("nobody rang i was home want delivery day after tomorrow evening", FRIDAY, E),
        ("can you bring it tomorrow afternoon i am busy in the morning", THURSDAY, A),
        ("never refused it please deliver on saturday morning", SATURDAY, M),
        ("day after tomorrow evening", FRIDAY, E),
        ("kal shaam ko bhej do mera phone band tha", THURSDAY, E),
        ("main bahar gaya tha ab ise saturday subah bhej do", SATURDAY, M),
        ("shaadi mein tha isliye nahi mila, parso bhej dena", FRIDAY, None),
        ("friday ko do, shaadi mein tha", FRIDAY, None),
        ("कल शाम को भेज दो मेरा फोन बंद था", THURSDAY, E),
        ("நாளைக்கு சாயங்காலம் வாங்க காலிங்பெல் வேலை செய்யல", THURSDAY, E),
    ],
)
def test_an_excuse_does_not_hide_the_wish(text: str, day: date, slot: Slot | None) -> None:
    u = read(text)
    assert Intent.RESCHEDULE in u.intents
    assert (day_of(u), u.slot) == (day, slot)


@pytest.mark.parametrize(
    "text",
    [
        "yesterday evening i was home",
        "monday evening i was home, nobody came",
        "kal shaam ko main ghar par tha",
        "kal raat ko koi nahi aaya",
        "last night nobody came",
        "कल शाम मैं घर पर था",
    ],
)
def test_a_story_about_the_past_is_no_wish(text: str) -> None:
    u = read(text)
    assert Intent.RESCHEDULE not in u.intents
    assert (u.day, u.on_date, u.slot) == (None, None, None)


# --- the day after the day ------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "kal ke baad wala din",
        "நாளைக்கு அடுத்த நாள்",
        "naalaiku adutha naal",
        "நாளை மறுநாள்",
    ],
)
def test_the_day_after_tomorrow_in_other_words(text: str) -> None:
    assert day_of(read(text)) == FRIDAY


# --- the night -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("kal raat ko le aana", THURSDAY),
        ("tomorrow night please", THURSDAY),
        ("வெள்ளிக்கிழமை நைட் அனுப்புங்க", FRIDAY),
        ("aaj raat ko lao", TODAY),
        ("raat ko", None),
    ],
)
def test_who_asks_for_the_night_is_offered_the_evening(text: str, day: date | None) -> None:
    u = read(text, (TemplateRef("ask_slot"),) if day is None else OPENING)
    assert (day_of(u), u.slot) == (day, E)


@pytest.mark.parametrize("text", ["raat ko mat aana", "not at night please", "good night"])
def test_the_night_can_be_refused_or_wished(text: str) -> None:
    assert read(text).slot is None


# --- an hour ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "slot"),
    [
        ("tomorrow at 7 pm", E),
        ("kal 3 baje bhej dena", A),
        ("naalaiku 5 maniku vaanga", E),
        ("நாளைக்கு 10 மணிக்கும் 12 மணிக்கும் நடுவுல", M),
    ],
)
def test_an_hour_gives_the_part_of_the_day_and_is_marked(text: str, slot: Slot) -> None:
    u = read(text)
    assert (u.slot, u.names_an_hour) == (slot, True)


def test_a_part_of_the_day_is_no_hour() -> None:
    assert not read("tomorrow evening").names_an_hour


# --- no, and then yes -------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "no no dont return it, bring it friday evening",
        "wapas mat bhejo, friday shaam ko le aao",
        "வேணாம் ரிட்டர்ன் வேணாம் வெள்ளிக்கிழமை சாயங்காலம் கொண்டு வாங்க",
    ],
)
def test_who_wants_it_after_all_does_not_send_it_back(text: str) -> None:
    u = read(text, CHOICE)
    assert Intent.CANCEL not in u.intents
    assert (day_of(u), u.slot) == (FRIDAY, E)


@pytest.mark.parametrize(
    "text",
    [
        "thirupi anuppidunga",
        "seller ko wapas bhej do",
        "wapas seller ko bhej do",
        "i want it sent back",
        "விற்பனையாளருக்கு திருப்பி அனுப்புங்க",
        "galti se order ho gaya, mat bhejo",
    ],
)
def test_sending_it_back_in_other_words(text: str) -> None:
    assert Intent.CANCEL in read(text, CHOICE).intents


def test_a_no_to_a_day_is_not_a_no_to_the_parcel() -> None:
    u = read("vendaam, friday evening", BOOKING)
    assert Intent.CANCEL not in u.intents
    assert (day_of(u), u.slot) == (FRIDAY, E)


@pytest.mark.parametrize("text", ["yes send it", "haan, bhej do", "हाँ भेज दो", "சரி அனுப்புங்க"])
def test_yes_send_it_may_mean_either_way_so_we_ask_again(text: str) -> None:
    """After "It goes back to the seller, is that right?". A return cannot be undone."""
    u = read(text, RETURN)
    assert u.intents == {Intent.UNKNOWN}
    assert u.needs_clarification


@pytest.mark.parametrize("text", ["ok bring it tomorrow", "haan mujhe chahiye", "yes i want it"])
def test_who_wants_the_parcel_says_no_to_the_return(text: str) -> None:
    u = read(text, RETURN)
    assert Intent.DENY in u.intents
    assert Intent.CONFIRM not in u.intents


# --- something else ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "when will i get the refund for my train ticket",
        "movie ticket cancel karna hai",
        "ரயில் டிக்கெட் கேன்சல் பண்ணணும்",
        "mujhe naukri chahiye",
        "is it very hot today?",
    ],
)
def test_the_business_of_others(text: str) -> None:
    assert read(text).intents == {Intent.OFF_TOPIC}


@pytest.mark.parametrize(
    "text",
    [
        "it is raining, bring it friday evening",
        "garmi bahut hai, friday shaam ko bhejna",
        "i have a job interview, send it on friday evening",
    ],
)
def test_small_talk_beside_a_wish(text: str) -> None:
    u = read(text)
    assert Intent.OFF_TOPIC not in u.intents
    assert (day_of(u), u.slot) == (FRIDAY, E)


def test_will_the_same_person_come_names_no_day() -> None:
    """ "Person" sounds like "parso", the day after tomorrow."""
    u = read("அதே பர்சன் வருவாரா")
    assert (u.day, u.on_date) == (None, None)


# --- the address ------------------------------------------------------------------------------


def test_a_pincode_that_was_typed_by_mistake() -> None:
    address = read("pincode galti se 560999 likha, sahi pincode 560038 hai").address
    assert address is not None
    assert (address.line1, address.pincode) == (None, "560038")


def test_only_one_pincode_stays_even_if_it_was_a_mistake() -> None:
    address = read("by mistake 560999 likha", (TemplateRef("ask_pincode"),)).address
    assert address is not None
    assert address.pincode == "560999"


def test_quotes_are_no_part_of_an_address() -> None:
    address = read('the address is "Plot 64, Rosewood Court, Station Road" pincode 411021').address
    assert address is not None
    assert (address.line1, address.pincode) == ("Plot 64, Rosewood Court, Station Road", "411021")


# --- greetings --------------------------------------------------------------------------------


@pytest.mark.parametrize("text", ["good evening", "Good Evening!", "gud evening", "good night"])
def test_a_greeting_books_nothing(text: str) -> None:
    """We have shown Friday evening. Neither the "good" nor the "evening" answers that."""
    assert Intent.CONFIRM not in read(text, BOOKING).intents


@pytest.mark.parametrize(
    "text", ["good evening, yes book it", "haan, good night", "evening is good"]
)
def test_a_greeting_beside_a_yes(text: str) -> None:
    assert Intent.CONFIRM in read(text, BOOKING).intents


# --- "phone pe" is a place to talk and an app that pays ------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "phone pe baat karo",
        "phone pe call karo",
        "kal bhej dena, phone pe baat karna padega",
        "main phone pe tha, parcel saturday ko bhejo",
    ],
)
def test_a_talk_on_the_phone_is_no_payment(text: str) -> None:
    assert Intent.PREPAID not in read(text).intents
    assert Intent.CONFIRM not in read(f"haan {text}", PREPAID).intents


@pytest.mark.parametrize("text", ["phone pe kar dunga", "phonepe se payment karunga"])
def test_phonepe_pays(text: str) -> None:
    assert Intent.PREPAID in read(text).intents


# --- any time ------------------------------------------------------------------------------


@pytest.mark.parametrize("text", ["haan kabhi bhi aa sakte ho", "haan aaja", "yes, any time"])
def test_any_time_agrees_to_the_shown_time(text: str) -> None:
    assert read(text, BOOKING).intents == {Intent.CONFIRM}


@pytest.mark.parametrize("text", ["nahi kabhi bhi mat aana", "kabhi mat aana"])
def test_never_come_is_no_yes(text: str) -> None:
    assert Intent.CONFIRM not in read(text, BOOKING).intents


# --- where the area ends -------------------------------------------------------------------


def test_the_area_before_its_near_stays_in_the_address() -> None:
    address = read("Plot 53, Lane 6, Model Town its near the petrol pump 110016").address
    assert address is not None
    assert (address.line1, address.landmark) == ("Plot 53, Lane 6, Model Town", "petrol pump")


def test_a_landmark_with_a_label_and_near() -> None:
    address = read("Room 29, Lane 6, Model Town. Landmark: near post office. 800012").address
    assert address is not None
    assert address.landmark == "post office"


def test_who_is_on_the_road_gives_no_address() -> None:
    found = read("Road pe hoon, Monday ko 5 se 7 baje ke beech aana")
    assert found.address is None
    assert (day_of(found), found.slot) == (MONDAY, E)


def test_a_street_stays_a_street() -> None:
    address = read("Flat 9, Station Road, near bus stop 560001").address
    assert address is not None
    assert (address.line1, address.landmark) == ("Flat 9, Station Road", "bus stop")
