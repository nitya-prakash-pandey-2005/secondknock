"""The closed form for LLM answers, and the rule that an LLM never confirms or opts out."""

import json
from datetime import date

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from pydantic import ValidationError

from secondknock.contracts import AddressDraft, DayWord, Intent, Question, Slot, Understanding
from secondknock.understanding.llm_answer import (
    ANSWER_SCHEMA,
    LlmAnswer,
    limit_powers,
    to_understanding,
)
from secondknock.understanding.llm_prompt import SYSTEM_PROMPT

FORM = {
    "intents": ["reschedule"],
    "day": "tomorrow",
    "slot": "evening",
    "only_about_the_past": False,
    "needs_clarification": False,
    "date": None,
    "asks": None,
}
# Added later. An answer without them is still a whole answer.
OPTIONAL = {"date", "asks"}
TODAY = date(2026, 12, 21)


def form(**changes: object) -> str:
    return json.dumps(FORM | changes)


def read_answer(content: str) -> Understanding:
    return to_understanding(LlmAnswer.model_validate_json(content), TODAY)


def test_a_complete_form_is_read() -> None:
    assert read_answer(form()) == Understanding(
        intents=frozenset({Intent.RESCHEDULE}),
        source="llm",
        day=DayWord.TOMORROW,
        slot=Slot.EVENING,
        needs_clarification=False,
    )


def test_the_model_can_ask_for_clarification() -> None:
    assert read_answer(form(needs_clarification=True)).needs_clarification


@pytest.mark.parametrize(
    "content",
    [
        "",
        " ",
        "null",
        "[]",
        "{}",
        "Tomorrow evening, please confirm.",
        "```json\n" + form() + "\n```",
        form() + " Hope this helps!",
        form()[:-1],
        form(reply="Your parcel comes tomorrow"),
        form(date="2026-12-25"),
        form(date="12-32"),
        form(date="13-01"),
        form(date="02-30"),
        form(date="1-2"),
        form(date="25 December"),
        form(date=""),
        form(date=1225),
        form(year=2026),
        form(asks="price"),
        form(asks="Is it booked?"),
        form(address={"line1": "Flat 5"}),
        form(tool_calls=[{"name": "book"}]),
        form(intents=[]),
        form(intents=["book_delivery"]),
        form(intents=["RESCHEDULE"]),
        form(intents="reschedule"),
        form(intents=None),
        form(day="2026-12-25"),
        form(day="kal"),
        form(day=""),
        form(day=1),
        form(slot="night"),
        form(slot="17:00"),
        form(only_about_the_past="false"),
        form(only_about_the_past=0),
        form(needs_clarification=None),
        form(needs_clarification="no"),
        "[" * 100_000,
    ],
)
def test_anything_that_breaks_the_form_is_an_error_and_not_a_guess(content: str) -> None:
    with pytest.raises(ValidationError):
        read_answer(content)


@pytest.mark.parametrize("name", sorted(FORM.keys() - OPTIONAL))
def test_a_missing_field_is_an_error(name: str) -> None:
    partial = {key: value for key, value in FORM.items() if key != name}
    with pytest.raises(ValueError, match=name):
        read_answer(json.dumps(partial))


def test_the_error_does_not_repeat_what_the_model_said() -> None:
    with pytest.raises(ValueError, match="day") as caught:
        read_answer(form(day="Flat 5 Rose Street"))
    assert "Rose" not in str(caught.value)


def test_a_past_day_never_becomes_a_new_one() -> None:
    answer = read_answer(form(intents=["attempt_disputed"], only_about_the_past=True))
    assert (answer.day, answer.slot) == (None, None)
    assert answer.intents == {Intent.ATTEMPT_DISPUTED}


@pytest.mark.parametrize(
    ("said", "today", "expected"),
    [
        ("12-23", TODAY, date(2026, 12, 23)),
        ("12-19", TODAY, date(2026, 12, 19)),
        ("01-02", date(2026, 12, 30), date(2027, 1, 2)),
        ("12-31", date(2027, 1, 1), date(2026, 12, 31)),
        ("02-29", date(2028, 2, 27), date(2028, 2, 29)),
    ],
)
def test_our_code_chooses_the_year(said: str, today: date, expected: date) -> None:
    answer = to_understanding(LlmAnswer.model_validate_json(form(day=None, date=said)), today)
    assert (answer.day, answer.on_date) == (None, expected)
    assert Intent.RESCHEDULE in answer.intents


def test_a_date_that_the_year_does_not_have_is_dropped() -> None:
    answer = read_answer(form(intents=["reschedule"], day=None, slot=None, date="02-29"))
    # 2026 has no 29 February, and 2025 and 2027 have none either.
    assert answer.on_date is None


def test_a_past_date_never_becomes_a_new_one() -> None:
    assert read_answer(form(date="12-19", only_about_the_past=True)).on_date is None


def test_a_question_was_understood_even_if_nothing_was_asked_for() -> None:
    answer = read_answer(form(intents=["unknown"], day=None, slot=None, asks="amount"))
    assert answer.question is Question.AMOUNT
    assert not answer.needs_clarification


# --- the safety rule ------------------------------------------------------------------


def test_a_confirm_from_the_llm_is_dropped() -> None:
    answer = read_answer(form(intents=["confirm", "discount_demand"], day=None, slot=None))
    assert answer.intents == {Intent.DISCOUNT_DEMAND}


def test_a_confirm_alone_leaves_a_question() -> None:
    answer = read_answer(form(intents=["confirm"], day=None, slot=None))
    assert answer.intents == {Intent.UNKNOWN}
    assert answer.needs_clarification


def test_an_opt_out_from_the_llm_goes_to_a_person() -> None:
    answer = read_answer(form(intents=["opt_out"], day=None, slot=None))
    assert answer.intents == {Intent.HUMAN}


def test_unknown_always_needs_clarification() -> None:
    answer = read_answer(form(intents=["unknown", "deny"], day=None, slot=None))
    assert answer.needs_clarification


@pytest.mark.parametrize("time", [{"slot": None}, {"day": None}])
def test_a_day_or_a_slot_is_a_wish_for_delivery(time: dict[str, None]) -> None:
    # The rules do the same, so the decision code sees one kind of request.
    assert Intent.RESCHEDULE in read_answer(form(intents=["prepaid"], **time)).intents


@pytest.mark.parametrize("wish", ["reschedule", "prepaid", "address"])
def test_a_return_together_with_a_delivery_is_a_conflict(wish: str) -> None:
    answer = read_answer(form(intents=["cancel", wish], day=None, slot=None))
    assert answer.needs_clarification


def test_a_plain_cancel_is_not_a_conflict() -> None:
    answer = read_answer(form(intents=["cancel"], day=None, slot=None))
    assert answer.intents == {Intent.CANCEL}
    assert not answer.needs_clarification


def test_a_provider_cannot_smuggle_in_a_date_an_address_or_another_source() -> None:
    claimed = Understanding(
        intents=frozenset({Intent.CONFIRM}),
        source="rule",
        on_date=date(2026, 12, 25),
        address=AddressDraft(line1="Flat 5"),
    )
    limited = limit_powers(claimed)
    assert (limited.source, limited.on_date, limited.address) == ("llm", None, None)
    assert limited.intents == {Intent.UNKNOWN}


ANY_UNDERSTANDING = st.builds(
    Understanding,
    intents=st.frozensets(st.sampled_from(Intent)),
    source=st.sampled_from(["rule", "llm", "local_address"]),
    day=st.none() | st.sampled_from(DayWord),
    slot=st.none() | st.sampled_from(Slot),
    needs_clarification=st.booleans(),
)


@given(ANY_UNDERSTANDING)
def test_no_reading_keeps_a_confirm_or_an_opt_out(u: Understanding) -> None:
    limited = limit_powers(u)
    assert limited.intents
    assert limited.intents.isdisjoint({Intent.CONFIRM, Intent.OPT_OUT})
    assert limited.needs_clarification >= u.needs_clarification
    assert limit_powers(limited) == limited


JSON = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats() | st.text(),
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(st.text(), inner, max_size=3),
    max_leaves=5,
)
NEAR_FORM = st.fixed_dictionaries(
    {
        "intents": st.lists(st.sampled_from([i.value for i in Intent]) | JSON, max_size=4),
        "day": st.sampled_from([None, *(d.value for d in DayWord)]) | JSON,
        "slot": st.sampled_from([None, *(s.value for s in Slot)]) | JSON,
        "only_about_the_past": st.booleans() | JSON,
        "needs_clarification": st.booleans() | JSON,
        "date": st.sampled_from([None, "12-25", "02-29", "99-99"]) | JSON,
        "asks": st.sampled_from([None, *(q.value for q in Question)]) | JSON,
    }
)


@given(NEAR_FORM.map(json.dumps) | JSON.map(json.dumps) | st.text())
@example(form(intents=["confirm", "opt_out"]))
def test_no_model_output_however_strange_confirms_or_opts_out(content: str) -> None:
    try:
        answer = read_answer(content)
    except ValueError:
        return
    assert answer.source == "llm"
    assert answer.intents.isdisjoint({Intent.CONFIRM, Intent.OPT_OUT})
    assert answer.address is None


# --- what we ask for ------------------------------------------------------------------


def test_the_schema_is_closed_and_lists_exactly_our_labels() -> None:
    properties = ANSWER_SCHEMA["properties"]
    assert isinstance(properties, dict)
    assert ANSWER_SCHEMA["additionalProperties"] is False
    assert ANSWER_SCHEMA["required"] == list(properties) == list(FORM)
    assert properties["intents"] == {
        "type": "array",
        "items": {"type": "string", "enum": [intent.value for intent in Intent]},
    }
    for name, labels in {"day": DayWord, "slot": Slot, "asks": Question}.items():
        values = [label.value for label in labels]
        assert properties[name] == {"anyOf": [{"type": "string", "enum": values}, {"type": "null"}]}


def test_the_prompt_explains_every_label_and_field() -> None:
    for intent in Intent:
        assert f"\n  {intent.value}: " in SYSTEM_PROMPT
    for name in FORM:
        assert f'"{name}"' in SYSTEM_PROMPT
    for question in Question:
        assert f"{question.value}: " in SYSTEM_PROMPT


def test_the_prompt_is_short_and_names_all_four_languages() -> None:
    assert len(SYSTEM_PROMPT) < 2500
    for language in ("English", "Hindi", "Hinglish", "Tamil"):
        assert language in SYSTEM_PROMPT
