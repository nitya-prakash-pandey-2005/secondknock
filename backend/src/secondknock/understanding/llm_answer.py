"""What the LLM may say, and how little of it counts.

The answer is a closed form: known labels and two yes/no fields. A date, an address, a
reply or anything else that is not on the form makes the whole answer invalid. We never
repair or guess, because a failed answer only costs one more question.
"""

from dataclasses import replace

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from secondknock.contracts import DayWord, Intent, Slot, Understanding

NOT_UNDERSTOOD = Understanding(
    intents=frozenset({Intent.UNKNOWN}), source="llm", needs_clarification=True
)
_NEEDS_THE_PARCEL = frozenset({Intent.RESCHEDULE, Intent.PREPAID, Intent.ADDRESS})


class LlmAnswer(BaseModel):
    """The form. Every field is required, so an incomplete answer fails too."""

    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    intents: list[Intent] = Field(min_length=1)
    day: DayWord | None
    slot: Slot | None
    only_about_the_past: bool
    needs_clarification: bool


def _one_of(labels: type[Intent] | type[DayWord] | type[Slot]) -> dict[str, JsonValue]:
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
    },
    "required": ["intents", "day", "slot", "only_about_the_past", "needs_clarification"],
    "additionalProperties": False,
}


def to_understanding(answer: LlmAnswer) -> Understanding:
    # "Nobody came yesterday evening" names a time, but does not ask for one.
    past = answer.only_about_the_past
    return limit_powers(
        Understanding(
            intents=frozenset(answer.intents),
            source="llm",
            day=None if past else answer.day,
            slot=None if past else answer.slot,
            needs_clarification=answer.needs_clarification,
        )
    )


def limit_powers(u: Understanding) -> Understanding:
    """The safety rule for every LLM: it can never confirm and never opt out.

    Only a yes that our own rules read starts a courier write, and only a STOP that they
    read blocks a customer for good. If the LLM thinks it saw a STOP, a person looks at it.
    """
    intents = set(u.intents) - {Intent.CONFIRM}
    if Intent.OPT_OUT in intents:
        intents = (intents - {Intent.OPT_OUT}) | {Intent.HUMAN}
    if u.day or u.slot:
        intents.add(Intent.RESCHEDULE)
    if not intents:
        intents.add(Intent.UNKNOWN)
    # Returning the parcel and receiving it cannot both be meant, so ask which one.
    conflict = Intent.CANCEL in intents and not _NEEDS_THE_PARCEL.isdisjoint(intents)
    return replace(
        u,
        intents=frozenset(intents),
        source="llm",
        on_date=None,
        address=None,
        needs_clarification=u.needs_clarification or conflict or Intent.UNKNOWN in intents,
    )
