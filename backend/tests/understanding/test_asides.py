"""Messages that ask for nothing: "I am not at home", "I will tell you later".

They are the most natural answers to "we could not reach you", and they must get a real answer:
no "sorry, I did not understand", and never a booking. The sentences are our own.
"""

from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    Aside,
    BrandPolicy,
    DayWord,
    Decision,
    DecisionContext,
    Intent,
    Language,
    PincodeStatus,
    Reason,
    Slot,
    Understanding,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.asides import aside
from secondknock.understanding.pipeline import read_with_rules

TUESDAY = datetime(2027, 1, 5, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(TUESDAY, "Pune", pincode=PincodeStatus.OK)
WHICH_DAY = open_conversation(Reason.NOT_REACHABLE, Language.EN, BrandPolicy())
SHALL_WE = decide(
    WHICH_DAY.state,
    Understanding(frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, slot=Slot.EVENING),
    CONTEXT,
)

NOT_NOW = """
wait|Wait please|ok wait|hold on|hang on a minute|one minute|1 min|one sec|give me a minute
later|ok later|not now|not right now|not yet|busy|I am busy|busy right now|driving|I'm driving now
let me think|let me check and tell you|let me ask my wife|I need some time|give me some time
I will tell you later|tell you later|I'll let you know|will let you know tomorrow
I will confirm later|will confirm in the evening|I'll get back to you|not sure|not sure yet
maybe|shayad|let me see|I don't know|I dont know yet|no idea|haven't decided
I have to ask my husband
ruko|rukiye|ruko zara|ek minute|ek minute ruko|thodi der ruko|haan ruko|abhi nahi|abhi busy hoon
baad mein|baad me|baad mein batata hoon|main baad mein batati hoon bhai|kal bataunga
kal tak batata hu|shaam ko batata hu|thodi der mein batata hu|1 ghante baad batata hu
soch ke batata hoon|sochne do|sochna padega|thoda time do|thoda time chahiye|pata nahi
abhi pata nahi|biwi se puch ke batata hu|ghar pe puch ke bataunga|mummy se puchna padega
baad mein dekhte hai|haan baad mein batata hu
रुको|रुकिए|एक मिनट|अभी नहीं|बाद में|बाद में बताता हूँ|सोचकर बताऊंगा|कल बताऊंगा|पता नहीं
सोचने दो|घर पर पूछ के बताती हूँ|थोड़ा टाइम दीजिए|अभी बिजी हूँ
irunga|konjam irunga|konjam wait pannunga|oru nimisham|apram solren|yosichu solren
naalaikku solren|veetla kettu solren|theriyala|busy ah iruken|konjam time kudunga
இருங்க|கொஞ்சம் இருங்க|ஒரு நிமிஷம்|அப்புறம் சொல்றேன்|யோசிச்சு சொல்றேன்|நாளைக்கு சொல்றேன்|தெரியல
"""
AWAY = """
I am not at home|im not home|not at home|nobody at home|no one is at home|I am out of station
out of station|sorry, I am out of town|I am outside right now|travelling|I am travelling
I can't|nahi ho payega|busy that day|us din busy hu|I will not be home|nobody will be home
ghar pe nahi rahunga|not this week|is hafte nahi
I am at work|at work|I am in office|I am on leave|not available
ghar pe nahi hu|main ghar par nahi hoon|abhi ghar pe nahi hu|ghar pe koi nahi hai
main bahar hu|abhi bahar hoon|bahar gaya hu|gaon gaya hu|gaon me hu|office me hu
main hospital mein hoon|shaadi me hu|shehar se bahar hu
घर पर नहीं हूँ|मैं घर पर नहीं हूँ|घर पर कोई नहीं है|मैं बाहर हूँ|ऑफिस में हूँ|गांव गया हूँ
veetla illa|naan veetla illa|veetla yaarum illa|naan oorla illa|veliya iruken|office la iruken
வீட்ல இல்ல|நான் வீட்ல இல்ல|வீட்ல யாரும் இல்ல|நான் ஊர்ல இல்ல|வெளிய இருக்கேன்
"""
HEARD = """
I am at home|I'm home now|I was not at home|I was at work|I was out|I was sleeping
ghar pe hu|main ghar pe hi hu|main ghar pe nahi tha|main bahar tha|office me tha|so raha tha
घर पर हूँ|मैं घर पर नहीं था|मैं बाहर था
naan veetla iruken|veliya irundhen|வீட்ல இருக்கேன்|வெளிய இருந்தேன்
acha, mera phone band tha|oh my phone was off
mera phone band tha|phone switched off tha|my phone was switched off|phone silent pe tha
sorry, I missed the call
call miss ho gaya|phone nahi utha paya|network nahi tha|no signal here
battery dead
main ghar pe hi tha|mai to ghar pe hi tha|acha acha|because I was at work
quality kharab hai|quality was bad|price zyada tha|colour accha nahi hai
phone off la irundhuchu|மொபைல் ஆஃப்ல இருந்துச்சு|मेरा फोन बंद था
as you wish|you decide|up to you|aap dekh lo|aap bata do|aap hi bata do|jaisa aap chahe|आप देख लो
urgent|urgent hai|very urgent|asap|as soon as possible|jaldi|jaldi karo|right now
abhi|जल्दी|சீக்கிரம்
?|??|🙏|🙏🏽|hmm
"""


def _each(*tables: str) -> list[str]:
    found = [one.strip() for table in tables for one in table.replace("\n", "|").split("|")]
    return [one for one in found if one]


def _read(asked: Decision, words: str) -> Understanding:
    return read_with_rules(words, False, TUESDAY.date(), asked.replies)


def _answer(asked: Decision, words: str) -> tuple[list[str], int]:
    decision = decide(asked.state, _read(asked, words), CONTEXT)
    return [ref.key for ref in decision.replies], len(decision.writes)


@pytest.mark.parametrize("words", _each(NOT_NOW))
def test_not_now_gets_time_and_no_booking(words: str) -> None:
    assert aside(words) is Aside.NOT_NOW
    assert _answer(WHICH_DAY, words) == (["slot_later"], 0)
    assert _answer(SHALL_WE, words) == (["slot_later", "detail_reattempt", "confirm"], 0)


@pytest.mark.parametrize(
    "words", ["ek minute", "let me ask my wife", "wait", "sochne do", "ok but not sure"]
)
def test_a_yes_after_a_pause_still_books(words: str) -> None:
    """They ask at home, and some minutes later they write "haan"."""
    later = decide(SHALL_WE.state, _read(SHALL_WE, words), CONTEXT)
    assert later.writes == ()
    assert SHALL_WE.state.pending
    [booked] = decide(later.state, _read(later, "haan"), CONTEXT).writes
    assert booked == SHALL_WE.state.pending.writes[0]


def test_a_pause_before_a_return_shows_the_return_again() -> None:
    refused = open_conversation(Reason.REFUSED, Language.EN, BrandPolicy())
    shown = decide(refused.state, _read(refused, "return it"), CONTEXT)
    assert _answer(shown, "wait") == (["detail_return", "confirm"], 0)


@pytest.mark.parametrize("words", _each(AWAY))
def test_who_is_away_is_asked_for_a_better_day(words: str) -> None:
    assert aside(words) is Aside.AWAY
    assert _answer(WHICH_DAY, words) == (["ask_day_slot"], 0)
    assert _answer(SHALL_WE, words) == (["ask_day_slot"], 0)


@pytest.mark.parametrize("words", _each(HEARD))
def test_what_needs_no_answer_changes_no_question(words: str) -> None:
    assert aside(words) is Aside.HEARD
    assert _answer(WHICH_DAY, words) == (["ask_day_slot"], 0)
    assert _answer(SHALL_WE, words) == (["detail_reattempt", "confirm"], 0)


@pytest.mark.parametrize(
    "words",
    _each(
        """
        yes|ok|confirm|ok confirm|haan|haan confirm|i confirm|yes confirm it|haan bhej do|ok done
        theek hai|seri|haan ji|yes please|ok please|ji|ji sir|ok ji|theek hai ji|kar do ji
        haan ghar pe hu|yes i am at home|haan cash ready hai|haan jaldi bhej do|hello yes
        hi, yes please
        hello ji haan bhej do|ok bye
        """
    ),
)
def test_a_yes_stays_a_yes(words: str) -> None:
    assert aside(words) is None
    assert _answer(SHALL_WE, words)[1] == 1


@pytest.mark.parametrize(
    "words",
    _each(
        """
        busy now, bring it in the evening|wait, tomorrow evening|ruko, kal shaam ko bhej do
        I am at work, bring it to my office|office me bhej do|office pe de do|kal ghar pe hu
        baad mein aana|do din baad bhejna|don't wait|tell me|batao|bata do|kab batao
        I am not at home tomorrow|abhi nahi chahiye|wait, don't send it|ruko, mat bhejo
        later cancel it|wait, I want to talk to a person|stop|baad mein message mat karna
        busy?|are you busy|call me later|confirm tomorrow evening|minute details
        """
    ),
)
def test_a_message_with_anything_else_in_it_is_no_aside(words: str) -> None:
    assert aside(words) is None


GREETINGS = """
hello|hi|Hi!|hello?|hello ji|hi ji|hello sir ji|namaste|namaste ji|vanakkam|good morning
good morning ji|ram ram ji
sir|madam|sir ji|bhai ji|madam ji|ji hello|नमस्ते|नमस्ते जी|सर जी|हेलो जी|வணக்கம்|good evening sir
haan bolo|haan ji boliye|ji boliye|yes tell me|yes speaking|bolo|bataiye|sollunga
hello haan bolo|जी बोलिए|சொல்லுங்க
"""


@pytest.mark.parametrize("words", _each(GREETINGS))
def test_a_greeting_hears_who_we_are_and_books_nothing(words: str) -> None:
    """ "Hello ji" was read as "ji", which is a yes."""
    assert _answer(WHICH_DAY, words) == (["answer_who", "ask_day_slot"], 0)
    assert _answer(SHALL_WE, words) == (["answer_who", "detail_reattempt", "confirm"], 0)


@pytest.mark.parametrize(
    "words",
    _each(
        """
        sharma ji|sharma ji ka parcel|sharma|main sharma|sarita ji|yash|yash ji ka parcel|pakhi
        hello ji mera parcel|namaste ji parcel|bhai ji mera parcel|uncle ji|mata ji
        gupta ji ka order
        शर्मा जी का पार्सल|भाई जी मेरा पार्सल
        """
    ),
)
def test_a_name_and_a_courtesy_are_no_yes(words: str) -> None:
    assert _answer(SHALL_WE, words)[1] == 0


@pytest.mark.parametrize(
    "words",
    _each(
        """
        call me|please call me|mujhe call karo|phone karo|ek baar call kar lo|phone pannunga
        can you call me|कॉल करो|போன் பண்ணுங்க
        """
    ),
)
def test_call_me_gets_the_honest_answer(words: str) -> None:
    assert _answer(WHICH_DAY, words) == (["answer_call", "ask_day_slot"], 0)


@pytest.mark.parametrize("words", _each("phir se try karo|fir se try kijiye|फिर से ट्राई करो"))
def test_try_again_is_a_wish(words: str) -> None:
    assert _answer(WHICH_DAY, words) == (["ask_day_slot"], 0)


def test_today_itself_is_today() -> None:
    """Indian English. "Itself" was a word that we did not know."""
    for words, plain in (("today itself", "today"), ("tomorrow itself", "tomorrow")):
        assert _answer(WHICH_DAY, words) == _answer(WHICH_DAY, plain)


def test_a_noted_complaint_was_understood() -> None:
    assert _answer(WHICH_DAY, "why didnt you come") == (["noted_dispute", "ask_day_slot"], 0)


# --- cash, after "the cash was not ready" -------------------------------------------------

CASH = """
cash|cash ready hai|ab cash ready hai|cash hi dunga|cash se dunga|cod|cash on delivery
i will pay cash|i have the cash
cash is ready now|paisa ready hai|कैश तैयार है|kaasu ready|cash iruku|காசு ரெடி
"""
NO_CASH = """
paise nahi the us din|no cash that day
cash nahi hai|abhi cash nahi hai|mere paas abhi cash nahi hai|cash nahi tha|itna cash nahi hai
no cash|no cash now
I don't have cash|I dont have cash now|cash not ready yet|change nahi hai|paise nahi the
घर पर कैश नहीं है
kaasu illa|cash illa|காசு இல்ல
"""
HOW_TO_PAY = open_conversation(Reason.COD, Language.EN, BrandPolicy())


@pytest.mark.parametrize("words", _each(CASH))
def test_cash_leaves_only_the_day_open(words: str) -> None:
    assert _answer(HOW_TO_PAY, words) == (["ask_day_slot"], 0)
    assert _answer(SHALL_WE, words) == (["detail_reattempt", "confirm"], 0)


@pytest.mark.parametrize("words", _each(NO_CASH))
def test_no_cash_gets_the_two_ways_out(words: str) -> None:
    assert _answer(HOW_TO_PAY, words) == (["ask_payment_or_day"], 0)


def test_no_cash_is_no_matter_for_a_paid_parcel() -> None:
    """The courier told us of nothing to pay, so we do not offer an online payment."""
    assert _answer(WHICH_DAY, "cash nahi hai") == (["ask_day_slot"], 0)


@pytest.mark.parametrize("words", _each("cash|cash ready hai|cash hi dunga"))
def test_cash_still_refuses_the_online_payment(words: str) -> None:
    online = decide(
        HOW_TO_PAY.state,
        read_with_rules("online", False, TUESDAY.date(), HOW_TO_PAY.replies),
        CONTEXT,
    )
    assert "detail_prepaid" in [ref.key for ref in online.replies]
    replies, writes = _answer(online, words)
    assert writes == 0
    assert "detail_prepaid" not in replies


def test_stop_beside_it_still_stops() -> None:
    for words in ("busy, stop", "later. STOP", "I am at work, stop messaging me"):
        assert Intent.OPT_OUT in read_with_rules(words, False, TUESDAY.date(), ()).intents


def test_an_address_question_is_asked_again_without_a_sorry() -> None:
    asked = open_conversation(Reason.ADDRESS, Language.EN, BrandPolicy())
    read = read_with_rules("wait, let me check", True, TUESDAY.date(), asked.replies)
    keys = [ref.key for ref in decide(asked.state, read, CONTEXT).replies]
    assert "slot_later" not in keys
    assert "not_understood" not in keys
    assert keys


# --- everyday words that sound like an insult -------------------------------------------


@pytest.mark.parametrize(
    "words",
    _each(
        """
        guard ke paas chor do|gate pe chor dena|wahin chor do|chor do|chhor do
        ghar ke bahar chor do
        watchman ke paas chor dijiye|baad mein|baad me aana|shaam ke baad me aana|बाद में आना
        sir mat bhejo|sar mat bhejo|सर मत भेजिए|सर मत आना|sale mein liya tha|sasta tha sale me
        """
    ),
)
def test_no_insult(words: str) -> None:
    """ "Chor" is a thief and "chor do" is "leave it there". An insult closes the chat."""
    assert Intent.ABUSE not in read_with_rules(words, False, TUESDAY.date(), ()).intents


@pytest.mark.parametrize(
    "words",
    _each(
        """
        tum chor ho|sab chor hai|chor company|bhaad mein jao|भाड़ में जाओ|saale chor|gadha hai tu
        sab ke sab chor ho tum log|चोर हो तुम
        """
    ),
)
def test_a_real_insult_is_still_one(words: str) -> None:
    assert Intent.ABUSE in read_with_rules(words, False, TUESDAY.date(), ()).intents


def test_leaving_it_with_the_guard_is_for_a_person() -> None:
    for words in ("guard ke paas chor do", "watchman ko chor dena", "padosi ke yahan chhor do"):
        assert Intent.HUMAN in read_with_rules(words, False, TUESDAY.date(), ()).intents, words
