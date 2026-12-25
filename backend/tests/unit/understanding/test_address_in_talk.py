"""An address inside a sentence keeps every word of its own, and takes none of the sentence.

The names are well-known areas and usual kinds of names. The house numbers are invented.
"""

import re
from itertools import product

import pytest

from secondknock.contracts import AddressDraft
from secondknock.understanding.address import parse_address, split_address
from secondknock.understanding.rules import understand_by_rules

HOUSE = "flat 302, Lotus Residency"

SENTENCES = (
    "{}",
    "my address is {}",
    "{} is my address",
    "please send to {} only",
    "{} thanks",
    "{} hai mera address",
    "{} pe bhej do",
    "{} par deliver karna",
    "{} me rehta hu",
    "{} likh lo",
    "address galat tha, sahi wala {}",
    "en address {}",
    "{} ku anuppunga",
    "{} kku kondu vaanga",
    "{} la irukken",
    "address maathunga {}",
    "anna {} nu maathunga",
    "मेरा पता है {}",
    "{} पर भेज दो",
    "முகவரி மாத்துங்க {}",
    "{} க்கு அனுப்புங்க",
)


@pytest.mark.parametrize("sentence", SENTENCES)
@pytest.mark.parametrize("area", ["Andheri East", "Kothrud", "Adyar", "Gomti Nagar"])
def test_talk_beside_an_address_changes_nothing_in_it(area: str, sentence: str) -> None:
    draft = parse_address(sentence.format(f"{HOUSE}, {area}"), expecting=True)
    assert draft == AddressDraft(f"{HOUSE}, {area}", None, None)


@pytest.mark.parametrize(
    "area",
    """Budhwar Peth|Shukrawar Peth|Somwar Peth|Mangalwar Peth|Raviwar Peth|Shaniwar Peth
    |Guruwar Peth|Lower Parel|Lower Parel Road|Parel|KR Puram|Kal Bhairav Nagar|Sham Nagar
    |Nai Basti|Nai Sarak Road|Do Tanki Road|Velli Street|Raat Rani Society|Morning Star Apartments
    |Good Shepherd Road|Good Luck Apartments|Home Science College Road|Cash Counter Lane
    |Call Centre Road|Free School Street|Yes Bank Lane|Right Bank Road|Back Gate Road
    |Bhai Veer Singh Marg|Sir CV Raman Road|Madam Cama Road|Time Square Building
    |Jubilee Hills|Kurinji Flats|New Town""".replace("\n    ", "").split("|"),
)
def test_an_area_may_have_a_name_that_means_something_in_a_chat(area: str) -> None:
    for sentence in ("{}", "{} pe bhej do", "en address {}", "{}, 411002"):
        draft = parse_address(sentence.format(f"{HOUSE}, {area}"), expecting=True)
        assert draft is not None
        assert draft.line1 == f"{HOUSE}, {area}"


@pytest.mark.parametrize(
    "floor",
    """ground floor|first floor|2nd floor|top floor|pehli manzil|upar wali manzil|mel maadi
    |front portion|corner house|दूसरी मंजिल|முதல் மாடி""".replace("\n    ", "").split("|"),
)
def test_the_floor_is_kept(floor: str) -> None:
    for sentence in ("{}", "my address is {}", "naya pata {} hai", "en address {}"):
        draft = parse_address(sentence.format(f"{floor}, 9 Temple Road"), expecting=True)
        assert draft == AddressDraft(f"{floor}, 9 Temple Road", None, None)


LANDMARKS = """SBI ATM|Yes Bank|Good Shepherd School|Morning Glory School|Evening Bazaar
    |Old Bus Stand|New Bus Stand|Free Clinic|Cash and Carry|Mother Dairy|Anna Statue
    |Football Ground|St Marys Church|24 Hours Medical""".replace("\n    ", "").split("|")
BESIDE = ("near {}", "opp {}", "landmark: {}", "next to {}", "{} ke paas", "{} pakkathula")


@pytest.mark.parametrize(("name", "beside"), list(product(LANDMARKS, BESIDE)))
def test_a_landmark_keeps_its_whole_name(name: str, beside: str) -> None:
    draft = parse_address(f"{HOUSE}, {beside.format(name)}, 560038", expecting=True)
    assert draft == AddressDraft(HOUSE, name, "560038")


@pytest.mark.parametrize("name", ["SBI ATM", "Hanuman Mandir", "City Hospital", "Central Mall"])
@pytest.mark.parametrize(
    "beside", ["{} opposite", "{} opp", "{} nearby", "just before {}", "after {}"]
)
def test_the_side_may_stand_behind_the_name_or_be_before_and_after(name: str, beside: str) -> None:
    draft = parse_address(f"{HOUSE}, {beside.format(name)}, 560038", expecting=True)
    assert draft == AddressDraft(HOUSE, name, "560038")


@pytest.mark.parametrize(
    ("text", "line1"),
    [
        (f"we shifted to {HOUSE} last week", HOUSE),
        (f"ab main {HOUSE} me rehti hu", HOUSE),
        (
            "ab main Tower 3, Flat 1204, Palm Heights me rehti hu",
            "Tower 3, Flat 1204, Palm Heights",
        ),
        ("56 Brigade Lane rehta hu", "56 Brigade Lane"),
        # The number of the house stands before a name that is no clear address by itself.
        ("my address is 302, Sree Nilayam, Lane 4, Adyar", "302, Sree Nilayam, Lane 4, Adyar"),
        ("my address is #45, Mehta House, 2nd Cross", "45, Mehta House, 2nd Cross"),
        ("I am free at 5, Sree Nilayam, Lane 4, Adyar", "Sree Nilayam, Lane 4, Adyar"),
        # The sentence goes on after the address. Its words are no part of it.
        (f"{HOUSE}, kal shaam ko bhejo", HOUSE),
        (f"{HOUSE}, evening me aana", HOUSE),
        (f"{HOUSE}, parcel jaldi bhejo", HOUSE),
        (f"{HOUSE}, parel kab aayega", HOUSE),
        (f"{HOUSE}, sunday ko bhejna", HOUSE),
        (f"{HOUSE}, call me before coming", HOUSE),
        (f"{HOUSE}, cash ready hai", HOUSE),
        (f"{HOUSE}, good morning", HOUSE),
        (f"{HOUSE}, order bhej do", HOUSE),
        (f"{HOUSE}, naalaikku kaalaila vaanga", HOUSE),
    ],
)
def test_the_rest_of_the_sentence_stays_outside(text: str, line1: str) -> None:
    draft = parse_address(text, expecting=True)
    assert draft is not None
    assert draft.line1 == line1


@pytest.mark.parametrize("between", [", ", " ", "\n", " - ", ". ", ","])
@pytest.mark.parametrize("house", ["302", "h.no 12/4", "b-12", "ghar number 7", "5th floor 502"])
def test_it_may_be_typed_without_care(house: str, between: str) -> None:
    line1 = between.join([house, "sai krupa apartments", "2nd cross", "budhwar peth"])
    draft = parse_address(f"{line1} opp sbi atm 411002 kal shaam ko bhejo", expecting=True)
    assert draft is not None
    assert (draft.landmark, draft.pincode) == ("sbi atm", "411002")
    assert re.findall(r"\w+", draft.line1 or "") == re.findall(r"\w+", line1)


@pytest.mark.parametrize("wrong", ["5600", "56003", "5600388", "560083"])
@pytest.mark.parametrize(
    "said",
    [
        "its 560038 not {}",
        "560038, not {}",
        "{} nahi 560038",
        "{} galat hai, 560038 sahi hai",
        "{} ki jagah 560038",
        "instead of {} use 560038",
        "not {} its 560038",
        "{} illa 560038",
    ],
)
def test_the_corrected_pincode_counts(said: str, wrong: str) -> None:
    draft = parse_address(said.format(wrong), expecting=True)
    assert draft == AddressDraft(None, None, "560038")


@pytest.mark.parametrize(
    "said",
    [
        "its {right} not {wrong}",
        "{right} not {wrong}",
        "{right}, not {wrong}",
        "not {wrong} its {right}",
        "{wrong} nahi {right}",
        "{wrong} nahi hai {right} hai",
        "{wrong} नहीं {right}",
        "{wrong} illa {right}",
        "{wrong} ki jagah {right}",
        "{wrong} की जगह {right}",
        "{wrong} ko {right} kar do",
        "instead of {wrong} its {right}",
        "change {wrong} to {right}",
    ],
)
@pytest.mark.parametrize(("right", "wrong"), [("46-B", "46-A"), ("B-12", "B-21"), ("12/4", "12/7")])
def test_the_corrected_house_number_counts(said: str, right: str, wrong: str) -> None:
    draft = parse_address(said.format(right=right, wrong=wrong), expecting=True)
    assert draft == AddressDraft(right, None, None)


@pytest.mark.parametrize(
    ("text", "line1"),
    [
        ("house no 12 nahi 21", "house no 21"),
        ("flat 12 not 21", "flat 12"),
        ("flat number is 46-B not 46-A", "46-B"),
        ("Flat 302, 2nd floor not 3rd floor, Rose Street", "Flat 302, 2nd floor, Rose Street"),
        ("Flat 302 ko 5 baje aana", "Flat 302"),
        ("Flat 302, Rose Street, not 5 pm", "Flat 302, Rose Street"),
        ("Flat 12, not 21, Rose Street", "Flat 12, Rose Street"),
        # Nothing is wrong here.
        ("Flat 12, 4th Cross, Block 7", "Flat 12, 4th Cross, Block 7"),
        ("12/4 Rose Street, Sector 7", "12/4 Rose Street, Sector 7"),
    ],
)
def test_a_wrong_house_number_leaves_the_rest(text: str, line1: str) -> None:
    draft = parse_address(text, expecting=True)
    assert draft is not None
    assert " ".join((draft.line1 or "").split()) == line1


@pytest.mark.parametrize(
    "text", ["at 5 not 6", "5 nahi 6 baje", "28 nahi 29 ko", "come by 5 not 7 pm", "500 not 600"]
)
def test_a_corrected_hour_or_day_is_no_house(text: str) -> None:
    assert split_address(text, expecting=False) == (None, text)


@pytest.mark.parametrize(
    ("text", "line1", "pincode"),
    [
        (f"{HOUSE}, MG Road, 5600", f"{HOUSE}, MG Road", "5600"),
        (f"{HOUSE}, MG Road, near SBI ATM. 5600.", f"{HOUSE}, MG Road", "5600"),
        # No other number in it, so this can be the house.
        ("Rose Villa, Church Street, 1204", "Rose Villa, Church Street, 1204", None),
        ("Flat 1204, Rose Villa, Church Street", "Flat 1204, Rose Villa, Church Street", None),
        (f"{HOUSE}, Plot 1204, 560038", f"{HOUSE}, Plot 1204", "560038"),
    ],
)
def test_four_digits_at_the_end_are_a_pincode_that_lacks_two(
    text: str, line1: str, pincode: str | None
) -> None:
    draft = parse_address(text, expecting=True)
    assert draft is not None
    assert (draft.line1, draft.pincode) == (line1, pincode)


@pytest.mark.parametrize(
    "text",
    [
        "kal mandir ke paas aana",
        "parcel mandir ke paas rakh do",
        "come after school",
        "kal society me aana",
        "sunday ko colony me hoon",
        "good, thanks",
        "yes bank se paise nikalne hai",
        "last week bhi nahi aaya",
        "do din baad bhejo",
        "main ghar pe hoon",
    ],
)
def test_ordinary_talk_is_still_no_first_line(text: str) -> None:
    draft = parse_address(text, expecting=False)
    assert draft is None or draft.line1 is None


@pytest.mark.parametrize("day", ["Budhwar", "Shaniwar", "Raviwar"])
def test_the_name_of_an_area_is_not_read_as_a_day(day: str) -> None:
    read = understand_by_rules(f"flat 302, {day} Peth, 411002", expecting_address=True, today=None)
    assert (read.day, read.on_date, read.slot) == (None, None, None)
