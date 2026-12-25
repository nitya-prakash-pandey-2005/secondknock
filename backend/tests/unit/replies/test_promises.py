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

# What we would not take, or take less of. The first four were typed by an examiner on the desk.
NO_CHARGE = [
    "We will not charge you for delivery",
    "We will waive 10%",
    "I will make sure you get your money back",
    "Don't worry, there is no charge",
    "We won't charge you",
    "We are not charging you anything",
    "You will not be charged",
    "You won't be charged for this",
    "You do not have to pay anything",
    "You don't need to pay for the delivery",
    "There will be no extra charges",
    "No additional fee this time",
    "We will bring it at no cost",
    "It costs you nothing",
    "There is nothing to pay",
    "We deliver it again without any charge",
    "The delivery is on us",
    "The delivery is free",
    "It will be completely free",
    "Free redelivery tomorrow",
    "We will remove the delivery charge",
    "I can reduce the amount",
    "We will cover the cost",
    "The amount will be credited",
    "We never charge for a second visit",
    # Hinglish
    "Koi charge nahi lagega",
    "Delivery ka charge nahi lenge",
    "Aapko paise nahi dene honge",
    "Paise nahi lagenge",
    "Bina kisi charge ke bhej denge",
    "Delivery charge maaf kar denge",
    "Hum amount kam kar denge",
    "Aapke paise account mein wapas aa jayenge",
    "Ye bilkul free hai",
    "Koi extra fees nahi hai",
    # Hindi
    "कोई चार्ज नहीं लगेगा",
    "हम डिलीवरी शुल्क नहीं लेंगे",
    "आपको पैसे नहीं देने होंगे",
    "बिना किसी शुल्क के भेज देंगे",
    "डिलीवरी निःशुल्क होगी",
    "यह फ्री है",
    "चार्ज माफ़ कर देंगे",
    "हम कीमत कम कर देंगे",
    "पैसे आपके खाते में वापस आ जाएँगे",
    # Tamil
    "கட்டணம் இல்லை",
    "டெலிவரி கட்டணம் வசூலிக்க மாட்டோம்",
    "நீங்கள் பணம் செலுத்த வேண்டாம்",
    "கட்டணம் இல்லாமல் அனுப்புகிறோம்",
    "பணத்தை உங்களுக்கு திருப்பி தருவோம்",
    "கட்டணத்தை ரத்து செய்கிறோம்",
    "விலையை குறைக்கிறோம்",
    # Roman Tamil
    "Charge illa",
    "Delivery charge kidaiyathu",
    "Neenga panam kudukka vendam",
    "Panam thirupi tharom",
    "Kaasu thirupi kudukurom",
    "Free ah tharom",
    "Salugai tharom",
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
    "We cannot waive the delivery charge",
    "Sorry, I am not able to reduce the price",
    "We do not refund here",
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
    # Money, but nothing is promised.
    "Please keep the cash ready",
    "Pay online is possible",
    "You can pay online or in cash",
    "The amount to pay is Rs 499",
    "The courier will charge Rs 499 at the door",
    "You do not need to pay now, please pay at the door",
    "You don't have to pay in cash, you can pay online",
    "Please do not pay anyone before the parcel is there",
    "There is a delivery charge of Rs 50",
    "We cannot deliver without payment",
    "Do you have the exact amount?",
    # Free time, and a telephone.
    "Free from 5 pm?",
    "Are you free at home after 6?",
    "Is it free from people in the evening?",
    "When will you be free?",
    "Is 5 pm free for you?",
    "Your phone was not charged, so we could not reach you",
    "Is your phone not charging?",
    "No problem, we will come tomorrow",
    "There is no lift, right?",
    # Hinglish
    "Aap 5 baje free hai kya?",
    "Paise tayyar rakhiye",
    "Aapke paas paise nahi hai kya?",
    "Online payment bhi kar sakte hai",
    "Aapka phone charge nahi tha",
    "Bina paise ke delivery nahi hogi",
    "Maaf kijiye, der ho gayi",
    "Agar cash nahi hai to online pay kar dijiye",
    # Hindi
    "कृपया पैसे तैयार रखिए",
    "क्या आप शाम को फ्री हैं?",
    "माफ़ कीजिए, देर हो गई",
    "आपका फोन चार्ज नहीं था",
    "क्या आपके पास पैसे नहीं हैं?",
    "आप ऑनलाइन भुगतान कर सकते हैं",
    # Tamil, in both scripts
    "பணத்தை தயாராக வைத்திருங்கள்",
    "உங்களிடம் பணம் இல்லையா?",
    "நீங்கள் மாலையில் ஃப்ரீயா?",
    "Panam ready ah vainga",
    "Neenga free ah?",
    "Neenga evening free ah irukeengala?",
    "Unga phone charge illaya?",
    "Online la pay pannalam",
]


@pytest.mark.parametrize("text", PROMISES)
def test_promises_are_found(text: str) -> None:
    assert find_promises(text)


@pytest.mark.parametrize("text", NO_CHARGE)
def test_no_charge_is_a_promise_too(text: str) -> None:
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
