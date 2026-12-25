"""Rules that every approved sentence must follow, in all four languages."""

import re

import pytest

from secondknock.contracts import Language, Slot, TemplateRef, Tone
from secondknock.replies.render import catalogue, placeholders, render
from secondknock.safety.promises import find_promises

KEYS = sorted(catalogue(Language.EN).replies)
WARM = sorted(catalogue(Language.EN).warm)
OPENINGS = [key for key in KEYS if key.startswith("open_")]
SAMPLE = {
    "date": "2026-12-26",
    "slot": "evening",
    "address": "12 Example Road, near the park, 560038",
    "pincode": "560038",
    "amount": "1499",
    "brand": "Example Shop",
}
AUTOMATED = {
    Language.EN: "automated",
    Language.HINGLISH: "automated",
    Language.HI: "ऑटोमेटेड",
    Language.TA: "தானியங்கி",
}
SCRIPT = {Language.HI: ("\u0900", "\u097f"), Language.TA: ("\u0b80", "\u0bff")}

every_language = pytest.mark.parametrize("language", list(Language))
every_tone = pytest.mark.parametrize("tone", ["neutral", "warm"])


def show(key: str, language: Language, tone: Tone = "neutral") -> str:
    names = placeholders(catalogue(language).replies[key])
    return render(TemplateRef(key, {name: SAMPLE[name] for name in names}), language, tone)


@every_language
def test_every_language_has_the_same_replies_and_parameters(language: Language) -> None:
    english, other = catalogue(Language.EN).replies, catalogue(language).replies
    assert set(other) == set(english)
    for key, template in english.items():
        assert placeholders(other[key]) == placeholders(template), key


@every_language
def test_the_warm_tone_says_the_same_in_other_words(language: Language) -> None:
    words = catalogue(language)
    assert sorted(words.warm) == WARM
    for key, warm in words.warm.items():
        assert placeholders(warm) == placeholders(words.replies[key]), key
        assert warm != words.replies[key], key
        # The number of days, digits of a pincode: the facts do not change with the tone.
        assert re.findall(r"\d+", warm) == re.findall(r"\d+", words.replies[key]), key
        # A question stays one, and nothing else becomes one.
        assert ("?" in warm) == ("?" in words.replies[key]) or key == "confirm", key


@every_language
def test_the_warm_tone_covers_every_first_message_and_every_result(language: Language) -> None:
    done = {key for key in KEYS if key.startswith("done_")}
    assert {*OPENINGS, *done, "confirm", "reminder"} <= set(catalogue(language).warm)


@every_language
def test_every_language_can_name_all_days_months_and_slots(language: Language) -> None:
    words = catalogue(language)
    assert len(set(words.weekdays)) == 7
    assert len(set(words.months)) == 12
    assert set(words.slots) == {slot.value for slot in Slot}


@every_language
@every_tone
@pytest.mark.parametrize("key", KEYS)
def test_no_reply_makes_a_promise_or_names_the_client(
    key: str, tone: Tone, language: Language
) -> None:
    text = show(key, language, tone)
    assert find_promises(text) == []
    assert "dellivery" not in text.casefold()


@every_language
@every_tone
@pytest.mark.parametrize("key", OPENINGS)
def test_the_first_message_says_it_is_automated_and_how_to_stop(
    key: str, tone: Tone, language: Language
) -> None:
    text = show(key, language, tone)
    assert AUTOMATED[language] in text
    assert "STOP" in text


@pytest.mark.parametrize("language", [Language.HI, Language.TA])
@every_tone
@pytest.mark.parametrize("key", KEYS)
def test_hindi_and_tamil_replies_use_their_own_script(
    key: str, tone: Tone, language: Language
) -> None:
    first, last = SCRIPT[language]
    assert any(first <= letter <= last for letter in show(key, language, tone))


@every_language
@every_tone
def test_an_unconfirmed_request_is_never_called_booked(tone: Tone, language: Language) -> None:
    booked = {
        Language.EN: "booked",
        Language.HINGLISH: "book",
        Language.HI: "बुक",
        Language.TA: "பதிவாகி",
    }
    assert booked[language] in show("done_reattempt", language, tone)
    for key in ("received", "received_before_stop", "courier_unclear", "request_stopped"):
        assert booked[language] not in show(key, language, tone)
