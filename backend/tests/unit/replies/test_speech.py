"""What the voice says: only approved sentences, in pieces that can be recorded beforehand."""

from datetime import date, timedelta

import pytest

from secondknock.contracts import Language, Slot, TemplateRef
from secondknock.replies.render import catalogue, placeholders, render
from secondknock.replies.speech import (
    ABOUT_ADDRESS,
    CallLine,
    every_part,
    has_a_file,
    is_said_in_calls,
    say_line,
    say_reply,
    voice_of,
)

BOOKED = TemplateRef("done_reattempt", {"date": "2026-12-25", "slot": "evening"})


def test_a_sentence_with_a_day_is_said_in_pieces() -> None:
    spoken = say_reply(BOOKED, Language.EN)
    assert spoken.text == "Your delivery is booked for Friday, 25 December, evening."
    assert spoken.parts == (
        "Your delivery is booked for",
        *("Friday", "25", "December", "evening"),
    )
    assert not spoken.is_private


@pytest.mark.parametrize("language", Language)
def test_every_sentence_of_a_call_exists_and_has_no_value(language: Language) -> None:
    for line in CallLine:
        spoken = say_line(line, language)
        assert spoken.parts == (spoken.aloud,)
        assert (spoken.aloud == spoken.text) == (language is not Language.HINGLISH)
        assert spoken.text.strip()
        assert not placeholders(spoken.text)


@pytest.mark.parametrize("language", Language)
def test_every_day_and_every_reply_is_on_the_list(language: Language) -> None:
    known = set(every_part(voice_of(language)))
    for key, template in catalogue(language).replies.items():
        needed = placeholders(template)
        if not has_a_file(key) or not needed <= {"date", "slot"}:
            continue
        for number, slot in enumerate([*Slot] * 130):
            day = (date(2026, 1, 1) + timedelta(days=number)).isoformat()
            values = {"date": day, "slot": slot.value}
            ref = TemplateRef(key, {name: values[name] for name in needed})
            spoken = say_reply(ref, language)
            assert spoken.text == render(ref, language)
            assert spoken.parts
            assert set(spoken.parts) <= known
            if not needed:
                break


def test_hinglish_is_shown_in_latin_letters_and_spoken_from_the_hindi_sentence() -> None:
    shown, hindi = say_reply(BOOKED, Language.HINGLISH), say_reply(BOOKED, Language.HI)
    assert shown.text == render(BOOKED, Language.HINGLISH)
    assert (shown.aloud, shown.voice, shown.parts) == (hindi.text, Language.HI, hindi.parts)


@pytest.mark.parametrize("language", Language)
def test_a_sentence_without_a_file_is_still_said(language: Language) -> None:
    spoken = say_reply(TemplateRef("answer_contents"), language)
    assert is_said_in_calls("answer_contents")
    assert (spoken.parts, spoken.is_private) == ((), False)
    assert spoken.aloud not in every_part(voice_of(language))


@pytest.mark.parametrize("language", Language)
def test_nothing_personal_can_become_a_file(language: Language) -> None:
    amount = TemplateRef("answer_amount", {"amount": "1499"})
    address = TemplateRef("detail_address", {"address": "Flat 1, Example Heights"})
    for ref in (amount, address):
        spoken = say_reply(ref, language)
        assert (spoken.parts, spoken.is_private) == ((), True)
    for part in every_part(language):
        assert "{" not in part
        assert part == part.strip()


@pytest.mark.parametrize("language", Language)
def test_the_list_has_no_sentence_twice_and_none_about_an_address(language: Language) -> None:
    parts = every_part(language)
    assert len(parts) == len(set(parts))
    replies = catalogue(language).replies
    assert replies.keys() >= ABOUT_ADDRESS
    for key in ABOUT_ADDRESS:
        assert not is_said_in_calls(key)
        assert replies[key] not in parts
