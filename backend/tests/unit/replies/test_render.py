import pytest

from secondknock.contracts import Language, TemplateRef
from secondknock.replies.render import RenderError, render, render_message

BOOKING = {"date": "2026-12-26", "slot": "evening"}


@pytest.mark.parametrize(
    ("language", "date", "slot"),
    [
        (Language.EN, "Saturday, 26 December", "evening"),
        (Language.HINGLISH, "Saturday, 26 December", "shaam"),
        (Language.HI, "शनिवार, 26 दिसंबर", "शाम"),
        (Language.TA, "டிசம்பர் 26, சனிக்கிழமை", "மாலை"),
    ],
)
def test_a_date_is_shown_with_its_weekday_and_the_slot_in_words(
    language: Language, date: str, slot: str
) -> None:
    text = render(TemplateRef("detail_reattempt", BOOKING), language)
    assert date in text
    assert slot in text
    assert "2026-12-26" not in text


def test_an_unknown_reply_is_an_error() -> None:
    with pytest.raises(RenderError, match="no reply named"):
        render(TemplateRef("no_such_reply"), Language.EN)


@pytest.mark.parametrize(
    "params",
    [
        {"date": "2026-12-26"},
        {**BOOKING, "city": "Pune"},
        {"date": "2026-12-26", "slot": " "},
        {"date": "26 December", "slot": "evening"},
        {"date": "2026-12-26", "slot": "night"},
    ],
    ids=["missing", "extra", "empty", "bad date", "bad slot"],
)
def test_wrong_parameters_are_an_error(params: dict[str, str]) -> None:
    with pytest.raises(RenderError):
        render(TemplateRef("detail_reattempt", params), Language.EN)


def test_an_error_does_not_repeat_what_the_customer_wrote() -> None:
    secret = "221B Example Street"
    with pytest.raises(RenderError) as error:
        render(TemplateRef("detail_address", {"address": secret, "extra": secret}), Language.EN)
    assert secret not in str(error.value)


def test_braces_in_an_address_are_plain_text() -> None:
    text = render(TemplateRef("detail_address", {"address": "Flat {slot} {0}"}), Language.EN)
    assert "Flat {slot} {0}" in text


def test_the_replies_of_one_decision_become_one_message() -> None:
    refs = [TemplateRef("detail_reattempt", BOOKING), TemplateRef("confirm")]
    assert render_message(refs, Language.EN) == (
        "Delivery: Saturday, 26 December, evening.\nIs this correct? Please reply Yes."
    )
