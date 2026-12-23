import pytest

from secondknock.understanding.optout import is_opt_out


@pytest.mark.parametrize(
    "text",
    [
        "STOP",
        "stop.",
        "S T O P",
        "S.T.O.P",
        "ＳＴＯＰ",
        "stoppp!!",
        "please stop",
        "Yes, correct. STOP",
        "Tomorrow evening. STOP",
        "stop bhejna band karo",
        "message band karo",
        "message mat karo",
        "stop messaging me",
        "please don't text me again",
        "stop sending me messages",
        "unsubscribe",
        "remove my number",
        "रोकें",
        "मैसेज मत भेजो",
        "मैसेज बंद करो",
        "நிறுத்து",
        "நிறுத்துங்கள்",
        "மெசேஜ் அனுப்பாதீர்கள்",
        "message anuppadheenga",
        "niruthunga",
    ],
)
def test_asks_to_stop_messages(text: str) -> None:
    assert is_opt_out(text)


@pytest.mark.parametrize(
    "text",
    [
        "stop wasting my time",
        "bus stop ke paas",
        "near the bus stop",
        "bus stop",
        "Tomorrow evening near bus stop",
        "बस स्टॉप के पास",
        "பஸ் நிறுத்தம் அருகில்",
        "don't stop",
        "stop sending the parcel back",
        "message nahi aaya",
        "I did not get any message",
        "phone band tha",
        "don't message before 10",
        "cancel karo",
        "delivery roko mat",
        "ok",
        "",
    ],
)
def test_does_not_ask_to_stop_messages(text: str) -> None:
    assert not is_opt_out(text)
