"""Does the customer want us to stop messaging them?

This runs before everything else and its effect is permanent, so it must catch every real
request without treating "bus stop" or "stop wasting my time" as one.
"""

from collections.abc import Sequence

from secondknock.understanding.words import Sentence, is_unknown, sentences, word_set

# Words that may stand next to "stop" without giving it another object.
_ONLY_STOP = word_set("stop band karo send sorry yes no now fine correct message insult nosend mat")
_ONLY_BAND = _ONLY_STOP - {"insult", "mat", "nosend"}
_NOT_A_REQUEST = word_set("dont not didnt cant mat why")
_ASKS_NOT_TO = word_set("dont mat na nosend notdo venam")
_MESSAGING = word_set("message call send bring")
# "don't message before 10" is about the hour, not about messages.
_ONLY_SOMETIMES = word_set("before after until pehle baad now ?during")


def is_opt_out(text: str) -> bool:
    return asks_to_stop(sentences(text))


def asks_to_stop(message: Sequence[Sentence]) -> bool:
    return any(_asks_to_stop(sentence.words) for sentence in message)


def _asks_to_stop(words: tuple[str, ...]) -> bool:
    if "unsubscribe" in words or _refuses_messages(words):
        return True
    for i, word in enumerate(words):
        before = words[i - 1] if i else ""
        if before in _NOT_A_REQUEST:
            continue
        # A pincode next to STOP does not change what STOP means.
        rest = {w for w in (*words[:i], *words[i + 1 :]) if not w[1:].isdigit()}
        if word == "stop":
            next_word = words[i + 1] if i + 1 < len(words) else ""
            about_messages = next_word in _MESSAGING and "parcel" not in rest
            if rest <= _ONLY_STOP or (about_messages and not is_unknown(before)):
                return True
        # "phone band tha" is a phone that was off. "band karo" is a request.
        elif (
            word == "band"
            and "karo" in rest
            and (rest <= _ONLY_BAND or before in ("message", "send"))
        ):
            return True
    return False


def _refuses_messages(words: tuple[str, ...]) -> bool:
    """True for "don't message me" and "message mat karo", but not "message nahi aaya"."""
    if "message" not in words or not _ONLY_SOMETIMES.isdisjoint(words):
        return False
    at = words.index("message")
    return not _ASKS_NOT_TO.isdisjoint((*words[max(0, at - 2) : at], *words[at + 1 : at + 3]))
