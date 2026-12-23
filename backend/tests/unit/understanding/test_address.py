import pytest

from secondknock.contracts import AddressDraft
from secondknock.understanding.address import must_stay_local, parse_address


@pytest.mark.parametrize(
    ("text", "line1", "landmark", "pincode"),
    [
        (
            "My address is wrong. It is 12A, Lake View Road, near City Mall, pincode 560001",
            "12A, Lake View Road",
            "City Mall",
            "560001",
        ),
        (
            "Correct address: Door No. 7, Rose Street, landmark: Post Office, 600004",
            "Door No. 7, Rose Street",
            "Post Office",
            "600004",
        ),
        (
            "Pata galat hai. Makaan 22, Gali 3, Azad Nagar, Shiv Mandir ke paas, pin 226001",
            "Makaan 22, Gali 3, Azad Nagar",
            "Shiv Mandir",
            "226001",
        ),
        (
            "पता गलत है। मकान नंबर २२, गली ३, आज़ाद नगर, शिव मंदिर के पास, पिनकोड २२६००१",
            "मकान नंबर 22, गली 3, आज़ाद नगर",
            "शिव मंदिर",
            "226001",
        ),
        (
            "முகவரி தவறு. வீடு ௧௨, காந்தி தெரு, முருகன் கோவில் அருகில், பின்கோடு ௬௦௦௦௦௪",
            "வீடு 12, காந்தி தெரு",
            "முருகன் கோவில்",
            "600004",
        ),
        (
            "Veedu 12, Gandhi Theru, Murugan Kovil pakkathula, 600004",
            "Veedu 12, Gandhi Theru",
            "Murugan Kovil",
            "600004",
        ),
        (
            "Flat 5\nRose Towers\nopp Big Bazaar\n400 050",
            "Flat 5, Rose Towers",
            "Big Bazaar",
            "400050",
        ),
        (
            "Flat 5 Rose Towers City Mall ke paas 400050",
            "Flat 5 Rose Towers",
            "City Mall",
            "400050",
        ),
        (
            "H.No. 14, Sunrise Bhavan, MG Road 400050",
            "H.No. 14, Sunrise Bhavan, MG Road",
            None,
            "400050",
        ),
        ("House number 14 Rose Street pe bhej dena", "House number 14 Rose Street", None, None),
    ],
)
def test_addresses_in_every_language(
    text: str, line1: str, landmark: str | None, pincode: str | None
) -> None:
    assert parse_address(text, expecting=True) == AddressDraft(line1, landmark, pincode)


@pytest.mark.parametrize("wrong", ["56001", "5600011"])
def test_a_pincode_of_the_wrong_length_is_returned_as_typed(wrong: str) -> None:
    for text in (
        f"12A, Lake View Road, near City Mall, pin {wrong}",
        f"Flat 5, Rose Street, {wrong}",
    ):
        draft = parse_address(text, expecting=True)
        assert draft is not None
        assert draft.pincode == wrong


@pytest.mark.parametrize(
    "text",
    [
        "Sorry, 400021 hai",
        "Sorry sir, it is 400021",
        "pincode 400021",
        "४०००२१",
        "௪௦௦௦௨௧ சரி",
        "40002 nahi, 400021",
        "not 400012, it is 400021",
        "400012 galat hai, 400021 sahi hai",
        "400 021",
    ],
)
def test_a_pincode_only_correction_has_no_other_part(text: str) -> None:
    assert parse_address(text, expecting=True) == AddressDraft(None, None, "400021")


def test_two_pincodes_are_not_guessed() -> None:
    draft = parse_address("Flat 5, Rose Street, 400021 or 400012", expecting=True)
    assert draft is not None
    assert draft.pincode is None


def test_a_phone_number_is_not_part_of_the_address() -> None:
    draft = parse_address("Flat 5, Rose Street, 400021, call 9000000001", expecting=True)
    assert draft == AddressDraft("Flat 5, Rose Street", None, "400021")


@pytest.mark.parametrize(
    "text",
    [
        "kal shaam ko aana",
        "deliver after 5 pm",
        "2 din baad bhejna",
        "give me 20% off",
        "order 123456 cancel karo",
        "ghar pe koi nahi tha",
        "I am at home",
        "yes",
        "",
    ],
)
def test_ordinary_talk_is_not_an_address(text: str) -> None:
    assert parse_address(text, expecting=False) is None


def test_a_question_is_not_an_address_even_when_we_asked_for_one() -> None:
    assert parse_address("why do you need this", expecting=True) is None


@pytest.mark.parametrize(
    "text",
    [
        "Flat 5, Rose Street",
        "bus stop ke paas",
        "near the temple",
        "मंदिर के सामने",
        "கோவில் அருகில்",
        "560001",
        "५६०००१",
        "call 9000000001",
        "I shifted to a new place",
        "main ab Andheri mein rehta hoon",
        "ab indiranagar mein hoon",
        "five six zero zero zero one",
        "12/4 rose",
        "gali number teen",
    ],
)
def test_anything_like_an_address_stays_local(text: str) -> None:
    assert must_stay_local(text, expecting=False)


@pytest.mark.parametrize(
    "text",
    ["parcel kab aayega?", "tomorrow after 5 pm", "20% off do", "2 din baad", "cancel it"],
)
def test_plain_requests_may_leave(text: str) -> None:
    assert not must_stay_local(text, expecting=False)


def test_everything_stays_local_while_we_expect_an_address() -> None:
    assert must_stay_local("ok", expecting=True)


@pytest.mark.parametrize(
    ("text", "line1", "landmark", "pincode"),
    [
        (
            "C-204, Lotus Society, behind Pizza Corner, Kothrud, Pune - 411038",
            "C-204, Lotus Society, Kothrud, Pune",
            "Pizza Corner",
            "411038",
        ),
        ("No 14, Anna Salai, 600002", "No 14, Anna Salai", None, "600002"),
        ("mera ghar 45/2 hai, gali no 6, 110092", "ghar 45/2, gali no 6", None, "110092"),
        (
            "House no. 14 is wrong, it is House no. 41, Rose Street",
            "House no. 41, Rose Street",
            None,
            None,
        ),
        ("Ganesh temple", None, "Ganesh temple", None),
        ("near City Mall", None, "City Mall", None),
        ("B-17", "B-17", None, None),
    ],
)
def test_answers_when_we_asked_for_an_address(
    text: str, line1: str | None, landmark: str | None, pincode: str | None
) -> None:
    assert parse_address(text, expecting=True) == AddressDraft(line1, landmark, pincode)


@pytest.mark.parametrize("text", ["kal shaam 5 baje aana", "நாளை மாலை 5 மணிக்கு", "2-3 din baad"])
def test_a_time_is_not_an_address(text: str) -> None:
    assert parse_address(text, expecting=True) is None
