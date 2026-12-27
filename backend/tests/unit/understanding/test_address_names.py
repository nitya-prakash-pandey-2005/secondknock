"""Addresses whose names use ordinary words, landmarks in many forms, and spoken digits."""

import pytest

from secondknock.contracts import AddressDraft
from secondknock.understanding.address import parse_address


@pytest.mark.parametrize(
    ("line1", "pincode"),
    [
        ("Flat 8, Verma House, Old Station Road", "226001"),
        ("plot 21, Purana Tola", "800001"),
        ("H no 12, Imli wali gali", "226001"),
        ("मकान 7, नया बाज़ार रोड", "226001"),
        ("मकान नंबर 3, इमली वाली गली", "226001"),
        ("14/2 அண்ணா வீதி", "600001"),
        ("Door no 6, Amma illam, Perumal kovil theru", "600001"),
    ],
)
def test_a_name_may_hold_a_word_that_is_talk_elsewhere(line1: str, pincode: str) -> None:
    draft = parse_address(f"{line1}, {pincode}", expecting=True)
    assert draft == AddressDraft(line1, None, pincode)


@pytest.mark.parametrize(
    ("said", "landmark"),
    [
        ("Gol chakkar ke peeche", "Gol chakkar"),
        ("Canara Bank ke upar", "Canara Bank"),
        ("Hanuman mandir k piche", "Hanuman mandir"),
        ("chhote talab ke theek saamne", "chhote talab"),
        ("neem ke ped ke bagal mein", "neem ke ped"),
        ("दूध की डेयरी के पीछे", "दूध की डेयरी"),
        ("पुराने कुएं के पास", "पुराने कुएं"),
        ("anna silai pakkathula", "anna silai"),
        ("அம்மா மருந்தகம் எதிர்ல", "அம்மா மருந்தகம்"),
        ("அரசு பள்ளி பின்னாடி", "அரசு பள்ளி"),
        ("saamne Shani mandir hai", "Shani mandir"),
        ("पास में सरकारी अस्पताल है", "सरकारी अस्पताल"),
        ("பக்கத்துல முருகன் கோவில் இருக்கு", "முருகன் கோவில்"),
        ("just opposite Lakshmi stores", "Lakshmi stores"),
        ("next to State Bank of India", "State Bank of India"),
        ("bus depot ku ethirla", "bus depot"),
        ("landmark is Dena bank", "Dena bank"),
        ("beside cafe coffee day", "cafe coffee day"),
    ],
)
def test_the_whole_name_of_a_landmark_is_kept(said: str, landmark: str) -> None:
    alone = parse_address(said, expecting=True)
    assert alone == AddressDraft(None, landmark, None)
    in_one_line = parse_address(f"Flat 5, Rose Street, {said}, 226001", expecting=True)
    assert in_one_line == AddressDraft("Flat 5, Rose Street", landmark, "226001")


@pytest.mark.parametrize(
    "said",
    [
        "pin five six zero zero one two",
        "pincode is five six double zero one two",
        "fifty six zero zero one two",
        "paanch chhe zero zero ek do",
        "पिन पांच छह शून्य शून्य एक दो",
        "pin anju aaru zero zero onnu rendu",
        "பின்கோடு ஐந்து ஆறு பூஜ்யம் பூஜ்யம் ஒன்று இரண்டு",
    ],
)
def test_a_pincode_may_be_spoken_digit_by_digit(said: str) -> None:
    assert parse_address(said, expecting=True) == AddressDraft(None, None, "560012")


def test_a_few_number_words_are_no_pincode() -> None:
    draft = parse_address("gali number teen, makaan number do", expecting=True)
    assert draft is not None
    assert draft.pincode is None


@pytest.mark.parametrize(
    "text",
    [
        "yes keep it at the same house",
        "saamne wale ko de dena",
        "bagal mein de do",
        "pakkathula kuduthudunga",
        "naya wala bhejna",
        "I am near the end of my patience",
    ],
)
def test_talk_with_words_of_place_is_not_an_address(text: str) -> None:
    draft = parse_address(text, expecting=False)
    assert draft is None or draft.line1 is None


@pytest.mark.parametrize(
    ("said", "line1"),
    [
        ("Now I live at 72, Lily Villa, Temple Street", "72, Lily Villa, Temple Street"),
        ("puthu address 15, Kamban Street", "15, Kamban Street"),
        ("mera sahi pata likhiye - 81, Shanti Nagar", "81, Shanti Nagar"),
        ("मेरा सही पता लिखिए - 81, शांति नगर", "81, शांति नगर"),
        ("புது அட்ரஸ் 43, கம்பன் தெரு", "43, கம்பன் தெரு"),
        ("ghar no 11 a block, Ganga Vihar", "ghar no 11 a block, Ganga Vihar"),
        ("add flat 7, Lily Villa, Temple Street", "flat 7, Lily Villa, Temple Street"),
        ("Flat 7, Lily Villa, Ring Road", "Flat 7, Lily Villa, Ring Road"),
        ("House 27, Lily Colony, New Delhi", "House 27, Lily Colony, New Delhi"),
        ("I am free at 5, Lily Villa, Temple Street", "Lily Villa, Temple Street"),
        ("I will pay 500, Lily Villa, Temple Street", "Lily Villa, Temple Street"),
    ],
)
def test_a_house_number_may_stand_right_behind_the_talk(said: str, line1: str) -> None:
    draft = parse_address(f"{said}, 560001", expecting=True)
    assert draft == AddressDraft(line1, None, "560001")


def test_the_street_beside_the_landmark_is_no_second_street() -> None:
    draft = parse_address("Ghar 9, Azad Nagar, 110033, masjid ke paas wali gali", expecting=True)
    assert draft == AddressDraft("Ghar 9, Azad Nagar", "masjid", "110033")


@pytest.mark.parametrize(
    ("said", "landmark"),
    [
        ("Bata showroom pakkathula", "Bata showroom"),
        ("near Bata showroom", "Bata showroom"),
        ("opposite bata store", "bata store"),
        ("bata shop ke saamne", "bata shop"),
        ("बस डिपो के पीछे", "बस डिपो"),
        ("बस अड्डे के पास", "बस अड्डे"),
        ("bas stand ke paas", "bas stand"),
    ],
)
def test_a_small_word_may_be_half_of_the_name(said: str, landmark: str) -> None:
    draft = parse_address(f"9/3, Azad Nagar, {said}, 110033", expecting=True)
    assert draft == AddressDraft("9/3, Azad Nagar", landmark, "110033")


@pytest.mark.parametrize(
    ("said", "landmark"),
    [
        ("bas, masjid ke paas", "masjid"),
        ("bas masjid ke paas", "masjid"),
        ("बस मस्जिद के पास", "मस्जिद"),
        ("bata masjid ke paas", "masjid"),
        ("bas shop ke paas", "shop"),
    ],
)
def test_a_small_word_before_the_landmark_is_still_dropped(said: str, landmark: str) -> None:
    draft = parse_address(f"9/3, Azad Nagar, {said}, 110033", expecting=True)
    assert draft == AddressDraft("9/3, Azad Nagar", landmark, "110033")


@pytest.mark.parametrize("said", ["bas, 9/3, Azad Nagar, 110033", "bas 9/3, Azad Nagar 110033"])
def test_enough_before_the_address_is_no_part_of_it(said: str) -> None:
    assert parse_address(said, expecting=True) == AddressDraft("9/3, Azad Nagar", None, "110033")


@pytest.mark.parametrize(
    ("said", "line1"),
    [
        ("matlab 9/3, Azad Nagar", "9/3, Azad Nagar"),
        ("அதாவது 14/2 கம்பன் தெரு", "14/2 கம்பன் தெரு"),
        ("தப்பா எழுதிட்டேன். 14/2 கம்பன் தெரு", "14/2 கம்பன் தெரு"),
    ],
)
def test_i_mean_and_i_wrote_it_wrong_are_no_part_of_the_street(said: str, line1: str) -> None:
    draft = parse_address(f"{said}, 600001", expecting=True)
    assert draft == AddressDraft(line1, None, "600001")
