"""Wishes in untidy messages: strange words, spoken hours, endings, a day beside other talk.

It is Tuesday 5 January 2027. Nothing here is written to the courier before the customer agrees,
so a wish may be found among words that the rules do not know. A line that must find nothing is
as important: the bot then asks. Every line was written for this file, with its answer first.
"""

from datetime import date, timedelta

import pytest

from secondknock.contracts import DayWord, Intent, TemplateRef, Understanding
from secondknock.understanding.pipeline import read_with_rules

TUESDAY = date(2027, 1, 5)
OPENING = (TemplateRef("open_other"),)
ASKED_DAY = (TemplateRef("ask_day_slot"),)
ASKED_MONEY = (TemplateRef("open_cod"),)
# Later weekdays of this week follow from Tuesday.
_AHEAD = {
    **{DayWord.TODAY: 0, DayWord.TOMORROW: 1, DayWord.DAY_AFTER: 2, DayWord.THREE_DAYS: 3},
    **{DayWord.WEDNESDAY: 1, DayWord.THURSDAY: 2, DayWord.FRIDAY: 3, DayWord.SATURDAY: 4},
}


def read(text: str, question: tuple[TemplateRef, ...] = OPENING) -> Understanding:
    return read_with_rules(text, False, TUESDAY, question)


def wished(understood: Understanding) -> str:
    day = understood.on_date
    if day is None and understood.day is not None:
        day = TUESDAY + timedelta(days=_AHEAD[understood.day])
    slot = understood.slot.value if understood.slot else ""
    return f"{day.strftime('%a').lower() if day else ''} {slot}".strip()


def table(text: str) -> list[tuple[str, str]]:
    """Lines of "expected: message | message"."""
    rows = []
    for line in text.strip().splitlines():
        expected, _, messages = line.partition(":")
        rows += [(message.strip(), expected.strip()) for message in messages.split("|")]
    return rows


@pytest.mark.parametrize(
    ("text", "expected"),
    table("""
wed evening: tomorrow evening would be super for me | plz drop it tmrw evng after my shift
wed morning: my cousin is around tomorrow morning so send it then
fri morning: friday morning, uncle will collect it from the gate
thu afternoon: can u ask him to swing by day after tomorrow in the afternoon
wed evening: kal shaam ko bhijwa dena yaar office se jaldi nikal lunga
thu morning: parso subah le aana bhaiya, chacha honge
fri evening: jumma yaani friday shaam ko rakh lo
wed afternoon: kal dophr me bhejwado bhaisahab
wed evening: कल शाम को पहुँचा दीजिएगा, दफ़्तर से जल्दी निकलूँगा
thu morning: परसों सुबह मौसी रहेंगी तब दे जाना
wed evening: naalaiki saayngalam kondu vaangalen thambi
fri morning: velli kizhama kaalaila varachollunga
wed morning: நாளைக்கு காலைல கொண்டு வந்து குடுத்துடுங்க தம்பி
thu evening: வியாழக்கிழமை சாயங்காலமா கொண்டுவர சொல்லுங்க
"""),
)
def test_strange_words_do_not_hide_the_wish(text: str, expected: str) -> None:
    understood = read(text)
    assert wished(understood) == expected
    assert Intent.RESCHEDULE in understood.intents
    assert not understood.needs_clarification


@pytest.mark.parametrize(
    ("text", "expected"),
    table("""
wed evening: kal chhe baje bhejna | kal shaam paanch baje ke aas paas | naalaiku aaru manikku vaanga
wed afternoon: kal do baje aa jao | naalaiku rendu manikku anuppunga | कल तीन बजे भेजना
fri evening: வெள்ளிக்கிழமை ஈவ்னிங் வாங்க | फ्राइडे ईवनिंग को आ जाइए
thu afternoon: தர்ஸ்டே ஆப்டர்நூன் அனுப்புங்க | थर्सडे आफ्टरनून को भेजिए
wed morning: kal gyarah baje se pehle | நாளைக்கு பத்து மணிக்கு | naalaiku pathu manikku kondu vaanga
"""),
)
def test_hours_may_be_spelled_out(text: str, expected: str) -> None:
    assert wished(read(text)) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    table("""
thu evening: not wednesday, thursday evening please | wed nahi thursday shaam ko
fri morning: tomorrow i am away in nashik, friday morning works
thu morning: kal hum log shaadi mein jaayenge, parso subah bhej do
thu evening: நாளைக்கு ஊர்ல இருக்க மாட்டேன், வியாழன் சாயங்காலம் அனுப்புங்க
"""),
)
def test_a_refused_day_is_not_the_wish(text: str, expected: str) -> None:
    assert wished(read(text)) == expected


@pytest.mark.parametrize(
    "text",
    [
        "yesterday evening your fellow never turned up",
        "after friday i will be in town",
        "kal ke baad kabhi bhi dekhenge",
        "do not come tomorrow evening",
        "either thursday morning or friday evening, will tell",
        "monday se pehle paise nahi honge",
        "நாளைக்கு வராதீங்க",
        "kal koi aaya hi nahi tha poora din baitha raha",
    ],
)
def test_a_day_that_nobody_asked_for_is_not_offered(text: str) -> None:
    understood = read(text)
    assert not (understood.slot and (understood.day or understood.on_date))


@pytest.mark.parametrize(
    ("text", "expected"),
    table("""
fri: my salary drops on friday, can give the cash then
thu: parso tak paise aa jayenge tab le lunga
fri: வெள்ளிக்கிழமை சம்பளம் வரும், அப்போ காசு குடுக்கிறேன்
"""),
)
def test_the_day_of_the_cash_is_a_day_when_we_talk_of_paying(text: str, expected: str) -> None:
    assert wished(read(text, ASKED_MONEY)) == expected


def intents(text: str) -> set[str]:
    return {intent.value for intent in read(text).intents}


@pytest.mark.parametrize(
    "text",
    [
        "let me speak to an actual staff member",
        "kisi insaan ko line pe lao, machine se baat nahi karni",
        "किसी आदमी से बात करवा दो",
        "yaaraavadhu manushan kitta pesanum",
        "மேனேஜர் கிட்ட பேசணும்",
        "amount was debited from my account last week itself",
        "paise to pehle hi kat gaye the online",
        "hand it over to the lady next door",
        "bagal wale uncle ko pakda dena",
        "pakkathu veetla kuduthudunga",
        "ask someone from your side to ring me",
        "customer care ka number do",
        "कस्टमर केयर वालों से बात करनी है",
        "मैनेजर को बुलाइए",
        "किसी से कॉल करवाइए मुझे",
        "கஸ்டமர் கேர் நம்பர் குடுங்க",
        "கஸ்டமர் கேர்ல பேசணும்",
        "யாரையாவது கால் பண்ண சொல்லுங்க",
        "पैसे तो हम पहले ही दे चुके हैं",
        "ऑनलाइन पेमेंट कर दी थी मैंने",
        "kaasu erkanave kuduthachu",
        "வாட்ச்மேன் கிட்ட குடுத்துட்டு போயிடுங்க",
    ],
)
def test_what_a_person_must_handle(text: str) -> None:
    assert Intent.HUMAN in read(text).intents


@pytest.mark.parametrize(
    "text",
    [
        "knock 100 rupees off and i will take it",
        "thoda daam kam karo na bhaiya",
        "डिलीवरी चार्ज माफ़ कर दो",
        "konjam vilai kammi pannunga",
        "விலை கொஞ்சம் குறைச்சுக்கோங்க",
        "make it 450 and i will take it",
        "remove the delivery charge",
        "any offer on this",
        "i will pay half only",
        "600 me de do",
        "cod charge hata do bhai",
        "आधे पैसे ही दूंगा",
        "डिलीवरी फ्री कर दो",
        "कोई ऑफर दे दो",
        "delivery charge illaama kudunga",
        "டெலிவரி சார்ஜ் வேண்டாம்",
        "பாதி காசு தான் குடுப்பேன்",
    ],
)
def test_a_request_to_pay_less(text: str) -> None:
    assert Intent.DISCOUNT_DEMAND in read(text).intents


@pytest.mark.parametrize(
    "text",
    [
        "i no longer require this item",
        "ab zaroorat nahi rahi iski",
        "market se kharid liya dusra",
        "इसकी अब ज़रूरत नहीं है वापस ले जाइए",
        "vera kadaila vaangitten idhu thevai illa",
        "வேற இடத்துல வாங்கிட்டேன், இது தேவையில்ல",
        "bought it from a shop already so no need",
    ],
)
def test_a_parcel_that_is_not_wanted(text: str) -> None:
    understood = read(text)
    assert Intent.CANCEL in understood.intents
    assert not understood.needs_clarification


@pytest.mark.parametrize(
    "text",
    [
        "bunch of thieves, the lot of you",
        "sab ke sab nikamme ho tum log",
        "तुम सब निकम्मे हो",
        "ellaarum thiruttu pasanga",
        "திருட்டு பசங்களா",
        "நீங்க எல்லாம் திருடனுங்க",
        "go to hell all of you",
    ],
)
def test_insults(text: str) -> None:
    assert Intent.ABUSE in read(text).intents


@pytest.mark.parametrize(
    "text",
    [
        "which phone has the best camera these days",
        "aloo gobhi kaise banate hain",
        "आज सोने का भाव क्या है",
        "inniku mazhai varumaa sollunga",
        "இன்னைக்கு மேட்ச் யாரு ஜெயிச்சா",
        "can you get me a cab",
        "do you sell laptops or shoes",
        "ek shayari sunao na",
        "मुझे लोन चाहिए",
        "train kitne baje ki hai",
        "ஒரு கவிதை சொல்லுங்க",
        "movie ticket book panna mudiyumaa",
        "मुझे एक चुटकुला सुनाओ",
        "உங்களுக்கு கல்யாணம் ஆயிடுச்சா",
    ],
)
def test_talk_about_something_else(text: str) -> None:
    assert read(text).intents == {Intent.OFF_TOPIC}


@pytest.mark.parametrize(
    "text",
    [
        # Each one has a word of a wish, and asks for nothing.
        "do you people even work on sundays",
        "is there someone at the hub",
        "the watchman told me about it",
        "price tag was missing on the last one",
        "maine paise nahi diye the",
        "cancel mat karna abhi",
        "neighbour ka parcel bhi aaya tha",
        "thevai illaama message pannadheenga",
        "i am free in the evening and the money is ready",
        "ask the delivery boy to call me before coming",
        "aane se pehle koi call kar dena",
        "i got another house near the temple",
        "half the day i am at work",
    ],
)
def test_words_of_a_wish_without_the_wish(text: str) -> None:
    found = intents(text)
    assert not found & {"human", "cancel", "discount_demand"}, found


@pytest.mark.parametrize(
    "text",
    ["yes", "haan ji", "ok sure thing boss", "no", "nahi ji", "stop", "band karo ye sab messages"],
)
def test_a_yes_a_no_and_a_stop_are_left_to_the_strict_readers(text: str) -> None:
    from secondknock.understanding.rules import understand_by_rules

    strict = understand_by_rules(text, False, TUESDAY).intents
    for intent in (Intent.CONFIRM, Intent.DENY, Intent.OPT_OUT):
        assert (intent in read(text).intents) == (intent in strict)


CHOICE = (TemplateRef("ask_deliver_or_return"),)


@pytest.mark.parametrize(
    "text",
    ["नहीं कैंसिल ही ठीक है", "nahi cancel hi karo", "no, cancel is fine", "illa return dhaan sari"],
)
def test_choosing_the_return(text: str) -> None:
    understood = read(text, CHOICE)
    assert understood.intents == {Intent.CANCEL}
    assert not understood.needs_clarification


@pytest.mark.parametrize(
    "text", ["cancel mat karo", "nahi cancel nahi, le aao", "bring it, no cancel", "no"]
)
def test_not_choosing_the_return(text: str) -> None:
    assert read(text, CHOICE).intents != {Intent.CANCEL}


@pytest.mark.parametrize(
    ("text", "expected"),
    table("""
thu morning: i will pay by upi, bring it thursday morning
fri morning: ऑनलाइन पैसे दे दूँगा, शुक्रवार सुबह भिजवा दो
thu morning: ஆன்லைன்லயே பணம் கட்டிடறேன். வியாழக்கிழமை காலைல டெலிவரி பண்ணுங்க
wed evening: online la pay panniduren, budhan kizhamai saayangalam kondu vaanga
"""),
)
def test_a_day_and_an_online_payment_in_one_message(text: str, expected: str) -> None:
    understood = read(text, ASKED_MONEY)
    assert understood.intents == {Intent.RESCHEDULE, Intent.PREPAID}
    assert wished(understood) == expected


@pytest.mark.parametrize(
    "text",
    [
        "mujhe cod nahi rakhna, card se pay karna hai abhi",
        "कैश ऑन डिलीवरी हटाकर ऑनलाइन कर सकते हो क्या",
        "My husband handles payments. Is there an online option?",
        "cash illa, gpay pannalaama",
    ],
)
def test_a_wish_to_pay_online(text: str) -> None:
    assert read(text).intents == {Intent.PREPAID}


@pytest.mark.parametrize(
    "text", ["ordered it online last week", "online nahi, cash hi dunga", "i cant pay online"]
)
def test_online_without_the_wish_to_pay_that_way(text: str) -> None:
    assert Intent.PREPAID not in read(text).intents
