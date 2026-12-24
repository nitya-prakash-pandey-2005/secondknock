"""What the LLM may say, and how little of it counts.

The answer is a closed form: known labels, a day of the year and two yes/no fields. A year, an
address, a reply or anything else that is not on the form makes the whole answer invalid. We never
repair or guess, because a failed answer only costs one more question.
"""

import re
from dataclasses import replace
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator

from secondknock.contracts import DayWord, Intent, Question, Slot, Understanding
from secondknock.understanding.dates import nearest_date

NOT_UNDERSTOOD = Understanding(
    intents=frozenset({Intent.UNKNOWN}), source="llm", needs_clarification=True
)
_NEEDS_THE_PARCEL = frozenset({Intent.RESCHEDULE, Intent.PREPAID, Intent.ADDRESS})


class LlmAnswer(BaseModel):
    """The form. An answer without one of the first fields fails too."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    intents: list[Intent] = Field(min_length=1)
    day: DayWord | None
    slot: Slot | None
    only_about_the_past: bool
    needs_clarification: bool
    # "MM-DD". Our code adds the year, because a model often gets it wrong.
    date: str | None = None
    asks: Question | None = None

    @field_validator("date")
    @classmethod
    def _is_real(cls, value: str | None) -> str | None:
        if value is not None and _month_and_day(value) is None:
            raise ValueError("not a day of the year")
        return value


def _month_and_day(value: str) -> tuple[int, int] | None:
    match = re.fullmatch(r"([0-9]{2})-([0-9]{2})", value)
    if match is None:
        return None
    month, day = int(match[1]), int(match[2])
    try:
        date(2000, month, day)  # a leap year, so 29 February exists
    except ValueError:
        return None
    return month, day


def _one_of(
    labels: type[Intent] | type[DayWord] | type[Slot] | type[Question],
) -> dict[str, JsonValue]:
    return {"type": "string", "enum": [label.value for label in labels]}


def _or_null(schema: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {"anyOf": [schema, {"type": "null"}]}


# Written by hand and not generated from `LlmAnswer`: strict mode at the providers supports
# only a part of JSON Schema.
ANSWER_SCHEMA: dict[str, JsonValue] = {
    "type": "object",
    "properties": {
        "intents": {"type": "array", "items": _one_of(Intent)},
        "day": _or_null(_one_of(DayWord)),
        "slot": _or_null(_one_of(Slot)),
        "only_about_the_past": {"type": "boolean"},
        "needs_clarification": {"type": "boolean"},
        "date": _or_null({"type": "string"}),
        "asks": _or_null(_one_of(Question)),
    },
    "required": [
        "intents",
        "day",
        "slot",
        "only_about_the_past",
        "needs_clarification",
        "date",
        "asks",
    ],
    "additionalProperties": False,
}


def to_understanding(answer: LlmAnswer, today: date) -> Understanding:
    # "Nobody came yesterday evening" names a time, but does not ask for one.
    past = answer.only_about_the_past
    named = _month_and_day(answer.date) if answer.date and not past else None
    on_date = nearest_date(named[1], named[0], None, today) if named else None
    return limit_powers(
        Understanding(
            intents=frozenset(answer.intents),
            source="llm",
            # A date says more than a day word.
            day=None if past or on_date else answer.day,
            on_date=on_date,
            slot=None if past else answer.slot,
            needs_clarification=answer.needs_clarification,
            question=answer.asks,
            llm_calls_it_a_yes=_is_only_a_yes(answer),
        ),
        keep_date=True,
    )


def _is_only_a_yes(answer: LlmAnswer) -> bool:
    """A yes and nothing else. The wish for a delivery is what they say yes to."""
    labels = set(answer.intents)
    return (
        Intent.CONFIRM in labels
        and labels <= {Intent.CONFIRM, Intent.RESCHEDULE}
        and not answer.needs_clarification
        and not answer.only_about_the_past
        and answer.asks in (None, Question.THANKS)
    )


def limit_powers(u: Understanding, *, keep_date: bool = False) -> Understanding:
    """The safety rule for every LLM: it can never confirm and never opt out.

    Only a yes that our own rules read starts a courier write, and only a STOP that they
    read blocks a customer for good. If the LLM thinks it saw a STOP, a person looks at it.
    A calendar date is dropped too, unless the caller has checked it.
    """
    intents = set(u.intents) - {Intent.CONFIRM}
    if Intent.OPT_OUT in intents:
        intents = (intents - {Intent.OPT_OUT}) | {Intent.HUMAN}
    on_date = u.on_date if keep_date else None
    if u.day or on_date or u.slot:
        intents.add(Intent.RESCHEDULE)
    if not intents:
        intents.add(Intent.UNKNOWN)
    # Returning the parcel and receiving it cannot both be meant, so ask which one.
    conflict = Intent.CANCEL in intents and not _NEEDS_THE_PARCEL.isdisjoint(intents)
    return replace(
        u,
        intents=frozenset(intents),
        source="llm",
        on_date=on_date,
        address=None,
        needs_clarification=u.needs_clarification
        or conflict
        or (Intent.UNKNOWN in intents and u.question is None),
    )
