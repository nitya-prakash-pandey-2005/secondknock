"""Ordinary questions, and messages that only look like one."""

import pytest

from secondknock.contracts import Intent, Question, Slot
from secondknock.understanding.questions import find_question
from secondknock.understanding.rules import understand_by_rules

ASKED = {
    Question.WHO: [
        "who is this?",
        "who are you",
        "Who is messaging me?",
        "what is your name?",
        "which company is this",
        "whose parcel",
        "is this a scam?",
        "are you a bot?",
        "are you a human?",
        "what is this about?",
        "kaun ho bhai tum",
        "aap kaun ho",
        "kaun bol raha hai?",
        "आप कौन हैं?",
        "யார் நீங்கள்?",
        "neenga yaaru",
        "who is this parcel from?",
        "who sent this",
        "where is it from",
        "which brand is this",
        "which seller sent it?",
        "company name?",
        "kis company ka parcel hai",
        "kaunse brand ka hai",
        "kisne bheja hai",
        "kahan se aaya hai yeh parcel",
        "kiska parcel hai",
        "किसने भेजा है",
        "कहाँ से आया है",
        "yaaru anuppinanga",
        "enga irundhu vandhuchu",
        "எங்கிருந்து வந்துச்சு",
        "யார் அனுப்பினாங்க",
    ],
    Question.CONTENTS: [
        "what is in the parcel?",
        "what's inside the package",
        "what did I order?",
        "which order is this?",
        "parcel mein kya hai",
        "isme kya hai?",
        "kaunsa parcel hai",
        "पार्सल में क्या है?",
        "பார்சலில் என்ன இருக்கு?",
        "parcel la enna irukku",
    ],
    Question.AMOUNT: [
        "how much do I have to pay?",
        "how much",
        "what is the amount?",
        "how much cash should I keep ready",
        "kitna dena hai?",
        "kitne paise dene hain",
        "amount kya hai",
        "do I need to pay anything?",
        "is it cash on delivery?",
        "कितने पैसे देने हैं?",
        "எவ்வளவு கொடுக்கணும்?",
        "evlo panam",
    ],
    Question.STATUS: [
        "is it confirmed?",
        "is my delivery booked?",
        "booking confirm hai kya",
        "when will it come?",
        "when are you coming",
        "did you book it?",
        "has it been booked?",
        "when is my parcel coming",
        "where is my parcel?",
        "how long will it take",
        "status?",
        "kab aayega",
        "parcel kab aayega",
        "mera order kahan hai?",
        "kitne din lagenge",
        "पार्सल कब आएगा?",
        "எப்போது வரும்?",
        "eppo varum",
        "பார்சல் எங்கே?",
    ],
    Question.EXACT_TIME: [
        "what time exactly?",
        "what time will he come?",
        "at what time",
        "exact time batao",
        "time kya hoga",
        "kitne baje aayega?",
        "kis time aaoge",
        "कितने बजे आएगा?",
        "எத்தனை மணிக்கு வரும்?",
    ],
    Question.CALL: [
        "driver ka number do",
        "tell me the driver's phone number",
        "delivery boy ka number do",
        "ड्राइवर का नंबर दो",
        "will he call me?",
        "will someone call me before coming",
        "can you call before you come?",
        "please call me before coming",
        "driver call karega kya",
        "aane se pehle call karna",
        "please call when you reach",
        "call karke aana",
        "क्या वह कॉल करेगा?",
        "கால் பண்ணுவாங்களா?",
    ],
    Question.THANKS: [
        "thank you",
        "Thanks!",
        "ty",
        "thank u",
        "thank you so much sir",
        "thanks a lot for your help",
        "dhanyavaad",
        "bahut shukriya",
        "धन्यवाद",
        "நன்றி",
        "romba nandri",
    ],
}
PAIRS = [(text, question) for question, texts in ASKED.items() for text in texts]


@pytest.mark.parametrize(("text", "question"), PAIRS)
def test_a_question_is_understood_and_asks_for_nothing(text: str, question: Question) -> None:
    found = understand_by_rules(text, expecting_address=False)
    assert found.question is question
    assert found.intents == {Intent.UNKNOWN}
    assert not found.needs_clarification


@pytest.mark.parametrize(
    "text",
    [
        "",
        "yes",
        "who placed this order? not me",
        "who told you to come",
        "theek hai yaar",
        "the parcel I ordered",
        "what a useless service",
        "what if I am not home",
        "how much discount will you give",
        "how are you",
        "kitni baar bola",
        "5 baje aana",
        "tomorrow any time",
        "call me tomorrow evening",
        "nobody called me",
        "why did nobody call",
        "don't call me before coming",
        "confirm",
        "confirmed",
        "done",
        "when you come bring change",
        "ok thanks",
        "no thanks",
        "thanks for nothing",
        "thank you, come tomorrow",
        "the box looked torn",
        "I will pay cash",
        "book it",
    ],
)
def test_what_is_not_one_of_our_questions(text: str) -> None:
    assert find_question(text) is None


def test_a_question_beside_a_request_keeps_both() -> None:
    found = understand_by_rules("tomorrow evening. how much do I have to pay?", False)
    assert found.question is Question.AMOUNT
    assert found.slot is Slot.EVENING
    assert found.intents == {Intent.RESCHEDULE}


def test_a_question_takes_the_yes_back() -> None:
    found = understand_by_rules("ok. will he call me?", False)
    assert found.question is Question.CALL
    assert Intent.CONFIRM not in found.intents


def test_a_wish_for_a_person_is_not_lost_beside_a_question() -> None:
    found = understand_by_rules("who is this? I want to talk to a human", False)
    assert Intent.HUMAN in found.intents
