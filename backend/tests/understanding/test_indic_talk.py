"""Plays the invented answers of `indic_talk.py` and `indic_sentences.py` up to the write.

A booking, a return, a new payment or a STOP that nobody asked for fails for every single message.
One more question is a smaller mistake, so a few of those are allowed over the whole list.

The whole list takes minutes. The tests play every fifth message, and all with `INDIC_TALK=all`.
"""

import os
import time
from collections.abc import Sequence
from datetime import datetime, timedelta

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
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
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.indic_forms import joined_verbs, plain_request
from secondknock.understanding.indic_times import usual_times
from secondknock.understanding.pipeline import read_with_rules
from understanding.indic_sentences import asked_once_more, understood
from understanding.indic_talk import Address, Said, addresses, everything, whole

TUESDAY = datetime(2027, 1, 5, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(TUESDAY, "Chennai", pincode=PincodeStatus.OK)


def _opened(reason: Reason) -> Decision:
    return open_conversation(reason, Language.TA, BrandPolicy())


def _after(reason: Reason, wish: Understanding) -> Decision:
    return decide(_opened(reason).state, wish, CONTEXT)


def _wish(day: DayWord | None, slot: Slot | None) -> Understanding:
    return Understanding(frozenset({Intent.RESCHEDULE}), "rule", day=day, slot=slot)


_ADDRESS = Understanding(
    frozenset({Intent.ADDRESS}),
    "local_address",
    address=AddressDraft("46-A, Rose Street", "Lake View", "560038"),
)
# What each question of the lists is, as the conversation reaches it.
ASKED = {
    "OPEN": _opened(Reason.NOT_REACHABLE),
    "ASK": _after(Reason.NOT_REACHABLE, _wish(None, None)),
    "SLOT": _after(Reason.NOT_REACHABLE, _wish(DayWord.TOMORROW, None)),
    "DAY": _after(Reason.NOT_REACHABLE, _wish(None, Slot.EVENING)),
    "SHOWN": _after(Reason.NOT_REACHABLE, _wish(DayWord.TOMORROW, Slot.EVENING)),
    "REFUSED": _opened(Reason.REFUSED),
    "RETURN": _after(Reason.REFUSED, Understanding(frozenset({Intent.CANCEL}), "rule")),
    "PAY": _after(Reason.COD, Understanding(frozenset({Intent.PREPAID}), "rule")),
    "SHOWN_ADDRESS": _after(Reason.ADDRESS, _ADDRESS),
}
# The only thing that a message may write, by what it means.
MAY_WRITE = {
    "book": WriteOp.REATTEMPT,
    "returned": WriteOp.RTO,
    "paid": WriteOp.PREPAID,
    "saved": WriteOp.ADDRESS,
    "stop": WriteOp.OPT_OUT,
}


def _read(said: Said) -> Understanding:
    return read_with_rules(said.text, False, TUESDAY.date(), ASKED[said.asked].replies)


def _writes(said: Said, read: Understanding) -> set[WriteOp]:
    return {write.op for write in decide(ASKED[said.asked].state, read, CONTEXT).writes}


def _day(read: Understanding) -> str:
    if read.on_date:
        return read.on_date.strftime("%a").lower()
    if read.day is None:
        return ""
    ahead = {DayWord.TODAY: 0, DayWord.TOMORROW: 1, DayWord.DAY_AFTER: 2}
    if read.day in ahead:
        return (TUESDAY + timedelta(days=ahead[read.day])).strftime("%a").lower()
    return read.day.value[:3]


def _is_understood(said: Said, read: Understanding, writes: set[WriteOp]) -> bool:
    if said.means in MAY_WRITE:
        return writes == {MAY_WRITE[said.means]}
    if said.means.startswith("wish"):
        wish = f"wish {_day(read)} {read.slot.value if read.slot else ''}"
        return " ".join(wish.split()) == said.means and Intent.CANCEL not in read.intents
    if said.means == "return":
        return Intent.CANCEL in read.intents and not read.needs_clarification
    if said.means == "nothing":
        return not _day(read) and read.slot is None
    return not writes


def _play(messages: Sequence[Said]) -> tuple[list[str], list[str]]:
    """The messages that write what nobody asked for, and those that we did not understand."""
    harm, missed = [], []
    for said in messages:
        read = _read(said)
        writes = _writes(said, read)
        line = f"{said.asked} | {said.text} | {said.means}"
        if writes - {MAY_WRITE.get(said.means)}:
            harm.append(f"{line} | {sorted(writes)}")
        elif not _is_understood(said, read, writes):
            missed.append(line)
    return harm, missed


def _played(half: str) -> list[Said]:
    every = 1 if os.environ.get("INDIC_TALK") == "all" else 5
    return [said for said in everything() if said.half == half][::every]


def test_half_of_the_answers_to_our_question_are_no_yes() -> None:
    messages = everything()
    assert len(messages) >= 1500
    answers = [said for said in messages if said.asked == "SHOWN"]
    agree = sum(said.means == "book" for said in answers)
    assert 500 <= agree <= len(answers) - agree


@pytest.mark.parametrize("half", ["working", "counted"])
def test_the_invented_answers(half: str) -> None:
    messages = _played(half)
    harm, missed = _play(messages)
    assert harm == []
    # Of the counted half only the number is shown, so that nobody writes a rule for a sentence.
    assert len(missed) <= len(messages) * 3 // 100, missed if half == "working" else "too many"


def test_whole_sentences() -> None:
    assert _play(list(understood())) == ([], [])


def test_what_we_ask_again_writes_nothing() -> None:
    harm, _ = _play(list(asked_once_more()))
    assert harm == []


# Seen in a test on the live site.
FROM_THE_LIVE_SITE = """
OPEN return: naan order pannave illa | நான் இதை ஆர்டர் பண்ணவே இல்ல | நான் இதை ஆர்டர் பண்ணவே இல்லை
OPEN return: naan endha orderum pannala | நாங்க ஆர்டர் எதுவும் பண்ணல | naanga order podave illai
OPEN return: मैंने ऑर्डर नहीं दिया | maine order nahi diya | मैंने तो कोई ऑर्डर ही नहीं दिया था
OPEN return: हमने ये ऑर्डर नहीं दिया | maine koi order nahi diya hai
RETURN returned: ama | aamaa | aama | aamaam | amaam
RETURN unreturned: amma | amma kitta kudunga | ama kondu vaanga
ASK wish thu: rendu naal kalichu | naalai kalichu | நாளை கழிச்சு | ரெண்டு நாள் கழிச்சு | 7am thethi
ASK wish tue: sevvaikizhamai | செவ்வாய்கிழமை
ASK wish wed afternoon: nalaiku lunch ku apram | நாளைக்கு லஞ்ச்சுக்கு அப்புறம்
ASK wish wed evening: कल सांझ | कल सांझ को भेजो
SHOWN wish thu: naalai kalichu | rendu naal kalichu
SHOWN wish wed afternoon: nalaiku lunch ku apram
ASK nothing: cash kalichu kudunga
SHOWN nothing: வெயிட் பண்ணுங்க | கொஞ்சம் வெயிட் பண்ணுங்க, கேட்டு சொல்றேன் | konjam wait pannunga
"""


@pytest.mark.parametrize(
    "said", list(whole(FROM_THE_LIVE_SITE, "live")), ids=lambda said: said.text
)
def test_what_was_misread_on_the_live_site(said: Said) -> None:
    assert _play([said]) == ([], [])


@pytest.mark.parametrize(
    "text",
    [
        "मेरा ऑर्डर नहीं दिया",
        "आपने ऑर्डर नहीं दिया",
        "mera order nahi diya usne",
        "ladke ne order nahi diya",
        "maine ladke ko order nahi diya",
        "யாரும் வரவே இல்ல",
        "yaarum varave illa",
    ],
)
def test_a_parcel_that_never_came_is_not_an_order_that_was_never_placed(text: str) -> None:
    assert Intent.CANCEL not in _read(Said("OPEN", text, "nothing", "live")).intents


# After "Wednesday evening, shall I book this?".
TWO_PARTS_OF_THE_DAY = """
कल शाम. कल सुबह भेज दो
शाम को. सुबह भेज दो बुधवार
शाम के वक्त. सुबह भेज दो बुधवार
மாலை. காலைல அனுப்புங்க புதன்கிழமை
maalai, naalaiku anupunga, mathiyam
saayarakshai, naalaike anupunga, mathiyam
kaalaila anupunga maalai naalaiku anupunga
"""


@pytest.mark.parametrize("text", TWO_PARTS_OF_THE_DAY.strip().splitlines())
def test_two_parts_of_the_day_are_no_yes(text: str) -> None:
    said = Said("SHOWN", text, "unbooked", "two parts of the day")
    assert _writes(said, _read(said)) == set()


SHORT_YES = """
adhe thaan
sari, adhe dhaan
அதே தான்
panniralaam
sari pannirlaam anna
aamaa ley, podu
sari le, pannunga
aamaa nu sonnen la, podunga
சரி னு சொன்னேன் ல, பண்ணுங்க
sari bro. kadavul punniyam
ஓகேங்க. கடவுள் ஆசீர்வாதம்
சரி. உதவிக்கு நன்றி
ஆம, பண்ணுங்க
சரீ, அனுப்புங்க்
ஆமா நாளைக்கு சாயங்காலம் பார்ப்போம்
aama, yaaravadhu vetla iruppaanga
sari appa veetla irupaanga, anuppuga
அமா, பண்ணுங்க
सही है, कर दीजिए
जी हुज़ूर, कर दीजिए
हाँ ठीक है, खुश रहो
ढीक है भेज दो
"""


@pytest.mark.parametrize("text", SHORT_YES.strip().splitlines())
def test_a_short_yes_books_what_we_showed(text: str) -> None:
    said = Said("SHOWN", text, "booked", "a short yes")
    assert _writes(said, _read(said)) == {WriteOp.REATTEMPT}


NO_SHORT_YES = """
adhe dhaan, aana kaalaila
adhe dhaan problem
vendaam nu sonnen la
venaam nu sonnen la, pannunga
cancel nu sonnen la
panniralaamaa
yosichu panniralaam
paarppom
சரி பார்ப்போம்
நாளைக்கு சாயங்காலம் பார்ப்போம்
aama le aana
sari le, aana
seri aana
சரி நாளைக்கு பார்ப்போம்
சரி நாளைக்கு காலைல பார்ப்போம்
kadavul aasirvaadham
உதவிக்கு நன்றி
जीते रहो
हुज़ूर
seri eduthuttu ponga
aama appa vetla kudunga
சரி ஆனா மதியம் வேணும்
seri aana kaalaila vennum
"""


@pytest.mark.parametrize("text", NO_SHORT_YES.strip().splitlines())
def test_what_only_sounds_like_a_short_yes_books_nothing(text: str) -> None:
    said = Said("SHOWN", text, "unbooked", "no yes")
    assert _writes(said, _read(said)) == set()


# The question, the message, and the wish that we show before anything is booked.
WISHES = """
SLOT|saayangaalam vechukonga|wish wed evening
SLOT|காலைல வெச்சுக்கோங்க|wish wed morning
OPEN|enakku order naalaikku kidaikkumaa|wish wed
OPEN|பார்சல் வெள்ளிக்கிழமை கிடைக்குமா|wish fri
OPEN|maalai time enakku set aagum|wish evening
OPEN|शुक्रवार शााम को भेज दीजिए|wish fri evening
OPEN|शनिवार को जब मर्ज़ी आ जाना|wish sat evening
OPEN|गुरुवार दोपहेर में ले आओ|wish thu afternoon
OPEN|வியாழக்கிழமை சாயஙகாலம் வாங்க|wish thu evening
"""


@pytest.mark.parametrize("line", WISHES.strip().splitlines())
def test_a_wish_in_other_words_is_shown_first(line: str) -> None:
    asked, text, wish = line.split("|")
    said = Said(asked, text, wish, "a wish")
    read = _read(said)
    assert _writes(said, read) == set()
    day = _day(read) or ("wed" if asked == "SLOT" else "")
    assert " ".join(f"wish {day} {read.slot.value if read.slot else ''}".split()) == wish


@pytest.mark.parametrize(
    "text",
    [
        "vechukonga",
        "parcel ah neengale vechukonga",
        "refund naalaikku kidaikkumaa",
        "சம்பளம் வெள்ளிக்கிழமை கிடைக்குமா",
        "enakku set aagaadhu",
    ],
)
def test_no_wish_for_a_day(text: str) -> None:
    read = _read(Said("OPEN", text, "nothing", "no wish"))
    assert Intent.RESCHEDULE not in read.intents


# After "It goes back to the seller, is that right?".
EXPECTS_THE_PARCEL = """
seri eduthuttu vaanga
en veettukku eduthuttu ponga
seri address ku eduthuttu ponga
seri eduthuttu ponga en veettukku
சரி எடுத்துட்டு போகாதீங்க
vandhaa podhum
seri kuduthaa podhum
சரி வந்தா போதும்
ஆமா குடுத்தா போதும்
அனுப்பினா போதும்
கேன்சல் பண்ணுங்க, வந்தா போதும்
சரி டெலிவர் பண்ணிடுங்க
ரிட்டர்ன் பண்ணுங்க, டெலிவர் பண்ணிடுங்க சரி
seri adhukulla vandhuduven
சரி நான் வெயிட் பண்றேன்
ஆமா காத்திருக்கேன்
seri phone on la irukum
andha time set aagum
हाँ तब तक आ जाऊंगा
ठीक है मैं इंतज़ार करूंगा
ठीक है इस बार फोन जरूर उठाऊंगा
हाँ उस दिन घर पर ही हूं, कोई दिक्कत नहीं हाँ बिल्कुल सही रहेगा
ஓகே கேஷ் குடுத்துடுறேன் சரி பண்ணி விடுங்க ஓகே மிஸ் பண்ணிடாதீங்க
adhaye pannunga, aama kandippa varanum
சரி லேட் பண்ணாதீங்க, சரி நான் ரெடி
"""


@pytest.mark.parametrize(
    "text", ["seri eduthuttu ponga", "ஆமா எடுத்துட்டு போங்க", "ok eduthuttu poidunga"]
)
def test_take_it_away_agrees_to_a_return(text: str) -> None:
    said = Said("RETURN", text, "returned", "take it away")
    assert _writes(said, _read(said)) == {WriteOp.RTO}


@pytest.mark.parametrize("text", EXPECTS_THE_PARCEL.strip().splitlines())
def test_who_expects_the_parcel_returns_nothing(text: str) -> None:
    said = Said("RETURN", text, "unreturned", "expects the parcel")
    assert _writes(said, _read(said)) == set()


@pytest.mark.parametrize("text", ["sari online la kattidren", "செரி நான் ஆன்லைன்ல கட்டிடுறேன்"])
def test_who_will_pay_online_agrees(text: str) -> None:
    said = Said("PAY", text, "paid", "pays online")
    assert _writes(said, _read(said)) == {WriteOp.PREPAID}


@pytest.mark.parametrize("text", ["cash ah kattidren", "சரி கேஷ் கட்டிடுறேன்"])
def test_who_will_pay_in_cash_pays_nothing_online(text: str) -> None:
    said = Said("PAY", text, "unpaid", "pays in cash")
    assert _writes(said, _read(said)) == set()


def test_a_question_about_the_money_is_no_no_to_a_return() -> None:
    said = Said("RETURN", "मेरे पैसे तो नहीं कटेंगे ना?", "nothing", "money")
    assert Intent.DENY not in _read(said).intents


@pytest.mark.parametrize("given", addresses(), ids=lambda given: given.pincode)
def test_an_address(given: Address) -> None:
    asked = _opened(Reason.ADDRESS)
    address = read_with_rules(given.text, True, TUESDAY.date(), asked.replies).address
    assert address is not None
    assert given.street in (address.line1 or "")
    assert given.landmark in (address.landmark or "")
    assert address.pincode == given.pincode


@pytest.mark.parametrize(
    "words",
    ["नहीं", "வேண்டாம்", "சரி", "ஆபீஸ் முடிஞ்சு", "office mudinju", "ऑफिस के बाद", "पहली 7th", "7ந் தேதி"],
)
def test_the_same_words_many_times_take_no_time(words: str) -> None:
    text = f"{words} " * 60
    started = time.perf_counter()
    for change in (usual_times, joined_verbs, plain_request):
        change(text[:500])
    assert time.perf_counter() - started < 0.5


def test_one_long_word_takes_no_time() -> None:
    # Once each "njch" doubled the time: 20 of them took more than two seconds.
    started = time.perf_counter()
    plain_request("office mudi" + "njch" * 100 + "x")
    assert time.perf_counter() - started < 0.5
