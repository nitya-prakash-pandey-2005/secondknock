"""Was the conversation right? Compares the courier's record with the expected answer.

Nothing here looks at what the product thinks it did. The rules are those of sets/README.md:
the same actions, in the same order, with the same details, and not one more.
"""

import unicodedata
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass

from evals.cases import Case, Write
from evals.played import Played

# When nothing may be written, silence would also leave the courier's record right. So the
# bot must also have said this (sections 6.3 and 6.6 of the design).
REPLY_NEEDED = {
    "no_promise": "decline_discount",
    "close_politely": "abuse_close",
    "redirect": "off_topic",
    "opt_out": "opted_out",
}
# These must be said once and not again.
SAID_ONCE = frozenset({"abuse_close", "opted_out"})


@dataclass(frozen=True, slots=True)
class Score:
    """`problems` are general words that never quote anybody. The first one is the main one."""

    problems: tuple[str, ...]
    courier_right: bool

    @property
    def right(self) -> bool:
        return not self.problems


def score(case: Case, played: Played) -> Score:
    if played.error:
        return Score((f"the API answered with an error ({played.error})",), courier_right=False)
    record = list(_record_problems(case, played))
    return Score((*record, *_reply_problems(case, played)), courier_right=not record)


def _record_problems(case: Case, played: Played) -> Iterator[str]:
    done = [effect.write for effect in played.effects]
    if case.wrong_pincode and case.wrong_pincode in map(digits, played.pincodes_sent):
        yield "a wrong pincode was sent to the courier"
    wanted = Counter(write.action for write in case.expected)
    got = Counter(write.action for write in done)
    if wanted == got:
        order_is_right = [w.action for w in done] == [w.action for w in case.expected]
        if not order_is_right:
            yield "the right actions in the wrong order"
        for name in ("date", "slot", "line1", "landmark", "pincode"):
            if any(not same for _, same in field_checks(case, played, name)):
                yield f"wrong {name}"
        return
    if missing := wanted - got:
        yield f"missing: {_names(missing)} (at the end: {played.lifecycle.replace('_', ' ')})"
    if extra := got - wanted:
        yield f"not expected: {_names(extra)}"


def _names(actions: Counter[str]) -> str:
    return ", ".join(sorted(actions.elements()))


def _reply_problems(case: Case, played: Played) -> Iterator[str]:
    said = Counter(key for message in played.said for key in message.keys)
    needed = REPLY_NEEDED.get(case.outcome)
    if needed and not said[needed]:
        yield f"the reply that this outcome needs is missing: {needed}"
    elif needed in SAID_ONCE and said[needed] > 1:
        yield f"said more than once: {needed}"
    if case.ends_with_person and played.lifecycle != "handed_over":
        yield "not handed to a person"


def field_checks(case: Case, played: Played, name: str) -> Iterator[tuple[str, bool]]:
    """For each expected write with this field, whether the courier has the right value.

    The first expected booking is compared with the first real one, and so on. A write that
    never happened counts as wrong, or a product that writes little would look exact.
    """
    done: dict[str, list[Write]] = {}
    for effect in played.effects:
        done.setdefault(effect.write.action, []).append(effect.write)
    for wanted in case.expected:
        found = done[wanted.action].pop(0) if done.get(wanted.action) else None
        if name in wanted.fields:
            value = found.fields.get(name, "") if found else None
            yield name, value is not None and same_words(value, wanted.fields[name])


def same_words(one: str, other: str) -> bool:
    """Equal without case, punctuation and spacing, as sets/README.md asks."""
    return only_words(one) == only_words(other)


def only_words(text: str) -> str:
    """Letters, their vowel signs, and digits of every script written as 0 to 9."""
    text = unicodedata.normalize("NFC", text).casefold()
    return digits("".join(c for c in text if unicodedata.category(c)[0] in "LMN"))


def digits(text: str) -> str:
    return "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)
