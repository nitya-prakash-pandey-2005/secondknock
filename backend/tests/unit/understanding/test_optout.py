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


@pytest.mark.parametrize(
    "text",
    [
        # The second word is an echo of the first, as in "chai wai".
        "ye message wessage band karo",
        "msg wsg mat bhejo",
        "kal subah de dena aur ye call wall band karo",
        "mujhe nahi chahiye koi message",
        "मुझे नहीं चाहिए कोई मैसेज",
    ],
)
def test_an_echo_and_a_koi_do_not_hide_the_request(text: str) -> None:
    assert is_opt_out(text)


@pytest.mark.parametrize(
    "text",
    [
        "mujhe nahi chahiye koi parcel",
        "koi message nahi aaya mujhe",
        "nahi chahiye koi call karke bolo",
    ],
)
def test_a_koi_beside_something_else_is_no_request(text: str) -> None:
    assert not is_opt_out(text)


@pytest.mark.parametrize(
    "text",
    [
        "mujhe list se hatao",
        "bhej do bhai, or mujhe apni list se hata do",
        "मुझे अपनी सूची से हटा दीजिए",
        "இதோட மெசேஜ் நிறுத்திடுங்க",
    ],
)
def test_off_the_list_without_a_number(text: str) -> None:
    assert is_opt_out(text)


@pytest.mark.parametrize("text", ["ye item list se hatao", "list bhej do", "address hatao"])
def test_something_else_off_a_list_is_no_request(text: str) -> None:
    assert not is_opt_out(text)
