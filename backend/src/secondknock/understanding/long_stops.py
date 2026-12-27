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
    """contacting|messaging|texting|txting|spamming|pinging|whatsapping|bombarding|flooding|msging
    messaging to|writing to|writing me|writing us|sending messages to|sending msgs to
    sending texts to"""
)
_END = _any("stop|cease|quit|end|halt|discontinue|refrain from|desist from")
_GET_THEM = _any("getting|receiving|sending|reading|seeing")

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
    # "I am not interested in your messages", "stop bugging me with your messages"
    rf"(?:not|no longer) interested in (?:{_GET_THEM} )?{_MESSAGES}",
    rf"{_END} \w+ing (?:\w+ ){{0,3}}?(?:with|by|through) (?:{_GET_THEM} )?{_MESSAGES}",
    # "Please ensure no more messages come", "I said no messages", "I request you not to text me"
    rf"(?:ensure|make sure|see to it|see)(?: that)? no {_MORE_MESSAGES}",
    rf"(?:^|(?:i|we) (?:have |had |already |just |clearly )*)(?:said|told|asked)"
    rf"(?: (?:you|u|already|before|many times|times))* no {_MESSAGES}",
    r"(?:request|requesting|requested|ask|asked|asking|told|telling|tell|warning|want|advise)"
    r" (?:you|u|your (?:company|team)) (?:to )?not (?:to )?"
    r"(?:message|msg|text|whatsapp|contact|write)"
    r"(?: (?:me|us|again|anymore|here|on this number|this number))+",
)
_KEEP_ON = _one_of(
    r"(?:dont|not|never|didnt) (?:\w+ )?(?:stop|cease|quit|end|cancel|turn|switch|shut|disable|mute"
    r"|deactivate|pause|block|discontinue|revoke|withdraw)"
)

# "No further messages", as an order. "No more messages came" tells a story.
_NO_MORE = _one_of(rf"no {_MORE_MESSAGES}")
_TOLD_BEFORE = _one_of(
    _any("got|get|getting|received|receive|receiving|came|come|there|have|had|has|see|saw|seen")
)
_TOLD_AFTER = _one_of(
    r"^(?:came|come|coming|received|arrived|since|yet|till|until|from (?:him|her|them|the)|were"
    r"|was|have|has|had|after (?!this|that|it))"
)

# --- other ways to say it --------------------------------------------------------------

# Only what is sent again and again: "cancel delivery, message me" is about the parcel.
_MANY_OF_THEM = _any(
    """messages|msgs|mssgs|texts|text messages|smses|sms|whatsapps|notification|notifications
    updates|alerts|reminders|communications|emails"""
)
_TO_ME = r"(?:(?:to )?(?:me|us|this number|my number|here))"
_AT_THE_END = (
    r"(?: (?:again|anymore|ever|please|pls|plz|now|ok|okay|thanks|bro|bhai|sir|immediately))*$"
)
_LEAVE = _any(
    """permission|permision|consent|ijazat|ijaazat|izazat|anumati|अनुमति|इजाजत|इजाज़त|परमिशन|सहमति"""
)
_HINDI_NOT = _any("nahi|nahin|nhi|nai|नहीं|नही")
_WRITE_US = (
    _any("message|messages|msg|sms|whatsapp|contact|मैसेज|मेसेज|संदेश|संपर्क")
    + " "
    + _any("karne|krne|bhejne|करने|भेजने")
)
_OTHER_WAYS = _one_of(
    # "Dont bother texting me", "do not disturb me with texts"
    rf"(?:dont|never) (?:bother|keep|start|try|continue) {_WRITING}(?: {_ME})?",
    r"(?:dont|never) (?:bother|disturb|trouble|irritate|annoy|harass|spam) (?:me |us )?"
    rf"(?:with|by) (?:{_GET_THEM} )?{_MESSAGES}",
    # "Do not send me anything on whatsapp", "let this be the last message"
    r"(?:dont|never) send (?:me|us) anything (?:else )?"
    r"(?:again|anymore|here|(?:on|to|over) (?:whatsapp|this number|my number|my phone))",
    rf"(?:let this|this (?:should|must|better)) be (?:the|your) (?:last|final) {_MESSAGE}",
    # "Turn off notifications", "cancel these messages", "enough with the texts"
    rf"(?:turn off|switch off|disable|deactivate|mute|cancel|pause|block|end) (?:{_KINDS} ){{0,3}}"
    rf"(?:{_MANY_OF_THEM})",
    rf"(?:turn|switch|shut) (?:{_KINDS} ){{0,3}}(?:{_MANY_OF_THEM}|this|these) off",
    rf"enough (?:with|of) (?:{_KINDS} ){{0,3}}(?:{_MANY_OF_THEM})",
    r"(?:cancel|end|stop) (?:my|this|the) (?:\w+ )?subscription(?= (?:to|of|for) |$)",
    # "Don't write to me again"
    rf"(?:dont|never) (?:ever )?(?:write|reply) (?:{_TO_ME}|again|anymore){_AT_THE_END}",
    rf"(?:stop|quit) sending (?:me|us)(?: (?:this|these|such|all|your|any))?"
    rf"(?: (?:stuff|things|junk|crap|rubbish|nonsense|anything))?{_AT_THE_END}",
    # The law calls it consent
    r"(?:revoke|withdraw|revoking|withdrawing|take back|taking back|cancel)"
    r" (?:(?:my|the|all|any) )*(?:consent|permission)",
    r"(?:consent|permission) (?:(?:is|has been|was|now) )*(?:withdrawn|revoked|cancelled)",
    rf"(?:dont|not|never|didnt|no longer) (?:(?:give|gave|given|have|had|you|my|any) )*"
    rf"(?:consent|permission|agree)(?: \w+){{0,4}}? (?:{_MESSAGE}|{_WRITING}|contact|text)",
    # "Aapko message karne ki permission nahi hai"
    rf"{_WRITE_US} (?:ki|की) (?:\S+ ){{0,2}}?{_LEAVE} {_HINDI_NOT}",
    rf"{_LEAVE} {_HINDI_NOT} (?:\S+ ){{0,3}}?{_WRITE_US}",
    rf"{_LEAVE} {_any('wapas|vapas|waapas|वापस')}",
    # "How do I make this stop"
    rf"^how (?:do|can|could) (?:i|we) (?:make|get) (?:this|it|them|these|the)(?: {_MESSAGE})?"
    r" (?:to )?stop$",
)
# What a "cancel" beside a STOP can be about, other than the order.
_CANCELLED = _one_of(
    rf"cancel (?:{_KINDS} ){{0,3}}(?:{_MANY_OF_THEM})",
    rf"cancel (?:my|this|the) (?:\w+ )?subscription(?: (?:to|of|for) {_MESSAGES})?",
    r"cancel (?:(?:my|the|all|any) )*(?:consent|permission)",
    rf"(?:{_MESSAGE}|{_any('मैसेज|मेसेज|संदेश')}) {_any('cancel|कैंसल|कैंसिल')}"
    rf" {_any('karo|kar do|kardo|kar dijiye|kijiye|करो|कर दो|कीजिए|कर दीजिए')}",
)
_WHOLE = re.compile(
    r"(?:(?:please|pls|plz|kindly|just) )*"
    r"(?:quit|cease|desist|discontinue|end|mute (?:this|these|it)"
    r"|(?:remove|delete|erase|block) (?:this |the )?(?:number|num|contact)"
    rf"(?: (?:from|off) (?:\w+ ){{0,3}}{_any('list|database|system|records')})?){_AT_THE_END}"
)
# "Why don't you stop messaging me" asks for it, and "why did you stop" does not.
_WHY_NOT = re.compile(
    r"^why (?:dont|wont|cant|not) (?:(?:you|u|we|just|please) )*(?=(?:stop|quit) )"
)
# "Roz roz msg aate hai, band karo" in one breath: the reason, and then the order.
_KEEPS_COMING = _any(
    """aate|aata|aati|aa rahe|aa raha|aa rahi|bhejte|bhejta|bhej rahe|bhej raha|bhejte rehte|karte
    kar rahe|kar raha|karoge|bhejoge|karenge|bhejenge|करोगे|भेजोगे|करेंगे|भेजेंगे|kyu|kyun|kyo
    आते|आता|आ रहे|आ रहा|भेजते|भेज रहे|भेज रहा|करते|कर रहे|कर रहा"""
)
_IS = _any("ho|hai|hain|h|raho|हो|है|हैं")
_STOP_IT = (
    _any("band|bandh|bas|stop|बंद|बस|स्टॉप")
    + " "
    + _any(
        """karo|kar do|kardo|kar dijiye|kijiye|karein|kare|karna|kar dena
        करो|कर दो|कर दीजिए|कीजिए|करें|करना|कर देना"""
    )
)
_THIS = _any(
    """ye|yeh|sab|ab|abhi|please|pls|plz|yaar|bhai|sir|na|turant|inhe|inko|isko|isse
    ये|यह|सब|अब|अभी|प्लीज|यार|भाई|सर|इन्हें|इनको|इसको|इसे"""
)
_SO_STOP_IT = _one_of(
    rf"{_any('message|messages|msg|msgs|sms|मैसेज|मेसेज|संदेश')} (?:\S+ ){{0,3}}?{_KEEPS_COMING}"
    rf"(?: {_IS})?(?: {_THIS}){{0,3}} {_STOP_IT}(?: (?:{_THIS}|{_IS})){{0,4}}$",
    r"(?:msg|msgs|message|messages|மெசேஜ்) (?:\S+ ){0,2}?(?:anupp?u?r\S+|varudh?u|pann?u?r\S+"
    r"|அனுப்புறீங்க|அனுப்பறீங்க|வருது|பண்றீங்க) (?:niruth?t?h?unga|stop pannunga|நிறுத்துங்க)$",
)
# "If you message me again I will complain"
_ONCE_MORE = _one_of(
    r"if (?:you|u|i|anyone|someone) (?:(?:ever|still|keep|dare|get|receive|see) )*(?:to )?"
    rf"(?:{_WRITING}|message|text|msg|contact|write|whatsapp|call|ping|one more|another|any"
    r"|send (?:me )?(?:one more|another|any|more))"
    rf"(?: \w+){{0,4}}? (?:again|anymore|once more|{_MESSAGE})"
)
# "Ab msg kiya to police complaint karunga", "innoru msg vandha complaint pannuven"
_IF_MORE_COMES = _one_of(
    rf"(?:{_MESSAGE}|{_any('मैसेज|मेसेज|संदेश')}) {_any('kiya|kia|kiye|aaya|aya|aaye|bheja|bheje')}"
    r" (?:to|toh)",
    rf"{_any('मैसेज|मेसेज|संदेश')} {_any('किया|किये|आया|आए|भेजा|भेजे')} तो",
    rf"(?:{_MESSAGE}|மெசேஜ்) (?:vandha|vandhal|anup+ina|pan+ina|வந்தா|வந்தால்|அனுப்பினா|பண்ணினா)",
    # "I will block this number if these messages don't stop"
    rf"if {_MESSAGES} (?:dont|doesnt|wont|will not|does not|are not) (?:stop|end|stopped)",
)
_THREAT = _one_of(
    _any(
        "report|complain|complaint|block|blocking|reporting|sue|police|legal|court|consumer|cyber"
        "|cybercrime|fir|trai|शिकायत|पुलिस|ब्लॉक|कंप्लेंट|रिपोर्ट|கம்ப்ளைன்ட்|புகார்|போலீஸ்|பிளாக்"
    )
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
    rf"(?:{_DELETE}|take|leave|keep|get) (?:me|us|my|my (?:\w+ ){{0,2}}?(?:{_NUMBER}|{_DATA}))"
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
    rf"{_MANY}(?: \w+){{0,4}}? {_MESSAGE}",
    rf"{_MESSAGE}(?: \w+){{0,4}}? {_MANY}",
    "spamming|spam",
    # "Aapke msg se pareshan hu, mat bhejo"
    rf"{_any('message|messages|msg|msgs|sms|मैसेज|मेसेज|संदेश')} (?:se|से) (?:\S+ ){{0,3}}?"
    rf"{_any('pareshan|paresan|tang|irritate|disturb|परेशान|तंग')}",
)
_AT_ONCE = _any(
    """immediately|permanently|now|already|right now|at once|please|pls|plz|for good|forever|asap
    right away|completely|altogether|it|them|this|these|that|bro|bruh|man|dude|yaar|bhai|sir|all
    of it|of them|of this|from now on|just|ok|okay|thanks|thank you"""
)
_ASKING = _any("please|pls|plz|you|must|just|they|should|yaar|bro|now|so")
_END_THEM = re.compile(
    rf"(?:^|(?<!\S)(?:{_MESSAGE}|{_ASKING}|from (?:you|u|your|ur) (?:side|end|company)) )"
    rf"(?:stop|cease|quit|end)(?: {_AT_ONCE})*$"
    rf"|^(?:{_THIS} )*{_any('mat|mt|na|मत|न')}"
    rf" {_any('bhejo|bhejiye|bhejna|karo|karna|kariye|भेजो|भेजिए|भेजना|करो|करना|करिए')}"
    rf"(?: {_THIS})*$"
)
_ASKS = frozenset({"if", "unless", "when", "will", "did", "why", "how", "what"})


# "Msg aaya to block 4 me bhejo", "msg vandha police station kitta vaanga": a place.
_BLOCK_OR_STATION = _one_of(
    r"(?:block|ब्लॉक|பிளாக்) (?:[a-tv-z]|\d+|no|number|me|mein|ke|ka|में|के|la|kitta)",
    r"\w block",
    r"(?:police|पुलिस|போலீஸ்|court|consumer) (?:station|chowki|colony|lines?|quarters?|road|ke|ka"
    r"|स्टेशन|चौकी|कॉलोनी|लाइन|के|ஸ்டேஷன்|காலனி)",
)


def names_a_long_stop(words: tuple[str, ...]) -> bool:
    """`words` is one sentence with "do not" written as "dont"."""
    said = " ".join(words)
    if asks_why_not := _WHY_NOT.search(said):
        said = said[asks_why_not.end() :]
        words = tuple(said.split())
    if not words or (words[0] in _ASKS and not said.startswith("how ")) or "if" in words:
        return False
    if _WHOLE.fullmatch(said) or _OTHER_WAYS.search(said) or _SO_STOP_IT.search(said):
        return _KEEP_ON.search(said) is None
    if words[0] == "how":
        return False
    if _NO_LONGER.search(said):
        return _KEEP_ON.search(said) is None
    if no_more := _NO_MORE.search(said):
        before, after = said[: no_more.start()], said[no_more.end() :].strip()
        return not _TOLD_BEFORE.search(before) and not _TOLD_AFTER.search(after)
    return _DELETES.search(said) is not None and _IS_REPLACED.search(said) is None


def without_cancelled_messages(said: str) -> str:
    """Leaves "cancel" in "cancel the order", and takes it out of "cancel these messages"."""
    return _CANCELLED.sub(" ", said).strip()


def warns_us(words: tuple[str, ...]) -> bool:
    """ "If you text me again I will complain" """
    said = " ".join(words)
    if _THREAT.search(said) is None or _BLOCK_OR_STATION.search(said):
        return False
    return _ONCE_MORE.search(said) is not None or _IF_MORE_COMES.search(said) is not None


# "Tell nobody" is not in it: a no sign beside "messages" is a STOP, and alone it may be a no.
_SIGNS = re.compile(r"[🛑⛔]")
_NO_SIGNS = re.compile(r"[🚫❌🛑⛔]")
_LETTERS = re.compile(r"[^\W_]")


def shows_a_stop_sign(text: str, words: tuple[str, ...]) -> bool:
    """A stop sign and no word at all, or a no sign with "messages"."""
    if not _LETTERS.search(text):
        return _SIGNS.search(text) is not None
    return (
        _NO_SIGNS.search(text) is not None and re.fullmatch(_MESSAGES, " ".join(words)) is not None
    )


def has_enough_of_us(parts: tuple[tuple[str, ...], ...]) -> bool:
    """ "Enough msgs already, stop them now": the reason and the STOP may be two sentences."""
    said = [" ".join(words) for words in parts if words]
    return any(map(_TOO_MANY.search, said)) and any(map(_END_THEM.search, said))
