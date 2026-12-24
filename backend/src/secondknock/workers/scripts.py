"""What the simulated customers write. All of it is invented, and the rules read all of it, so
no simulated customer ever costs a call to a language model."""

import hashlib
from collections.abc import Mapping
from enum import StrEnum

from secondknock.contracts import Language, Reason


class Line(StrEnum):
    SOON = "soon"
    LATER = "later"
    YES = "yes"
    ADDRESS = "address"
    PAY = "pay"
    CANCEL = "cancel"
    STOP = "stop"


_TEXTS: Mapping[Language, Mapping[Line, str]] = {
    Language.EN: {
        Line.SOON: "Tomorrow evening please",
        Line.LATER: "day after tomorrow morning",
        Line.YES: "yes",
        Line.ADDRESS: "Flat 12, Example Heights, MG Road, near City Mall, pincode 400021",
        Line.PAY: "I will pay online",
        Line.CANCEL: "please cancel the order",
        Line.STOP: "STOP",
    },
    Language.HI: {
        Line.SOON: "कल शाम को",
        Line.LATER: "परसों सुबह",
        Line.YES: "हाँ",
        Line.ADDRESS: "Flat 12, Example Heights, MG Road, near City Mall, pincode 400021",
        Line.PAY: "ऑनलाइन पेमेंट",
        Line.CANCEL: "ऑर्डर कैंसिल करो",
        Line.STOP: "STOP",
    },
    Language.HINGLISH: {
        Line.SOON: "kal shaam ko",
        Line.LATER: "parso subah",
        Line.YES: "haan",
        Line.ADDRESS: "Flat 12, Example Heights, MG Road, near City Mall, pincode 400021",
        Line.PAY: "online payment karunga",
        Line.CANCEL: "order cancel karo",
        Line.STOP: "STOP",
    },
    Language.TA: {
        Line.SOON: "நாளை மாலை",
        Line.LATER: "நாளன்னைக்கு காலை",
        Line.YES: "ஆமாம்",
        Line.ADDRESS: "Flat 12, Example Heights, MG Road, near City Mall, pincode 400021",
        Line.PAY: "ஆன்லைன் பேமெண்ட்",
        Line.CANCEL: "ஆர்டர் கேன்சல்",
        Line.STOP: "STOP",
    },
}

type Script = tuple[Line, ...]

_BOOK: Script = (Line.SOON, Line.YES)
_BOOK_LATER: Script = (Line.LATER, Line.YES)
_SILENT: Script = ()
# One of these for each reason. A script that stands twice is played twice as often.
_SCRIPTS: Mapping[Reason, tuple[Script, ...]] = {
    Reason.NOT_REACHABLE: (_BOOK, _BOOK, _BOOK_LATER, (Line.STOP,), _SILENT),
    Reason.FUTURE: (_BOOK, _BOOK_LATER, _BOOK_LATER, _SILENT),
    Reason.OTHER: (_BOOK, _BOOK_LATER),
    Reason.ADDRESS: (
        (Line.ADDRESS, Line.YES, *_BOOK),
        (Line.ADDRESS, Line.YES, *_BOOK_LATER),
        # A fix without a day: the desk has to finish it.
        (Line.ADDRESS, Line.YES),
        _SILENT,
    ),
    Reason.COD: ((Line.PAY, Line.YES, *_BOOK), _BOOK, _BOOK_LATER),
    Reason.REFUSED: ((Line.CANCEL, Line.YES), (Line.CANCEL, Line.YES), _BOOK),
}


def next_line(reason: Reason, language: Language, conversation_id: str, said: int) -> str | None:
    """What this customer writes after `said` messages, or None if they stay silent now.

    The same conversation always follows the same script, so nothing has to be remembered.
    """
    scripts = _SCRIPTS[reason]
    script = scripts[pick(conversation_id, len(scripts))]
    return _TEXTS[language][script[said]] if said < len(script) else None


def pick(seed: str, count: int) -> int:
    """A number below `count` that depends only on the seed, in every process."""
    return int.from_bytes(hashlib.sha256(seed.encode()).digest()[:8]) % count
