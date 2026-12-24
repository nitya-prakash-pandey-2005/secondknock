"""A yes books a delivery. Which messages count as one, and which must be asked again?"""

import pytest

from secondknock.contracts import Intent, Slot
from secondknock.understanding.rules import understand_by_rules
from secondknock.understanding.yes import is_plain_yes


def confirms(text: str) -> bool:
    return Intent.CONFIRM in understand_by_rules(text, expecting_address=False).intents


# Each of these holds a yes, and something that limits, delays, questions or contradicts it.
NOT_A_YES = [
    # "I see", and nothing more
    "accha",
    "achha ji",
    "अच्छा",
    # later, or not yet
    "Yes, wait",
    "yes wait a minute",
    "ok hold on",
    "yes but later",
    "yes, not now",
    "ok give me some time",
    "yes, I will tell you",
    "haan, ek minute ruko",
    "haan baad mein",
    "haan abhi nahi",
    "theek hai baad me batata hoon",
    "haan ruk jao thoda",
    "हाँ, एक मिनट रुको",
    "हाँ लेकिन बाद में",
    "ठीक है, अभी नहीं",
    "ஆம், ஒரு நிமிடம் இருங்க",
    "சரி, அப்புறம் சொல்றேன்",
    "aama, appuram sollren",
    # only under a condition
    "yes if my wife is home",
    "haan main ghar pe rahunga to bhej do",
    "हाँ मैं घर पर रहूँगा तो भेज दो",
    "yes but only if he calls first",
    "ok if it is before 11",
    "yes, provided you bring change",
    "yes unless it rains",
    "yes after 6pm only",
    "yes but only evening",
    "haan agar main ghar pe hua to",
    "haan par pehle call karna",
    "theek hai lekin driver ko bolo phone kare",
    "हाँ अगर कोई घर पर हो",
    "हाँ पर पहले कॉल करना",
    "சரி, ஆனால் முதலில் போன் பண்ணுங்க",
    "seri aana call pannitu vaanga",
    # taken back or already over
    "yes forget it",
    "yes no",
    "ok never mind",
    "ok I got the parcel already",
    "yes I already received it",
    "yes, my brother took it yesterday",
    "haan mil gaya",
    "haan rehne do",
    "हाँ मिल गया",
    "ஆமா, கிடைச்சிருச்சு",
    # something is wrong
    "yes but the address is old",
    "yes but I moved to another house",
    "ok but the name is wrong",
    "yes but not at this number",
    "haan lekin address purana hai",
    "हाँ लेकिन पता पुराना है",
    "ஆம், ஆனால் முகவரி பழையது",
    # a question
    "right, and who are you?",
    "yes?",
    "yes. When will it come?",
    "ok but how much is it",
    "correct, but who ordered this",
    "haan par kitna dena hai",
    "sahi hai kya",
    "हाँ, पर कौन बोल रहा है",
    "சரி, எவ்வளவு கொடுக்கணும்",
    # a doubt
    "yes maybe",
    "yes I think",
    "ok let me ask my husband",
    "haan shayad",
    "yes but",
    "haan lekin",
    "yes 🤔",
    "ok whatever",
    "yes yes very funny",
    "yes, not good",
    "yes tomorrow evening but",
    "yes. tomorrow?",
    "yes. is it correct",
    "yes, 6 pm",
    "haan 6 baje",
    "yes but tomorrow is not good",
    "ok bye forever, forget it",
]

HARMLESS = [
    "yes",
    "Yes!",
    "yes please",
    "yes, thank you so much",
    "ok thanks",
    "ok thank you 🙏",
    "yes correct bhai",
    "yes sir",
    "yes, that's right",
    "yes that is correct",
    "yes, go ahead",
    "ok go ahead please",
    "yes, do it",
    "yes, please deliver",
    "yes, I will be home",
    "yes, no problem",
    "yes yes",
    "yes, thanks for the help",
    "ok bye",
    "haan cash ready rakhunga",
    "yes tomorrow morning is good",
    "correct 👍",
    "sure, thanks",
    "yes, the address is correct",
    "haan",
    "haan ji",
    "haan ji sahi hai",
    "haan bhai theek hai",
    "haan ye to sahi hai",
    "ji haan bilkul",
    "haan kar do",
    "haan bhej do",
    "theek hai, dhanyavaad",
    "haan main ghar pe rahunga",
    "haan, koi dikkat nahi",
    "हाँ",
    "हाँ जी",
    "हाँ, सही है",
    "जी हाँ, धन्यवाद",
    "ठीक है भेज दीजिए",
    "ஆம்",
    "ஆமாங்க",
    "ஆம், நன்றி",
    "சரிங்க அண்ணா",
    "ஆமா, சரியா இருக்கு",
    "aama anna",
    "seri, anuppunga",
]

# People also answer with these alone. Inside a longer message they mean something else.
SHORT_YES = [
    "ji",
    "Ji",
    "जी",
    "जी।",
    "ya",
    "y",
    "Y",
    "go ahead",
    "Go ahead please",
    "do it",
    "please do",
    "kar do",
    "kar dijiye",
    "ji kar do",
    "कर दो",
    "कर दीजिए",
    "pannunga",
    "பண்ணுங்க",
    "செய்யுங்கள்",
]
NOT_A_SHORT_YES = [
    "ji nahi",
    "ji kaun",
    "ji?",
    "जी नहीं",
    "y not",
    "y u calling",
    "kal ya parso",
    "do it later",
    "cancel kar do",
    "band kar do",
    "address change kar do",
    "go ahead and cancel",
    "discount kar do",
    "cancel pannunga",
    "கேன்சல் பண்ணுங்க",
    "please",
    "bhai",
    "hello",
]


def test_the_table_is_big_enough() -> None:
    assert len(set(NOT_A_YES)) >= 60


@pytest.mark.parametrize("text", NOT_A_YES)
def test_a_yes_with_a_doubt_is_not_a_yes(text: str) -> None:
    assert not confirms(text)


@pytest.mark.parametrize("text", HARMLESS)
def test_a_yes_with_something_harmless_is_a_yes(text: str) -> None:
    found = understand_by_rules(text, expecting_address=False)
    assert Intent.CONFIRM in found.intents
    assert not found.needs_clarification


@pytest.mark.parametrize("text", SHORT_YES)
def test_a_short_yes(text: str) -> None:
    assert confirms(text)


@pytest.mark.parametrize("text", NOT_A_SHORT_YES)
def test_what_only_looks_like_a_short_yes(text: str) -> None:
    assert not confirms(text)


@pytest.mark.parametrize(
    "text", ["yes, cancel it", "haan cancel kar do", "yes, I don't want it", "ஆம், வேண்டாம்"]
)
def test_a_yes_to_a_return_may_repeat_the_wish(text: str) -> None:
    assert understand_by_rules(text, False).intents == {Intent.CONFIRM, Intent.CANCEL}


@pytest.mark.parametrize("text", ["yes, online", "haan upi se kar dunga", "ok send the link"])
def test_a_yes_to_online_payment_may_repeat_the_wish(text: str) -> None:
    assert understand_by_rules(text, False).intents >= {Intent.CONFIRM, Intent.PREPAID}


@pytest.mark.parametrize("text", ["yes tomorrow evening", "haan kal shaam ko", "ஆம் நாளை மாலை"])
def test_a_yes_may_repeat_the_time(text: str) -> None:
    found = understand_by_rules(text, False)
    assert Intent.CONFIRM in found.intents
    assert found.slot is Slot.EVENING


def test_cancel_is_harmless_only_beside_a_return() -> None:
    assert is_plain_yes("yes, cancel", has_time=False, returns=True, pays_online=False)
    assert not is_plain_yes("yes, cancel", has_time=False, returns=False, pays_online=False)
