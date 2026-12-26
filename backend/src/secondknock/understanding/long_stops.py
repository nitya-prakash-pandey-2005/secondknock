"""A STOP that stands inside a longer sentence, as polite and as angry people write it.

`optout.py` knows the short ways, and `stop_sentences.py` those that fill a whole sentence. Here
are the long ones: "kindly ensure that I do not receive any further communications", "I request
you to permanently remove my contact details from your system", "bruh too many msgs stop".

Each pattern names our messages, or the customer's own number, together with the refusal. What
is only about the driver, a time of the day or another person never gets here, see `optout.py`.
"""

import re

from secondknock.understanding.words import fold


def _any(text: str) -> str:
    """One of the words or phrases between the bars, longest first."""
    phrases = {" ".join(fold(phrase).split()) for phrase in text.replace("\n", "|").split("|")}
    phrases.discard("")
    return f"(?:{'|'.join(sorted(map(re.escape, phrases), key=len, reverse=True))})"


def _one_of(*patterns: str) -> re.Pattern[str]:
    """Whole words only."""
    return re.compile(rf"(?<!\S)(?:{'|'.join(patterns)})(?!\S)")


# Not "update", "text" and "contact" alone: "I dont want to update it" is about something else.
_MESSAGE = _any(
    """message|messages|msg|msgs|mssg|mssgs|texts|text message|text messages|sms|smses|whatsapps
    whatsapp|notification|notifications|updates|alerts|reminder|reminders|communication
    communications|correspondence|spam|pings|emails"""
)
# What may stand between the refusal and the messages, and changes nothing.
_KINDS = _any(
    """any|more|anymore|further|future|additional|extra|other|others|these|those|such|your|the|of|from|you
    promotional|promotion|marketing|delivery|update|tracking|service|automated|unwanted|unsolicited|kind
    type|sort|form|or|whatsapp|text|sms|all|new|annoying|stupid|constant|repeated|kinds|types"""
)
_MESSAGES = rf"(?:{_KINDS} ){{0,5}}{_MESSAGE}"
# `optout.py` writes "any more" as one word.
_MORE = _any("more|anymore|further|future|additional|extra")
_MORE_MESSAGES = rf"(?:{_KINDS} ){{0,2}}{_MORE} {_MESSAGES}"
_ME = _any("me|us|this number|my number|my phone|my mobile|my whatsapp|here")
_NOT = _any("dont|not|never|no longer|not ever|dont ever|dont really")
_WANT_TO = _any("want|wish|like|care|need|desire|intend|prefer") + " to(?: ever)?"
_GET = _any("receive|receiving|get|getting|see|be sent|have|keep getting|keep receiving")
_WRITING = _any(
    """contacting|messaging|texting|spamming|pinging|whatsapping|bombarding|flooding|msging
    messaging to|writing to|sending messages to|sending msgs to|sending texts to"""
)
_END = _any("stop|cease|quit|end|halt|discontinue|refrain from|desist from")

_NO_LONGER = _one_of(
    # "I do not wish to receive any further notifications", "I no longer want your messages"
    rf"{_NOT} {_WANT_TO} {_GET} {_MESSAGES}",
    rf"{_NOT} (?:want|wish for|desire) {_MESSAGES}",
    # "Ensure I do not receive further communications", "I dont need any more of these messages"
    rf"{_NOT} (?:receive|get|want|need) {_MORE_MESSAGES}",
    r"(?:ensure|sure|see to it|confirm|guarantee|request|insist|demand)(?: that)? (?:i|we)"
    rf" {_NOT} (?:receive|get) {_MESSAGES}",
    # "I do not want to be contacted", "I never want to hear from you again"
    rf"{_NOT} (?:{_WANT_TO} )?be (?:contacted|messaged|texted|spammed|pinged)",
    rf"{_NOT} {_WANT_TO} hear (?:anything )?(?:more )?from (?:you|u|your|this)",
    # "Stop contacting me immediately and permanently"
    rf"{_END} (?:\w+ )?{_WRITING}(?: {_ME})?",
    rf"(?:cease|discontinue|halt|end|(?:refrain from|stop) sending(?: {_ME})?) {_MESSAGES}",
    r"(?:opt|opting) (?:me |us )?out",
)
_KEEP_ON = _one_of(r"(?:dont|not|never|didnt) (?:\w+ )?(?:stop|cease|quit|end)")

# "No further messages", as an order. "No more messages came" tells a story.
_NO_MORE = _one_of(rf"no {_MORE_MESSAGES}")
_TOLD_BEFORE = _one_of(
    _any("got|get|getting|received|receive|receiving|came|come|there|have|had|has|see|saw|seen")
)
_TOLD_AFTER = _one_of(
    r"^(?:came|come|coming|received|arrived|since|yet|till|until|from (?:him|her|them|the)|were"
    r"|was|have|has|had|after (?!this|that|it))"
)

# --- "delete my number" ---------------------------------------------------------------

_DELETE = _any("remove|delete|delte|dlete|erase|wipe|strike|scrub|lose|unregister|forget")
_NUMBER = _any("number|num|nmbr|nbr|numbr|no|contact|contacts")
_DATA = _any("details|detail|info|information|data|name|record|records")
_BE_OFF = (
    r"(?:(?:should|must|to|shall|please|kindly) )*(?:be )?(?:\w+ly )?"
    r"(?:removed|deleted|erased|wiped|taken off|struck off)"
)
_LIST = _any(
    """list|lists|database|databases|data base|db|system|systems|records|contacts|servers|crm
    directory|files|register|books"""
)
_OFF_THE_LIST = rf"(?:from|off|off of|out of) (?:\w+ ){{0,4}}?{_LIST}"
_DELETES = _one_of(
    rf"{_DELETE} my (?:\w+ ){{0,2}}?{_NUMBER}",
    # "Remove my # from the list": the sign is not among the words.
    rf"(?:{_DELETE}|take) (?:me|us|my|my (?:\w+ ){{0,2}}?(?:{_NUMBER}|{_DATA}))"
    rf" (?:\w+ )?{_OFF_THE_LIST}",
    rf"my (?:\w+ ){{0,2}}?{_NUMBER} {_BE_OFF}",
    rf"my (?:\w+ ){{0,2}}?{_DATA} {_BE_OFF} {_OFF_THE_LIST}",
)
# "Remove my number, it is wrong, use my wife's": a correction, and no goodbye.
_IS_REPLACED = re.compile(
    r"(?<!\S)(?:instead|replace|replaced|update|updated|change|changed|wrong|incorrect|add|save|use"
    r"|write|was|were|got|been|dont|not|never|order|parcel|address)(?!\S)|\d{5}"
)

# --- "too many messages, stop" -----------------------------------------------------------

_MANY = _any(
    """too many|too much|so many|so much|enough|excessive|endless|constant|nonstop|non stop
    frequency|every hour|every day|all day|daily|again and again|sick of|tired of|fed up"""
)
_TOO_MANY = _one_of(
    rf"{_MANY}(?: \w+){{0,4}}? {_MESSAGE}", rf"{_MESSAGE}(?: \w+){{0,4}}? {_MANY}", "spamming|spam"
)
_AT_ONCE = _any(
    """immediately|permanently|now|already|right now|at once|please|pls|plz|for good|forever|asap
    right away|completely|altogether|it|them|this|these|that|bro|bruh|man|dude|yaar|bhai|sir|all
    of it|of them|of this|from now on|just|ok|okay|thanks|thank you"""
)
_ASKING = _any("please|pls|plz|you|must|just|they|should|yaar|bro|now|so")
_END_THEM = re.compile(
    rf"(?:^|(?<!\S)(?:{_MESSAGE}|{_ASKING}) )(?:stop|cease|quit|end)(?: {_AT_ONCE})*$"
)
_ASKS = frozenset({"if", "unless", "when", "will", "did", "why", "how", "what"})


def names_a_long_stop(words: tuple[str, ...]) -> bool:
    """`words` is one sentence with "do not" written as "dont"."""
    said = " ".join(words)
    if not words or words[0] in _ASKS or "if" in words:
        return False
    if _NO_LONGER.search(said):
        return _KEEP_ON.search(said) is None
    if no_more := _NO_MORE.search(said):
        before, after = said[: no_more.start()], said[no_more.end() :].strip()
        return not _TOLD_BEFORE.search(before) and not _TOLD_AFTER.search(after)
    return _DELETES.search(said) is not None and _IS_REPLACED.search(said) is None


def has_enough_of_us(parts: tuple[tuple[str, ...], ...]) -> bool:
    """ "Enough msgs already, stop them now": the reason and the STOP may be two sentences."""
    said = [" ".join(words) for words in parts if words]
    return any(map(_TOO_MANY.search, said)) and any(map(_END_THEM.search, said))
