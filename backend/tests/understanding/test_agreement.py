"""The answer to "Shall I book this?". A wrong yes sends a van that nobody asked for.

What we showed is always: tomorrow, 6 January, in the evening. The tests look at what the decision
writes, because it also compares the day and the slot. The phrases were invented for this file.
"""

from dataclasses import replace
from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    ConversationState,
    DayWord,
    Decision,
    DecisionContext,
    Intent,
    Language,
    Lifecycle,
    Pending,
    Reason,
    Slot,
    TemplateRef,
    Understanding,
    WriteIntent,
    WriteOp,
)
from secondknock.decisions.decide import decide
from secondknock.safety.masking import KnownValues
from secondknock.understanding.agreement import Agreement, agreement
from secondknock.understanding.llm import NoProvider
from secondknock.understanding.llm_answer import LlmAnswer, to_understanding
from secondknock.understanding.llm_ledger import LlmLedger
from secondknock.understanding.pipeline import MessageContext, understand
from secondknock.understanding.rules import understand_by_rules

NOW = datetime(2027, 1, 5, 11, 0, tzinfo=IST)
SHOWN = {"date": "2027-01-06", "slot": "evening"}
BOOKING = WriteIntent(WriteOp.REATTEMPT, SHOWN)
STOP = WriteIntent(WriteOp.OPT_OUT)
ASKED = (TemplateRef("detail_reattempt", SHOWN), TemplateRef("confirm"))
ASKED_TO_RETURN = (TemplateRef("detail_return"), TemplateRef("confirm"))
A_YES = LlmAnswer(
    intents=[Intent.CONFIRM],
    day=None,
    slot=None,
    only_about_the_past=False,
    needs_clarification=False,
)

ENGLISH = """
    yes send it to my mothers house|ok deliver to my sister|yes but give it to the watchman
    ok keep it at the shop|yes send to new place|ok but come early|yes come late
    ok a bit later|yes in the morning itself|ok sunday|yes any day next week
    sure after christmas|ok on the 10th|yes 10th evening|yes some other day
    okay i was asking about the refund|yes i am asking you|ok who are you|yes who is this
    yes speaking|yes tell me|ok noted, will revert|ok i will see|ok will think
    fine, whatever, you never come|yes yes you said that before|ok but i am out of station
    yes i am out of town|yes but nobody will be home|ok but i am not home|yes i am in office
    ok i will not be there|yes i wont be at home|ok only if you call|ok call me first
    yes call before coming|yes check the address first|ok pay by card|yes i will pay by gpay
    ok reduce the price|yes free delivery|yes do i have to pay|ok how much|yes what is it
    ok which parcel|yes i didnt order this|ok i already got it|yes received already
    ok take it back|yes return it|ok send it back|yes i dont want it|ok forget it|leave it
    fine leave it|no thanks|not now|ok not now|ok stop|yes wait|hold on|ok one minute|ok 5 min
    yes its urgent today|send now|ok send right now|yes immediately|yes today only|ok by noon
    ok 7 am|yes before 9
    """

HINGLISH = """
    haan mummy ke ghar bhej do|theek hai behan ke yahan bhej do|haan watchman ko de dena
    theek hai dukaan pe de do|haan raat ko|theek hai raat 9 baje|haan jaldi subah
    theek hai itvaar ko|haan agle hafte|theek hai 10 tarikh ko|haan kisi aur din
    theek hai baad me|haan boliye|haan kaun|haan bataiye|theek hai batata hu
    theek hai sochta hu|haan main bahar hu|haan main ghar pe nahi hu
    theek hai par ghar pe koi nahi|haan office me hu|haan gaon gaya hu
    theek hai pehle call karna|haan aane se pehle phone karna|theek hai kitna dena hai
    haan kya hai isme|haan mil gaya|theek hai mil chuka hai|haan wapas le jao
    theek hai rehne do|haan rehne do|chhodo|theek hai chhod do|haan ruko|ek minute
    haan abhi bhej do|theek hai aaj hi|haan turant|haan maine order nahi kiya
    haan upi se dunga|theek hai card se|haan sasta karo|haan muft me|haan roz yahi bolte ho
    haan jhooth mat bolo|theek hai dekhenge|haan ho sakta hai|theek hai koshish karunga
    haan agar mummy ghar pe hui|jab main aau tab|haan do din baad|theek hai kal nahi
    haan kal chhod ke
    """

HINDI = """
    हाँ मम्मी के घर भेज दो|ठीक है बहन के यहाँ भेज दो|हाँ चौकीदार को दे देना
    ठीक है दुकान पर दे दो|हाँ रात को|ठीक है इतवार को|हाँ अगले हफ्ते|ठीक है दस तारीख को
    हाँ किसी और दिन|ठीक है बाद में|हाँ मैं बाहर हूँ|हाँ मैं घर पर नहीं हूँ|हाँ दफ्तर में हूँ
    हाँ गाँव गया हूँ|ठीक है पहले फोन करना|हाँ मिल गया|ठीक है रहने दो|हाँ छोड़ दो
    हाँ अभी भेज दो|हाँ तुरंत|हाँ मैंने ऑर्डर नहीं किया|हाँ यूपीआई से दूँगा|हाँ सस्ता करो
    ठीक है देखेंगे|हाँ हो सकता है|ठीक है कोशिश करूँगा|हाँ दो दिन बाद|हाँ नए पते पर भेजो
    हाँ मेरे भाई के पते पर|हाँ थोड़ा जल्दी|हाँ थोड़ी देर से|हाँ वापस ले जाओ|हाँ बुधवार की सुबह
    हाँ गुरुवार को|हाँ आज|हाँ सुबह वाला|ठीक है दोपहर वाला समय
    """

ROMAN_TAMIL = """
    aama amma veetuku anupunga|seri akka veetla kudunga|aama watchman kitta kudunga
    seri kadaila kudunga|aama night vaanga|seri nyayiru vaanga|aama adutha vaaram
    seri 10am thedi|aama vera naal|seri appuram|aama sollunga|seri paakuren
    aama naan veliya iruken|aama naan veetla illa|seri office la iruken|aama oorla illa
    seri mudhalla call pannunga|aama kedaichiduchu|seri vidunga|aama ippo anupunga
    aama udane anupunga|aama naan order pannala|aama gpay la katren|seri konjam kammi pannunga
    aama mudinja|seri try panren|aama rendu naal kalichu|aama pudhu address ku anupunga
    aama thambi veetuku|seri konjam seekiram|aama late ah vaanga|aama thiruppi eduthukonga
    aama kaalaila|seri viyazhan|aama innaiku|seri madhiyam
    """

TAMIL = """
    ஆமா அம்மா வீட்டுக்கு அனுப்புங்க|சரி அக்கா வீட்ல குடுங்க|ஆமா வாட்ச்மேன் கிட்ட குடுங்க
    சரி கடைல குடுங்க|ஆமா நைட் வாங்க|சரி ஞாயித்துக்கிழமை வாங்க|ஆமா அடுத்த வாரம்
    சரி பத்தாம் தேதி|ஆமா வேற நாள்|ஆமா நான் வெளியே இருக்கேன்|ஆமா நான் வீட்ல இல்ல
    சரி ஆபீஸ்ல இருக்கேன்|சரி ஊர்ல இல்ல|ஆமா கெடச்சிடுச்சு|சரி விடுங்க|ஆமா இப்போ அனுப்புங்க
    ஆமா உடனே அனுப்புங்க|ஆமா நான் ஆர்டர் பண்ணல|சரி முயற்சி பண்றேன்|ஆமா ரெண்டு நாள் கழிச்சு
    ஆமா புது அட்ரஸுக்கு அனுப்புங்க|ஆமா தம்பி வீட்டுக்கு|சரி கொஞ்சம் சீக்கிரம்|ஆமா லேட்டா வாங்க
    ஆமா திருப்பி எடுத்துக்கோங்க|ஆமா காலையில|சரி வியாழக்கிழமை|ஆமா இன்னைக்கு|சரி மதியம்
    ஆமா முடிஞ்சா அனுப்புங்க|ஆமா யாராவது இருந்தா|சரி நாளைக்கு வேண்டாம்|ஆமா நாளைக்கு முடியாது
    """


class Model(NoProvider):
    """An LLM with a fixed opinion."""

    def __init__(self, answer: LlmAnswer = A_YES) -> None:
        self.answer = answer
        self.calls = 0

    async def extract(
        self, masked_text: str, question: str, language: Language, ledger: LlmLedger
    ) -> Understanding:
        self.calls += 1
        return to_understanding(self.answer, NOW.date())


async def decided(
    text: str,
    model: NoProvider | None = None,
    question: tuple[TemplateRef, ...] = ASKED,
    pending: WriteIntent = BOOKING,
) -> Decision:
    context = MessageContext(
        KnownValues(None, None, ()), Language.EN, False, question=question, today=NOW.date()
    )
    # No provider here writes to the ledger.
    understood = await understand(text, context, model or NoProvider(), None)  # type: ignore[arg-type]
    state = ConversationState(
        Lifecycle.AWAITING_CONFIRMATION,
        Reason.NOT_REACHABLE,
        Language.EN,
        pending=Pending((pending,)),
    )
    return decide(state, understood, DecisionContext(NOW, "Mumbai"))


async def written(
    text: str,
    model: NoProvider | None = None,
    question: tuple[TemplateRef, ...] = ASKED,
    pending: WriteIntent = BOOKING,
) -> tuple[WriteIntent, ...]:
    return (await decided(text, model, question, pending)).writes


def phrases(*tables: str) -> list[str]:
    lines = "|".join(line.strip() for table in tables for line in table.strip().splitlines())
    return lines.split("|")


@pytest.mark.parametrize("text", phrases(ENGLISH, HINGLISH, HINDI, ROMAN_TAMIL, TAMIL))
async def test_our_rules_alone_never_book_it(text: str) -> None:
    assert BOOKING not in await written(text)


# Every word in these looks friendly alone. Together they ask for something else.
@pytest.mark.parametrize(
    "text",
    [
        "haan mera paisa bhejo",
        "haan mere paise bhej do",
        "ok send my money",
        "yes my order only half came",
        "haan main ghar pe rahunga to bhej do",
        "main ghar pe hu to bhej do",
        "ghar pe rahunga tab bhej do",
        "yes i am home only on sunday",
        "yes book my other order",
        "ok book a cab",
        "haan mera order wahi hai kya",
        "yes send my order to my office",
        "haan sab bol raha hu sunte nahi",
        "ok i proceed to complain",
        "yes only me home no one else",
        "yes, home alone, scared",
        "haan ghar pe hi raha hu kal, koi nahi aaya",
        "same to you",
        "same order same problem",
        "haan mera hi order hai par nahi chahiye",
        "हाँ मेरे पैसे भेज दो",
        "हाँ मैं घर पर रहूँगा तो भेज दो",
        "हाँ ऑर्डर मेरा है पर नहीं चाहिए",
        "हाँ घर पर ही था, कोई नहीं आया",
        "என் காசு அனுப்புங்க",
        "ஆமா என் பணம் குடுங்க",
        "ஆமா வீட்ல தான் இருந்தேன், யாரும் வரல",
        "வீட்ல இருப்பேனா தெரியல, அனுப்புங்க",
        "aama en kaasu kudunga",
        "veetla irundha anupunga",
    ],
)
async def test_friendly_words_can_add_up_to_something_else(text: str) -> None:
    assert BOOKING not in await written(text)


@pytest.mark.parametrize(
    "text",
    [
        "yes please book it, thanks a lot",
        "no issues, book it",
        "ok sir please send it",
        "sure, tomorrow evening is fine",
        "haan ji theek hai bhai bhej do",
        "koi dikkat nahi, bhej do",
        "haan kyu nahi",
        "badhiya, kal shaam final",
        "जी हाँ, भेज दीजिए",
        "कोई दिक्कत नहीं, कर दीजिए",
        "seri anna anupunga",
        "prachana illa, vaanga",
        "சரி, அனுப்புங்க",
        "பிரச்சனை இல்ல, வாங்க",
    ],
)
async def test_a_plain_yes_needs_no_llm(text: str) -> None:
    model = Model()
    assert await written(text, model) == (BOOKING,)
    assert model.calls == 0


LIKELY = "yes please, Ramu will collect it"


async def test_unknown_words_beside_a_yes_need_the_llm_too() -> None:
    assert await written(LIKELY) == ()
    assert await written(LIKELY, Model()) == (BOOKING,)


@pytest.mark.parametrize(
    "change",
    [
        {"intents": [Intent.UNKNOWN]},
        {"intents": [Intent.CONFIRM, Intent.HUMAN]},
        {"intents": [Intent.CONFIRM, Intent.ADDRESS]},
        {"needs_clarification": True},
        {"only_about_the_past": True},
        {"day": DayWord.TODAY},
        {"slot": Slot.MORNING},
    ],
)
async def test_the_llm_can_take_a_yes_away(change: dict[str, object]) -> None:
    model = Model(A_YES.model_copy(update=change))
    assert await written(LIKELY, model) == ()
    assert model.calls == 1


@pytest.mark.parametrize("intent", [Intent.UNKNOWN, Intent.DENY, Intent.OFF_TOPIC])
@pytest.mark.parametrize(
    "text",
    [LIKELY, "yes tomorrow evening, Ramu will collect it", "haan bhej do, Ramu le lega"],
)
async def test_after_a_yes_is_taken_away_we_still_answer(text: str, intent: Intent) -> None:
    decision = await decided(text, Model(A_YES.model_copy(update={"intents": [intent]})))
    assert BOOKING not in decision.writes
    assert decision.replies


@pytest.mark.parametrize("text", ["Ramu will collect it", "haan rehne do", "yes if Ramu is there"])
async def test_the_llm_alone_never_books(text: str) -> None:
    assert await written(text, Model()) == ()


@pytest.mark.parametrize(
    ("change", "books"),
    [
        ({"day": DayWord.TOMORROW, "slot": Slot.EVENING}, True),
        ({"day": DayWord.WEDNESDAY, "slot": Slot.EVENING}, True),
        ({"date": "01-06"}, True),
        ({"day": DayWord.THURSDAY, "slot": Slot.EVENING}, False),
        ({"day": DayWord.SUNDAY}, False),
        # Nobody typed a date here, so the pipeline has dropped this one already.
        ({"date": "01-07"}, True),
        ({"day": DayWord.WEDNESDAY, "slot": Slot.MORNING}, False),
    ],
)
async def test_the_llm_may_repeat_only_the_time_that_we_showed(
    change: dict[str, object], books: bool
) -> None:
    model = Model(A_YES.model_copy(update=change))
    assert await written(LIKELY, model) == ((BOOKING,) if books else ())


async def test_another_time_is_never_booked_as_the_shown_one() -> None:
    assert BOOKING not in await written("haan ji, shanivar wala din rakhiye", Model())
    assert BOOKING not in await written("yes please, Ramu will be there in the morning", Model())


@pytest.mark.parametrize(
    "text", ["yes but", "haan lekin", "yes tomorrow evening but", "yes at night", "yes, 11 am"]
)
async def test_an_open_but_or_another_time_is_asked_again(text: str) -> None:
    assert await written(text, Model()) == ()


@pytest.mark.parametrize("text", ["yes, 6 pm", "haan 6 baje", "ஆமா 7 மணிக்கு"])
async def test_an_hour_in_the_shown_evening_books_it_and_promises_no_hour(text: str) -> None:
    decision = await decided(text, Model(), ASKED, BOOKING)
    assert decision.writes == (BOOKING,)
    assert TemplateRef("no_exact_hour") in decision.on_settled


async def test_send_it_does_not_agree_to_a_return() -> None:
    back = WriteIntent(WriteOp.RTO, {"reason": "customer_refused"})
    for text in ("bhej do", "haan bhej do, Ramu le lega", "ok anupunga"):
        assert await written(text, Model(), ASKED_TO_RETURN, back) == ()


@pytest.mark.parametrize(
    "text",
    [
        "ok book it, and then don't message me again",
        "haan bhej do, phir message mat karna",
        "haan kal shaam theek hai par message mat karna",
        "theek hai par ab aur message nahi chahiye",
        "haan bhej do, mera number list se nikal do",
        "ठीक है, बस और मैसेज नहीं चाहिए",
        "சரி அனுப்புங்க, இனிமே மெசேஜ் வேண்டாம்",
        "seri anupunga apram message pannadhinga",
    ],
)
async def test_a_yes_and_a_stop_book_first_and_then_stop(text: str) -> None:
    assert await written(text) == (BOOKING, STOP)


def test_nothing_changes_while_no_question_is_open() -> None:
    read = understand_by_rules("koi dikkat nahi, bhej do", expecting_address=False)
    assert Intent.CONFIRM not in read.intents
    assert agreement("koi dikkat nahi, bhej do", replace(read)) is Agreement.PLAIN
