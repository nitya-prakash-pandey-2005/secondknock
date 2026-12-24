"""The rules must understand every line of the scripted customers in every language. If they
do not, the demo asks a language model for help or stops half way through a conversation."""

import pytest

from secondknock.contracts import DayWord, Intent, Language, Slot
from secondknock.understanding.rules import understand_by_rules
from secondknock.workers.scripts import _TEXTS, Line

INTENTS = {
    Line.SOON: Intent.RESCHEDULE,
    Line.LATER: Intent.RESCHEDULE,
    Line.YES: Intent.CONFIRM,
    Line.ADDRESS: Intent.ADDRESS,
    Line.PAY: Intent.PREPAID,
    Line.CANCEL: Intent.CANCEL,
    Line.STOP: Intent.OPT_OUT,
}
WHEN = {
    Line.SOON: (DayWord.TOMORROW, Slot.EVENING),
    Line.LATER: (DayWord.DAY_AFTER, Slot.MORNING),
}


@pytest.mark.parametrize("language", Language)
@pytest.mark.parametrize("line", Line)
def test_the_rules_read_every_line(language: Language, line: Line) -> None:
    found = understand_by_rules(_TEXTS[language][line], expecting_address=line is Line.ADDRESS)
    assert found.intents == {INTENTS[line]}
    assert not found.needs_clarification
    assert (found.day, found.slot) == WHEN.get(line, (None, None))
    # A line that looks like another language would make the bot switch to it.
    assert found.language in (None, language)
    if line is Line.ADDRESS:
        assert found.address
        assert found.address.line1
        assert found.address.landmark
        assert found.address.pincode == "400021"
