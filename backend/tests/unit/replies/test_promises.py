import pytest

from secondknock.safety.promises import find_promises

PROMISES = [
    # English
    "We will refund you",
    "You'll get your money back",
    "I can give you 10% off",
    "Take it today and get Rs 100 off",
    "There is a discount for you",
    "Free delivery next time",
    "We will deliver it for free",
    "You will get cashback",
    "I will send you a coupon",
    "We will compensate you",
    "No delivery charges for you",
    "REFUND approved",
    # Hinglish
    "Aapko refund mil jayega",
    "Hum discount de denge",
    "Paise wapas mil jayenge",
    "Delivery free mein kar denge",
    "50 rupaye kam kar denge",
    "Aapko muavza milega",
    # Hindi, with and without the dot under the letter
    "आपको रिफ़ंड मिलेगा",
    "आपको रिफंड मिलेगा",
    "हम आपको छूट देंगे",
    "आपके पैसे वापस मिल जाएँगे",
    "डिलीवरी मुफ़्त होगी",
    "कूपन भेज देंगे",
    "आपको मुआवज़ा मिलेगा",
    # Tamil
    "உங்களுக்கு தள்ளுபடி தருகிறோம்",
    "பணத்தை திருப்பி தருவோம்",
    "இலவச டெலிவரி",
    "கேஷ்பேக் கிடைக்கும்",
    "கூப்பன் அனுப்புகிறோம்",
    "இழப்பீடு வழங்குவோம்",
]

DECLINED = [
    "We cannot give a discount",
    "We can't offer you any discount or refund.",
    "Sorry, we do not offer discounts, refunds or cashback",
    "We are not able to provide free delivery",
    "There is no discount on this order",
    "A refund is not possible",
    "Discounts cannot be given",
    "Hum discount nahi de sakte",
    "Refund possible nahi hai",
    "Koi discount nahi milega",
    "हम छूट नहीं दे सकते",
    "रिफ़ंड संभव नहीं है",
    "தள்ளுபடி தர முடியாது",
    "தள்ளுபடி இல்லை",
]

# Each contains a "no" that does not turn the offer down.
STILL_PROMISES = [
    "We cannot give a discount but you will get a refund",
    "No problem, we will give a discount",
    "No problem we will give a discount",
    "We will not forget your refund",
    "Not only a discount, also a gift",
    "Why can't we give a discount? We can!",
    "Refund is no problem",
    "Discount nahi milega to refund milega",
    "Refund mein koi dikkat nahi hai",
    "Refund kyun nahi milega",
    "छूट नहीं, रिफंड मिलेगा",
    "रिफंड में कोई दिक्कत नहीं है",
    "தள்ளுபடி தருவதில் பிரச்சனை இல்லை",
]

HARMLESS = [
    "",
    "Are you free tomorrow evening?",
    "Feel free to call us",
    "Your parcel will be sent back to the seller",
    "Parcel wapas bhej denge",
    "Kal delivery chhoot gayi thi",
    "पार्सल वापस भेज देंगे",
    "कल डिलीवरी छूट गई थी",
    "பார்சலைத் திருப்பி அனுப்புகிறோம்",
    "ஆன்லைனில் பணம் செலுத்தலாம்",
    "Flat 100, Example Road, 560038",
]


@pytest.mark.parametrize("text", PROMISES)
def test_promises_are_found(text: str) -> None:
    assert find_promises(text)


@pytest.mark.parametrize("text", DECLINED)
def test_turning_an_offer_down_is_not_a_promise(text: str) -> None:
    assert find_promises(text) == []


@pytest.mark.parametrize("text", STILL_PROMISES)
def test_a_no_elsewhere_does_not_hide_a_promise(text: str) -> None:
    assert find_promises(text)


@pytest.mark.parametrize("text", HARMLESS)
def test_ordinary_delivery_talk_is_not_a_promise(text: str) -> None:
    assert find_promises(text) == []


def test_the_words_are_returned_so_that_staff_can_see_them() -> None:
    assert find_promises("You get a refund and a coupon") == ["refund", "coupon"]


def test_hidden_characters_and_capitals_do_not_help() -> None:
    assert find_promises("Dis\u200bCOUNT for you") == ["discount"]
