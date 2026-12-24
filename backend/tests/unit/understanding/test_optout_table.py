"""STOP is permanent. A missed one breaks the law, and a wrong one loses a customer."""

import pytest

from secondknock.understanding.optout import is_opt_out

STOP = [
    # English
    "stop it",
    "Stop now",
    "just stop please",
    "STOP STOP STOP",
    "ok stop",
    "I said stop",
    "I already told you to stop",
    "how many times do I have to say stop",
    "can you please stop",
    "I want you to stop",
    "no more messages",
    "No more messages please",
    "no further messages",
    "please, no more texts from you",
    "I want no more messages",
    "no messages please",
    "never message me again",
    "never text me again",
    "never contact me again",
    "please never send me messages again",
    "never call me again",
    "don't message me",
    "do not message me",
    "please do not contact me anymore",
    "don't send me any more messages",
    "I don't want these messages",
    "I don't want any more messages from you",
    "I do not want to receive messages",
    "no need to message me",
    "stop messaging",
    "stop texting me",
    "stop sending these messages",
    "stop all messages",
    "stop the delivery updates",
    "stop spamming me",
    "stop whatsapp messages",
    "stop disturbing me",
    "opt out",
    "opt me out",
    "take me off your list",
    "block my number",
    "block me",
    # Hinglish
    "band karo",
    "yeh band karo",
    "message karna band karo",
    "message bhejna band karo",
    "mujhe message mat karo",
    "mujhe message mat bhejna",
    "message na bhejo",
    "message nahi chahiye",
    "mujhe aapke message nahi chahiye",
    "nahi chahiye aapke messages",
    "ab message mat karna",
    "dobara message mat karna",
    "maine bola stop",
    "maine kaha band karo",
    "call karna band karo",
    "is number pe message mat karo",
    # Hindi
    "मुझे मैसेज मत करो",
    "मैसेज करना बंद करो",
    "मैसेज नहीं चाहिए",
    "दोबारा मैसेज मत करना",
    "मैंने कहा बंद करो",
    "यह बंद करो",
    # Tamil
    "மெசேஜ் வேண்டாம்",
    "இனி மெசேஜ் அனுப்ப வேண்டாம்",
    "மெசேஜ் பண்ணாதீங்க",
    "செய்தி அனுப்புவதை நிறுத்துங்கள்",
    "enakku message venam",
    "message anuppa vendam",
    "inime message pannadheenga",
]

NOT_STOP = [
    # stop somebody or something else
    "you can stop trying, I will collect it",
    "you can stop, I will pick it up",
    "stop trying to deliver it",
    "stop the delivery",
    "stop sending it",
    "stop the driver from calling my wife",
    "tell the driver to stop near the gate",
    "please stop at my gate",
    "he should stop here",
    "stop near the temple",
    "next to the last stop",
    "the driver did not stop",
    "he said stop",
    "don't stop the delivery",
    "please don't stop",
    "delivery roko mat",
    "roko mat",
    "parcel bhejna band karo",
    "phone band karna pada",
    "mera phone band hai",
    "TV band karo",
    "ghar band tha",
    # another number or another person
    "don't message my old number",
    "do not message the old number, use this one",
    "stop messaging my old number",
    "purane number pe message mat karo",
    "don't message my wife",
    "don't call my brother",
    "meri biwi ko message mat karo",
    "driver ko message mat karo",
    # only sometimes
    "don't message me before 10",
    "don't message me at night",
    "don't message me during office hours",
    "stop calling before 9",
    "abhi message mat karo",
    "raat ko message mat karo",
    "never message me at night",
    # a complaint that no message came
    "no message came",
    "I got no messages",
    "I have no messages",
    "no more messages came after that",
    "I never got a message",
    "you never message me",
    "delivery people never call me",
    "I don't get any messages",
    "message nahi mila",
    "koi message nahi aaya",
    "मुझे कोई मैसेज नहीं आया",
    "மெசேஜ் வரல",
    # they want messages
    "don't forget to message me",
    "message me, don't call",
    "message karo na",
    "message kar do please",
    "why don't you message me",
    "I don't want to message you again and again",
    # nothing about messages
    "no more delays please",
    "please stop delivery today",
    "my stop",
    "the stop",
    "near the stop",
    "stop here",
    "stop by",
    "stop at my gate",
    "I don't want it",
    "nahi chahiye",
    "இனி வேண்டாம், திருப்பி அனுப்புங்கள்",
    "never ordered this",
    "cancel mat karna",
    "no",
    "leave it at the bus stop",
]


def test_the_table_is_big_enough() -> None:
    assert len(set(STOP)) >= 60


@pytest.mark.parametrize("text", STOP)
def test_a_request_to_stop_is_never_missed(text: str) -> None:
    assert is_opt_out(text)


@pytest.mark.parametrize("text", STOP)
def test_a_polite_or_angry_customer_means_the_same(text: str) -> None:
    assert is_opt_out(f"Hello. {text.upper()}!!")


@pytest.mark.parametrize("text", NOT_STOP)
def test_nobody_is_blocked_by_mistake(text: str) -> None:
    assert not is_opt_out(text)
