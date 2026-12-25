"""Turn an approved reply into the sentence the customer reads.

Every sentence is stored in `templates/`, one file per language. The ones that customers see most
have a second, warmer wording there, for brands that choose it. A wrong name or parameter raises
an error, because a half-filled message must never reach a customer.
"""

import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from functools import cache
from importlib.resources import files
from string import Formatter

from secondknock.contracts import Language, Slot, TemplateRef, Tone


class RenderError(ValueError):
    """A reply that cannot be shown. The text never includes customer data."""


@dataclass(frozen=True, slots=True)
class Catalogue:
    """Everything one language file contains."""

    date_format: str
    weekdays: tuple[str, ...]
    months: tuple[str, ...]
    slots: Mapping[str, str]
    replies: Mapping[str, str]
    # The other wording of some replies, for the warm tone.
    warm: Mapping[str, str]

    def wordings(self, key: str) -> tuple[str, ...]:
        """Every way in which we may have said this."""
        return tuple(table[key] for table in (self.replies, self.warm) if key in table)


@cache
def catalogue(language: Language) -> Catalogue:
    path = files("secondknock.replies") / "templates" / f"{language.value}.toml"
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return Catalogue(
        date_format=data["words"]["date"],
        weekdays=tuple(data["words"]["weekdays"]),
        months=tuple(data["words"]["months"]),
        slots=data["slots"],
        replies=data["replies"],
        warm=data["warm"],
    )


def placeholders(template: str) -> set[str]:
    return {name for _, name, _, _ in Formatter().parse(template) if name is not None}


def render(ref: TemplateRef, language: Language, tone: Tone = "neutral") -> str:
    words = catalogue(language)
    if ref.key not in words.replies:
        raise RenderError(f"no reply named {ref.key} in {language}")
    neutral = words.replies[ref.key]
    template = words.warm.get(ref.key, neutral) if tone == "warm" else neutral

    needed, given = placeholders(template), set(ref.params)
    if needed != given:
        raise RenderError(f"{ref.key} needs {sorted(needed)}, got {sorted(given)}")
    empty = [name for name, value in ref.params.items() if not value.strip()]
    if empty:
        raise RenderError(f"{ref.key} has empty values for {empty}")

    return template.format_map({name: _show(name, ref, words) for name in needed})


def render_message(refs: Iterable[TemplateRef], language: Language, tone: Tone = "neutral") -> str:
    """Join the replies of one decision into one chat message, one per line."""
    return "\n".join(render(ref, language, tone) for ref in refs)


def _show(name: str, ref: TemplateRef, words: Catalogue) -> str:
    value = ref.params[name]
    try:
        if name == "date":
            return _show_date(date.fromisoformat(value), words)
        if name == "slot":
            return words.slots[Slot(value)]
    except ValueError:
        raise RenderError(f"{ref.key} has an unreadable {name}") from None
    return value


def _show_date(day: date, words: Catalogue) -> str:
    return words.date_format.format(
        weekday=words.weekdays[day.weekday()],
        day=day.day,
        month=words.months[day.month - 1],
    )
