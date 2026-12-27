"""Does the customer want us to stop messaging them?

This runs before everything else and its effect is permanent, so it must catch every real
request without treating "bus stop" or "you can stop trying" as one.
"""

import re
from collections.abc import Sequence
from itertools import pairwise

from secondknock.understanding.long_stops import (
    has_enough_of_us,
    names_a_long_stop,
    shows_a_stop_sign,
    warns_us,
)
from secondknock.understanding.stop_sentences import (
    is_a_stop,
    names_no_message,
    wants_a_call,
    wants_peace,
)
from secondknock.understanding.stop_spelling import corrected
from secondknock.understanding.times import is_calendar
from secondknock.understanding.words import (
    FILLER,
    Typed,
    follows_a_yes,
    is_unknown,
    meaning_of,
    meanings,
    typed_sentences,
    word_set,
)

# --- words that turn a request into something else ------------------------------------

# "Tell the driver to stop" and "don't message my wife" are about another person.
_OTHERS = word_set(
    """driver boy guy agent he him his she her they them biwi patni pati usko unko unhe unhein
    उसको उनको उसे उन्हें पत्नी पति avan avar avanga avaru அவர் அவரை அவரிடம் அவனை மனைவி கணவர்"""
)
# "Stop, brother" speaks to us. "Don't call my brother" does not.
_FAMILY = word_set(
    """wife husband brother sister mother father mom dad son daughter friend office family parents
    neighbour neighbours neighbor neighbors guard watchman security maid"""
)
# "Wife ku message pannadhinga", "மனைவிக்கு மெசேஜ் பண்ணாதீங்க": to somebody else.
_TO_FAMILY = re.compile(
    r"(?<!\S)(?:(?:wife|husband|brother|sister|mother|father|mom|dad|son|daughter|friend|amma|appa"
    r"|anna|akka|thambi|thangachi|security) ?(?:ku|kku|kitta|ukku|vukku|avukku)(?!\S)"
    r"|(?:மனைவி|கணவரு|புருஷனு|பொண்டாட்டி|அம்மாவு|அப்பாவு|அண்ணனு|தம்பி|அக்காவு|தங்கச்சி|பையனு|பொண்ணு)க்கு(?!\S))"
)
_WHOSE = word_set("my his her the our your meri mera")
_MYSELF = word_set("mujhe mujhko mereko mere hamko humko ham hum number मुझे मुझको मेरे हमको नंबर")
_OLD_NUMBER = re.compile(
    r"(?<!\S)(?:old|other|previous|second|purana|purane|dusra|dusre|doosre|पुराना|पुराने|दूसरे"
    r"|pazhaya|palaya|பழைய) (?:phone |mobile |whatsapp )?"
    r"(?:number|no|num|nambar|नंबर|எண்|நம்பர்)"
    r"|(?<!\S)(?:old|purana|purane|पुराना|पुराने) (?:address|पता|पते)(?!\S)"
)
# "Don't message before 10" and "stop calling at night" are about the hour.
_ONLY_SOMETIMES = word_set(
    """before after until since pehle baad now later night if today tomorrow kal parso tonight
    morning afternoon evening hour_morning hour_afternoon hour_evening monday tuesday wednesday
    thursday friday saturday sunday"""
)
# "After this" names no hour. It means from now on.
_FROM_NOW_ON = re.compile(
    r" (?:uske baad|iske baad|uske bad|iske bad|उसके बाद|इसके बाद|from now on|from now"
    r"|aaj ke baad|aaj se|abhi se|आज के बाद|आज से|अभी से|from today(?: onwards?)?"
    r"|once (?:it is|its|it s|that is|thats) (?:done|booked)|adhukku mela|idhukku mela|adhuku mela"
    r"|idhuku mela|அதுக்கு மேல|இதுக்கு மேல|அதுக்கப்புறம்|இதுக்கப்புறம்|adhukapram|adhukapuram"
    r"|(?:adhukku|adhuku|idhukku|idhuku|அதுக்கு|இதுக்கு) (?:appuram|apram|apuram|அப்புறம்|பிறகு))(?= )"
    r"| (?:after|post) (?:this|that)(?=(?: (?:please|pls|plz|ok|okay|thanks|thank you|bro|sir))* $)"
    r"|^ after (?:this|that)(?= )"
)
# "Then", as in "book it, then don't message me", and "all" in "stop all the messages".
_THEN = re.compile(r"^ (?:then|and then|phir|fir|फिर|apram|appuram|appram|அப்புறம்|அப்பறம்|பிறகு)(?= )")
_ALL_OF_THEM = re.compile(r" (?:ellam|ellaam|ella|எல்லாம்|எல்லா)(?= )")
# "Now do not text me again" is no "not now".
_NOW_AGAIN = re.compile(r"^ now(?= .* (?:again|anymore) )")
# "I would appreciate it if you stop messaging me" is a polite order, and no condition.
_POLITE_IF = re.compile(
    r"^(?: \w+){0,4}? (?:appreciate|grateful|thankful|obliged|great|good|nice|better|helpful|glad"
    r"|happy)(?: it| that)? if (?:you|u|we)(?: (?:could|can|would|will|just|please|kindly))*"
    r"(?= (?:stop|quit|cease|remove|delete) )"
)
_KINDLY = re.compile(r" (?:kripya|कृपया) (?:karke|kar ke|करके|कर के)(?= )")
_WHILE = word_set("during while when unless jab whenever जब")
_WHY = word_set("why kyu")
_KINDS_OF_MESSAGE = word_set("delivery parcel order courier tracking promotional marketing")
_MANY_MESSAGES = word_set("messages msgs texts updates notifications alerts reminders sms emails")


# "Kal shaam theek hai par message mat karna": a STOP may follow one of these in one breath.
_JOINS = word_set(
    """but then and now par lekin magar aur phir fir bas ab पर लेकिन मगर और फिर बस अब
    apram appuram appram aana aanaa inime inimel ini அப்புறம் அப்பறம் பிறகு ஆனா ஆனால் இனிமே
    இனிமேல் இனி"""
)
_NUMBERS = word_set("number no num nambar नंबर नम्बर நம்பர் நம்பரை நம்பர எண்ணை")
_AGREES = word_set("yes fine correct sure good bring send")


_NEW_NUMBER = re.compile(
    r"(?<!\S)(?:new|another|other|different|naya|naye|nayi|dusra|doosra|नया|नये|नए|दूसरा|pudhu|puthu"
    r"|vera|புது|புதிய|வேற) (?:phone |mobile |whatsapp )?(?:number|no|num|nambar|one|नंबर|நம்பர்)"
    # "Remove my number and use my wife's number"
    r"|(?<!\S)(?:use|add|save|note|write) (?:\w+ ){0,3}?(?:number|num|nambar|\d{6,})(?!\S)"
    # "Mera number hata ke wife ka number daal do"
    r"|(?<!\S)(?:number|num|nambar|नंबर|नम्बर|நம்பர்|நம்பரை) (?:(?:daa?l|likh|डाल|लिख)\S*"
    r"|(?:use|add|save|note) \S+|podunga|ezhudhunga|போடுங்க|எழுதுங்க)(?!\S)"
)


# The dot of "mera no. hatao" ends no sentence.
_NUMBER_IN_SHORT = re.compile(r"(?i)(?<!\w)(my|mera|mere|this|is|en|indha) no\.")


def is_opt_out(text: str, *, is_whole: bool = True) -> bool:
    """A lone stop sign counts only if `text` is all they wrote: "🛑 near the temple" is a place."""
    parts = typed_sentences(_NUMBER_IN_SHORT.sub(r"\1 number ", text))
    if _NEW_NUMBER.search(" ".join(word for part in parts for word in part.words)):
        # "Mera number hata do aur naya number likho" is a correction.
        parts = tuple(part for part in parts if not _NUMBERS.intersection(part.words))
    signs = (
        is_whole and len(parts) <= 1 and shows_a_stop_sign(text, _joined(parts[0]) if parts else ())
    )
    parts = _without_call_instead(parts)
    return signs or any(map(asks_to_stop, parts)) or _has_enough_of_us(parts)


_ENDS_IT = word_set("stop band unsubscribe never")
_FOR_GOOD = word_set(
    """again anymore ever more further dobara dubara phir kabhi दोबारा दुबारा फिर कभी inimel inime
    ini இனிமேல் இனிமே இனி thirumba திரும்ப"""
)


def _without_call_instead(parts: tuple[Typed, ...]) -> tuple[Typed, ...]:
    """ "Message mat karo, call karo" chooses the phone. It is no goodbye.

    With "stop" or "never again" in it, it stays a STOP: then a call can come on top of that.
    """
    calls = [wants_a_call(_joined(part)) for part in parts]
    kept: list[Typed] = []
    for i, part in enumerate(parts):
        beside_a_call = any(calls[max(0, i - 2) : i] + calls[i + 1 : i + 3])
        words = _joined(part) if beside_a_call else ()
        if _chooses_a_call(_joined(part)):
            continue
        is_for_good = not (
            _FOR_GOOD.isdisjoint(words) and _ENDS_IT.isdisjoint(_single_meanings(words))
        )
        if not beside_a_call or is_for_good or not _refuses_messages(words):
            kept.append(part)
    return tuple(kept)


def _chooses_a_call(words: tuple[str, ...]) -> bool:
    """Both in one breath: "call pannunga msg pannadhinga"."""
    if len(words) > 12 or not _FOR_GOOD.isdisjoint(words):
        return False
    return any(
        wants_a_call(call) and _refuses_messages(rest) and "stop" not in _single_meanings(rest)
        for i in range(2, len(words) - 1)
        for call, rest in ((words[:i], words[i:]), (words[i:], words[:i]))
    )


def _has_enough_of_us(parts: Sequence[Typed]) -> bool:
    joined = tuple(map(_joined, parts))
    # In "too many messages, stop them" the "them" are our messages.
    others = _OTHERS - {"they", "them"}
    if any(not others.isdisjoint(words) or _is_only_sometimes(words) for words in joined):
        return False
    return has_enough_of_us(joined)


def asks_to_stop(part: Typed) -> bool:
    return (
        _asks_to_stop(_joined(part))
        or _where_a_stop_follows(part) is not None
        or _is_a_stop_after_a_yes(part)
    )


# "Dobara msg nahi" is about what comes, like "iske baad msg nahi".
_NEXT_TIME = re.compile(r"(?<!\S)(?:dobara|dubara|aage se|ab se|दोबारा|दुबारा|आगे से|अब से)(?!\S)")


def _is_a_stop_after_a_yes(part: Typed) -> bool:
    """ "Haan, ab pareshan mat karna": the yes stands, and we stay silent.

    Without a yes the client counts "leave me alone" as anger, which ends the chat politely and
    writes nothing to the courier.
    """
    words = _joined(part)
    peace = wants_peace(words)
    # "Koi msg nahi" alone says that none came. "Iske baad koi msg nahi" is about what comes.
    if not peace and not names_no_message(words):
        return False
    said = f" {' '.join(part.words)} "
    from_now_on = bool(_FROM_NOW_ON.search(said) or _NEXT_TIME.search(said))
    return from_now_on or (peace and follows_a_yes(part))


def without_stop(parts: Sequence[Typed]) -> list[Typed]:
    """What the customer said beside the STOP: "haan" in "haan par message mat karna"."""
    kept: list[Typed] = []
    for part, following in pairwise([*parts, Typed(())]):
        stops = asks_to_stop(part)
        at = (_where_a_stop_follows(part) or 0) if stops else len(part.words)
        if stops or asks_to_stop(following):
            while at and part.words[at - 1] in _JOINS:
                at -= 1
        if at:
            kept.append(Typed(part.words[:at], part.question))
    return kept


_YES_SIGNS = frozenset("👍👌✅🆗")


def _where_a_stop_follows(part: Typed) -> int | None:
    words = part.words
    for i, word in enumerate(words[:-1]):
        if word not in _JOINS and word not in _YES_SIGNS:
            continue
        # "👍 no more msgs after this": the sign is what stands before the STOP.
        before = words[: i + (word in _YES_SIGNS)]
        rest = Typed(words[i + 1 :], previous=Typed(before, previous=part.previous))
        after = _joined(rest)
        if not after:
            continue
        if not (_asks_to_stop(after) or _is_a_stop_after_a_yes(rest)):
            continue
        if _is_about_others(before) or not _CONTACT.isdisjoint(_single_meanings(before)):
            # "Call pannunga apram message venam" asks for a call instead of a message.
            continue
        if meaning_of(after[0]) == "stop" and _AGREES.isdisjoint(_single_meanings(before)):
            # "Gate par stop" is a place.
            continue
        return len(before)
    return None


def _joined(part: Typed) -> tuple[str, ...]:
    """Write "do not" and "no need to" as one word, so the rules know only "dont"."""
    said = f" {' '.join(corrected(part.words))} "
    said = said.replace(" do not ", " dont ").replace(" un subscribe ", " unsubscribe ")
    # "Msg mt kro". Not everywhere: Mt Road is a street in Chennai.
    said = re.sub(r" mt (?=(?:k|bh|aa|dal|likh)\S*)", " mat ", said)
    # "I don't need to message you" is about the customer, not about us.
    said = re.sub(r"(?: no need (?:to|of|for)|(?<! i) dont need to) ", " dont ", said)
    for harmless in (_FROM_NOW_ON, _THEN, _ALL_OF_THEM, _NOW_AGAIN, _POLITE_IF, _KINDLY):
        said = harmless.sub("", said)
    words = _without_echoes(said.replace(" any more ", " anymore ").split())
    # In "stop the delivery updates" the delivery only names the updates.
    names_it = [a in _KINDS_OF_MESSAGE and b in _MANY_MESSAGES for a, b in pairwise([*words, ""])]
    return tuple(word for word, skip in zip(words, names_it, strict=True) if not skip)


def _without_echoes(words: list[str]) -> list[str]:
    """ "Msg wsg" is "messages and the like": a word again, with a "w" in front."""
    return [
        word
        for before, word in pairwise(["", *words])
        if not (word[:1] in ("w", "v", "व") and before[1:] and word[1:] == before[1:])
    ]


def _asks_to_stop(typed: tuple[str, ...]) -> bool:
    if _OLD_NUMBER.search(" ".join(typed)):
        return False
    if "unsubscribe" in meanings(list(typed)):
        return True
    if _is_about_others(typed):
        return False
    return (
        is_a_stop(typed)
        or any(
            says(typed)
            for says in (_says_stop, _says_band, _refuses_messages, _wants_number_deleted)
        )
        or (names_a_long_stop(typed) and not _is_only_sometimes(typed))
        or warns_us(typed)
    )


_AT_ONCE = word_set("now immediately asap abhi turant today अभी तुरंत udane உடனே")


def _is_only_sometimes(typed: Sequence[str]) -> bool:
    """ "Stop texting me at night" is about the night. "Stop texting me now" is a STOP."""
    said = tuple(word for word in typed if word not in _AT_ONCE)
    return _is_limited(said, _single_meanings(said))


def _is_about_others(typed: tuple[str, ...]) -> bool:
    # "Tell them to stop messaging me": then they are us.
    others = _OTHERS - {"they", "them"} if "me" in typed else _OTHERS
    if not others.isdisjoint(typed) or _TO_FAMILY.search(" ".join(typed)):
        return True
    for before, word in pairwise(typed):
        if word in _FAMILY and before in _WHOSE:
            return True
        # "biwi ko message mat karo", but not "is number ko" or "messages ko".
        if word in ("ko", "को") and not (before in _MYSELF or meaning_of(before) == "message"):
            return True
    return False


# --- "stop" ---------------------------------------------------------------------------

# Words that may stand next to "stop" without giving it another object.
_ONLY_STOP = word_set(
    """stop band karo do hai send sorry yes no now fine correct sure want message call insult
    nosend mat na"""
)
_ONLY_BAND = _ONLY_STOP - {"insult", "mat", "nosend"}
_NOT_A_REQUEST = word_set("dont not didnt cant never mat why")
# "Stop here", "stop at the gate". A stop with one of these before it is a place.
_PLACE_AFTER = word_set("at here there near by trying yahan yaha idhar यहां inge இங்கே")
_PLACE_BEFORE = word_set("my the a near last next full non every")
_SENDING = word_set("send sending bhejna")
_BOTHERING = word_set(
    "bothering disturbing harassing bother disturb harass pestering irritating annoying"
)
# "I said stop" asks for it. "He said stop" tells a story.
_SAYING = word_set(
    """said say saying told tell telling asked asking bola boli bol bolo kaha keh kehta bataya
    बोला बोली बोल कहा कह बताया sonnen sollren solren சொன்னேன் சொல்றேன் சொல்கிறேன்"""
)
_AROUND_SAYING = word_set(
    """tha था already how many times diya diye raha rahi hoon hun दिया रहा रही हूं kitni kitne बार
    baar"""
)
_ME = word_set("i we maine main mai hum humne मैंने मैं हमने naan nan நான்")
_PASSIVE = word_set("was were been")


def _without_saying(typed: tuple[str, ...]) -> tuple[str, ...]:
    if _SAYING.isdisjoint(typed) or not _PASSIVE.isdisjoint(typed):
        return typed
    if _ME.isdisjoint(typed) and typed[0] not in _SAYING:
        return typed
    return tuple(word for word in typed if word not in _SAYING | _AROUND_SAYING)


# "Why did you stop sending updates?" wants them back. "Why dont you stop" does not.
_WHY_DID_IT_STOP = re.compile(r"(?<!\S)why (?:did|have|has|had) ")


def _says_stop(typed: tuple[str, ...]) -> bool:
    typed = _without_saying(typed)
    if _permits(typed) or _WHY_DID_IT_STOP.search(" ".join(typed)):
        return False
    words = tuple(meanings(list(typed)))
    for i, word in enumerate(words):
        before = words[i - 1] if i else ""
        # "Roko mat" is "don't stop". "Stop, mat bhejo" goes on after the "mat".
        keep_going = words[i + 1 :] in [("mat",), ("nahi",)]
        if word != "stop" or before in _NOT_A_REQUEST or keep_going:
            continue
        # A pincode next to STOP does not change what STOP means.
        rest = {w for w in (*words[:i], *words[i + 1 :]) if not w[1:].isdigit()}
        if not _is_place(typed) and (rest <= _ONLY_STOP or _is_sending(typed, rest)):
            return True
        about_messages = words[i + 1 : i + 2] in [("message",), ("call",)] or (
            _next_typed(typed) in _SENDING and "message" in rest
        )
        if about_messages and not (
            is_unknown(before) or "parcel" in rest or _is_limited(typed, words)
        ):
            return True
    return False


def _permits(typed: tuple[str, ...]) -> bool:
    """True for "you can stop, I will collect it", but not for "can you stop"."""
    said = " ".join(typed)
    return re.search(r"(?<!\S)(?:you|u) (?:can|may) (?:now )?stop$", said) is not None


def _next_typed(typed: tuple[str, ...]) -> str:
    """The word typed after the stop."""
    at = next(i for i, word in enumerate(typed) if meaning_of(word) == "stop")
    return typed[at + 1] if at + 1 < len(typed) else ""


def _is_place(typed: tuple[str, ...]) -> bool:
    at = next(i for i, word in enumerate(typed) if meaning_of(word) == "stop")
    return _next_typed(typed) in _PLACE_AFTER or (at > 0 and typed[at - 1] in _PLACE_BEFORE)


def _is_sending(typed: tuple[str, ...], rest: set[str]) -> bool:
    """True for "stop sending" and "stop disturbing me". "Stop sending it" is the parcel."""
    following = _next_typed(typed)
    if following in _BOTHERING:
        return rest <= _ONLY_STOP | {"waste"}
    return following in _SENDING and "it" not in typed and rest <= _ONLY_STOP | {"bring"}


def _single_meanings(typed: Sequence[str]) -> list[str]:
    """One meaning for each typed word, without joining phrases."""
    return [meaning_of(word) or f"?{word}" for word in typed]


def _is_limited(typed: Sequence[str], words: Sequence[str]) -> bool:
    return not (_ONLY_SOMETIMES.isdisjoint(words) and _WHILE.isdisjoint(typed)) or any(
        map(is_calendar, typed)
    )


# --- "band karo" ----------------------------------------------------------------------

_DO_IT = word_set("karo do dena")
_DONE = word_set("did kiya tha was mat nahi na hoga")


def _order(after: list[str]) -> list[str]:
    """The verb with the two words behind it. "Msgs band kardo, bahut ho gaya" goes on with why."""
    end = next((i + 1 for i, word in enumerate(after) if word in _DO_IT), 0)
    while after[end : end + 1] and after[end] in _DO_IT:
        end += 1
    return after[: end + 2]


def _says_band(typed: tuple[str, ...]) -> bool:
    """True for "message band karo". "Phone band tha" is a phone that was off."""
    typed = _without_saying(typed)
    words = _single_meanings(typed)
    if "band" not in words:
        return False
    at = words.index("band")
    if at and typed[at - 1] in ("phone", "mobile", "फोन"):
        # "phone band karna pada": they switched it off.
        return False
    after = words[at + 1 :]
    if _DO_IT.isdisjoint(after) or not _DONE.isdisjoint(_order(after)):
        return False
    rest = {word for word in (*words[:at], *after) if word != FILLER}
    if rest <= _ONLY_BAND:
        return True
    before = [word for word in words[:at] if word not in (FILLER, "karo", "dena")]
    about_messages = before[-1:] in (["message"], ["call"]) or (
        before[-1:] == ["send"] and "message" in rest
    )
    return about_messages and "parcel" not in rest and not _is_limited(typed, words)


# --- "no messages" --------------------------------------------------------------------

_CONTACT = word_set("message call")
_MORE = word_set(
    "more further other such please pls any anymore of these those this kind call calls or spam"
)
_NO_MORE = word_set("more further anymore please pls")
_AGAIN = word_set("again anymore")
_ARRIVED = word_set(
    "got get getting receive received receiving came come there have has had see seen find"
)
_BEFORE_MESSAGE = word_set("bring send want or never sure")
_ALSO_BEFORE_MESSAGE = word_set("keep dare ever even start continue koi kisi any aur कोई और")
_AFTER_MESSAGE = word_set("dont mat nosend notdo venam")
_WISH = word_set("want karo send")
_FORGET = word_set(
    "forget bhoolna bhulna bhoolo bhooliye bhuliye भूलना भूलो भूलिए marakadhinga மறக்காதீங்க"
)
_WISH_FOR_ONE = word_set("karo do send dena")
_BEFORE_MAT = word_set("now no stop sorry yes") | {FILLER}
_PLEASE = word_set("please pls plz kindly")
_BEFORE_NEVER = _PLEASE | word_set("i you u we should must to ok okay now no stop sir bhai so")


def _refuses_messages(typed: tuple[str, ...]) -> bool:
    """True for "don't message me" and "message mat karo", but not "message nahi aaya"."""
    words = _single_meanings(typed)
    if _CONTACT.isdisjoint(words) or _is_limited(typed, words) or not _WHY.isdisjoint(words):
        return False
    if not _FORGET.isdisjoint(typed):
        # "Message karna mat bhoolna": please do message me.
        return False
    for i, word in enumerate(words):
        if word == "message" and (_says_no_more(typed, i) or _says_dont(typed, words, i)):
            return True
        if word in _CONTACT and _says_never(typed, words, i):
            return True
        if word == "message" and _refused_after(words[i + 1 : _next_request(typed, words, i)]):
            return True
    return False


def _says_no_more(typed: tuple[str, ...], at: int) -> bool:
    """True for "no more messages please", but not for "no message came"."""
    before = typed[:at]
    if "no" not in before or not _ARRIVED.isdisjoint(typed):
        return False
    start = len(before) - 1 - before[::-1].index("no")
    between = set(before[start + 1 :])
    whole = typed in (("no", "messages"), ("no", "msgs"), ("no", "texts"))
    return between <= _MORE and (whole or not _NO_MORE.isdisjoint(typed))


def _between(words: Sequence[str], typed: Sequence[str]) -> bool:
    """True if nothing between the refusal and "message" gives it another object."""
    return all(
        word in _BEFORE_MESSAGE | _CONTACT | {FILLER, "do"} or said in _ALSO_BEFORE_MESSAGE
        for word, said in zip(words, typed, strict=True)
    )


def _says_dont(typed: tuple[str, ...], words: list[str], at: int) -> bool:
    for i in range(at - 1, -1, -1):
        between, said = words[i + 1 : at], typed[i + 1 : at]
        if words[i] == "want" and words[max(0, i - 1) : i] == ["nahi"] and _between(between, said):
            # "nahi chahiye aapke messages"
            return _WISH_FOR_ONE.isdisjoint(words[at + 1 :])
        # A "mat" later on belongs to the verb before it: "cancel mat karna, message karna".
        mat = words[i] == "mat" and set(words[:i]) <= _BEFORE_MAT
        please_not = words[i] == "not" and i > 0 and set(typed[:i]) <= _PLEASE
        if words[i] == "dont" or mat or please_not:
            if not _between(between, said):
                return False
            # "I don't want to message you" and "I don't get any messages" tell about me.
            told = "to" in said[-1:] and "want" in between
            return not told and ("want" in between or _ARRIVED.isdisjoint(said))
    return False


def _says_never(typed: tuple[str, ...], words: list[str], at: int) -> bool:
    if "never" not in words[:at]:
        return False
    i = words.index("never")
    said = typed[i + 1 : at]
    if not _between(words[i + 1 : at], said) or not _ARRIVED.isdisjoint(typed):
        return False
    if not set(typed[:i]) <= _BEFORE_NEVER:
        # "Delivery people never call me"
        return False
    # "You never message me" is a complaint.
    has_subject = i > 0 and typed[i - 1] in ("i", "you", "u", "we")
    return not has_subject or "want" in words or not _AGAIN.isdisjoint(typed[at:])


def _next_request(typed: tuple[str, ...], words: list[str], at: int) -> int:
    """Where "message karo" ends in "message karo ab late mat karna"."""
    for i in range(at + 2, len(typed)):
        if typed[i] in _JOINS and words[i - 1] in ("karo", "send"):
            return i
    return len(typed)


def _refused_after(after: list[str]) -> bool:
    """`after` is what follows "message", as in "message mat karo"."""
    after = [word for word in after if word not in (FILLER, "hai", "do")]
    if after[:1] == ["nahi"] or after[:1] == ["na"]:
        # "message nahi aaya" is a complaint, and "message karo na" is a wish.
        return bool(after[1:]) and after[1] in _WISH
    if after[:1] in (["karo"], ["send"]) and after[1:] in (["nahi"], ["nahi", "want"]):
        # "message karna nahi hai"
        return True
    for i, word in enumerate(after[:2]):
        if word in ("band", "stop"):
            # "Message band mat karna": please go on.
            return False
        if word in _AFTER_MESSAGE:
            # "Message me, don't call."
            wish = after[i + 1 :]
            if "call" in wish and _AFTER_MESSAGE.isdisjoint(wish):
                # "Message mat karna call karna"
                return False
            return wish[:1] not in (["call"], ["come"], ["aana"])
    return False


# --- "delete my number" ---------------------------------------------------------------

_BESIDE_NUMBER = _PLEASE | word_set("yes ok okay no now just sir madam bhai bhaiya haan ji हां जी")
_NUMBER = r"(?:(?:phone |mobile |whatsapp )?(?:number|nambar|no)|नंबर|நம்பரை|நம்பர்|எண்ணை)"
_DELETE_NUMBER = re.compile(
    rf"(?:mera|mere|my|मेरा|en|என்) {_NUMBER} (?:ko |को )?"
    r"(?:delete|remove|hata|hatao|हटा|हटाओ|डिलीट|neekkunga|நீக்குங்க|நீக்குங்கள்)"
    r"(?: (?:karo|kar do|kardo|do|dena|dijiye|kar dijiye|करो|कर दो|दो|दीजिए|कर दीजिए|pannunga))?"
    r"|take my number off(?: (?:your|the|this) list)?"
    rf"|(?:en|என்) {_NUMBER}(?: (?:list|listla|லிஸ்ட்ல|பட்டியலில்)(?: (?:irundhu|இருந்து))?)?"
    r" (?:eduthudunga|edunga|எடுத்துடுங்க|எடுத்திடுங்க|எடுங்க|நீக்கிடுங்க)"
)


def _wants_number_deleted(typed: tuple[str, ...]) -> bool:
    """True only if the sentence says nothing else."""
    rest = " ".join(word for word in typed if word not in _BESIDE_NUMBER)
    return _DELETE_NUMBER.fullmatch(rest) is not None
