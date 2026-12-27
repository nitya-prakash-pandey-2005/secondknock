""" "I never ordered this" is sometimes true. Sometimes the brother ordered it.

A message that says only who ordered the parcel settles nothing: the order is real, and whether
they want it is still our question. It counts only if the whole message says so. "My brother
ordered it but we don't want it" has a wish of its own, and the rules read that.
"""

import re

_SOFTLY = (
    r"(?:oh|ohh|ok|okay|yes|ya|yeah|haan|han|ha|ji|sorry|actually|no|sir|madam|i think|i guess"
    r"|maybe|may be|perhaps|probably|possibly|it seems|wait|acha|accha|achha|arre|are|shayad"
    r"|ho sakta hai|lagta hai|mujhe lagta hai|aama|ama|oru vela|हाँ|हां|जी|शायद|अच्छा|अरे"
    r"|हो सकता है|लगता है|ஆமா|ஒருவேளை|ஒரு வேளை|சாரி)"
)
_IT = (
    r"(?:it|this|that|the|order|parcel|item|product|package|thing"
    r"|online|for me|for us|for himself|for herself)"
)

_SOMEBODY = (
    r"(?:(?:(?:my|our|the|a) )?(?:(?:elder|younger|big|small|little) )?"
    r"(?:brother|bro|sister|wife|husband|son|daughter|mother|mom|mum|mummy|father|dad|papa"
    r"|cousin|uncle|aunt|aunty|nephew|niece|friend|roommate|flatmate|family|family member"
    r"|kid|kids|child|children|parents|(?:brother|sister|mother|father) in law)"
    r"|someone(?: else)?|somebody(?: else)?)"
    r"(?: (?:at|in|from) (?:(?:my|our|the) )?(?:home|house|family))?"
)
_ORDERED = r"(?:ordered|placed|bought|booked|purchased)"
_IN_ENGLISH = (
    rf"(?:{_SOMEBODY}|i|we|he|she|they)"
    rf" (?:(?:might|may|must|would|could|should) have |has |have |had )?(?:only )?{_ORDERED}"
    rf"(?: {_IT})*",
    rf"(?:i|we|he|she) did order(?: {_IT})*",
    rf"(?:it|this|that) (?:was|is|might be|may be) (?:{_ORDERED} by|for|from) {_SOMEBODY}",
    r"(?:(?:it|this|that) is |its |thats )?(?:my|our) (?:elder |younger )?"
    r"(?:brothers?|sisters?|wifes?|husbands?|sons?|daughters?|mothers?|moms?|fathers?|dads?"
    r"|friends?) (?:order|parcel)",
)

_FAMILY_IN_HINDI = (
    r"(?:(?:mere|meri|mera|hamare|hamari|apne|ghar (?:me|mein) (?:se )?) ?)?"
    r"(?:(?:chote|chhote|bade|choti|chhoti|badi) )?"
    r"(?:bhai|bhaiya|behen|behan|bahan|didi|wife|biwi|patni|husband|pati|mummy|mumma|maa|papa"
    r"|beta|bete|beti|dost|friend|brother|sister|son|bachche|bachcho|bacchon|bachchon|ghar walo"
    r"|ghar walon|gharwalo|gharwalon|kisi)"
)
_I_IN_HINDI = r"(?:maine|mene|meine|mai ne|main ne|humne|hamne|hum ne)"
_DID_IN_HINDI = (
    r"(?:(?:ye|yeh|isko|ise|online|parcel|saman) )*"
    r"(?:(?:order|book) (?:kiya|kia|kiye|kara|kari|diya|kar diya|kr diya|kiya hua)"
    r"|mangwaya|mangvaya|mangaya|mangwayi|mangayi|manga liya|kharida|khareeda)"
    r"(?: (?:tha|thi|hai|h|he|hoga|hogi|honge))?"
)
_IN_HINDI = (
    rf"(?:{_FAMILY_IN_HINDI} ne|{_I_IN_HINDI})(?: (?:hi|to|toh))? {_DID_IN_HINDI}",
    r"(?:(?:(?:मेरे|मेरी|हमारे|हमारी|अपने) )?(?:(?:छोटे|बड़े|छोटी|बड़ी) )?"
    r"(?:भाई|भैया|बहन|दीदी|पत्नी|बीवी|वाइफ|पति|मम्मी|माँ|मां|पापा|बेटे|बेटी|दोस्त|बच्चों"
    r"|घर वालों|घरवालों|किसी) ने|मैंने|मैने|हमने)(?: (?:ही|तो))?"
    r"(?: (?:ये|यह|इसे|ऑनलाइन))*"
    r" (?:(?:ऑर्डर|आर्डर|ओर्डर|बुक) (?:किया|करा|दिया|कर दिया)|मंगवाया|मँगवाया|मंगाया|मँगाया|खरीदा)"
    r"(?: (?:था|है|होगा))?",
)

_DID_IN_TAMIL = (
    r"(?:pannan|pannaan|panan|pannanga|pannaanga|pannunaanga|pannunanga|panninanga|pannaru"
    r"|panninan|pannunan|panna|pannirukan|pannirukkan|pannirukanga|pannirukkanga|pannirukaru"
    r"|panniruppan|pannirupan|panniruppanga|pannirupanga|pannen|pannunen|panninen|panniruken"
    r"|pannirukken|pannom|pottan|pottanga|potten|potaanga|senjan|senjanga|senjen)"
)
_IN_TAMIL = (
    r"(?:(?:(?:en|enga|ennoda|yen) )?(?:thambi|thambhi|tambi|anna|annan|akka|thangachi|thangai"
    r"|amma|appa|wife|husband|manaivi|veetukarar|payyan|paiyan|ponnu|magan|magal|friend|brother"
    r"|sister|veetla)|naan|nan|naanga|yaaro|yaro)(?: (?:than|dhan|thaan|dhaan|thaa))?"
    rf"(?: (?:idha|itha|idhu|online(?: la)?))* (?:order|book) {_DID_IN_TAMIL}",
    r"(?:(?:(?:என்|எங்க|என்னோட|எங்கள்) )?(?:தம்பி|அண்ணன்|அண்ணா|அக்கா|தங்கச்சி|தங்கை|அம்மா|அப்பா"
    r"|மனைவி|வைஃப்|கணவர்|ஹஸ்பண்ட்|பையன்|பொண்ணு|மகன்|மகள்|ஃப்ரெண்ட்|நண்பன்|வீட்ல|வீட்டுல)"
    r"|நான்|நாங்க|யாரோ)(?: (?:தான்|தா))?(?: (?:இத|இதை|இது|ஆன்லைன்ல))*"
    r" (?:ஆர்டர்|ஆடர்|ஆர்டர|புக்) (?:பண்ணான்|பண்ணினான்|பண்ணுனான்|பண்ணாங்க|பண்ணினாங்க|பண்ணுனாங்க"
    r"|பண்ணாரு|பண்ணினார்|பண்ணா|பண்ணினா|பண்ணியிருக்கான்|பண்ணிருக்கான்|பண்ணியிருக்காங்க"
    r"|பண்ணிருக்காங்க|பண்ணியிருப்பான்|பண்ணிருப்பான்|பண்ணியிருப்பாங்க|பண்ணிருப்பாங்க"
    r"|பண்ணேன்|பண்ணினேன்|பண்ணுனேன்|பண்ணியிருக்கேன்|பண்ணிருக்கேன்|பண்ணோம்|போட்டான்|போட்டாங்க"
    r"|போட்டேன்|செஞ்சான்|செஞ்சாங்க|செய்தான்|செய்தார்|செய்தேன்)",
)

# "Not I, my brother ordered it", and the same behind it: "bhai ne order kiya tha, maine nahi".
_NOT_I = (
    r"(?:(?:it |this )?(?:was |is )?(?:not|wasnt|isnt) (?:me|i|mine)"
    r"|(?:maine|mene|meine|humne|hamne) (?:nahi|nahin|nai|nhi)(?: (?:kiya|kia)(?: (?:tha|hai))?)?"
    r"|(?:मैंने|मैने|हमने) (?:नहीं|नही)(?: किया(?: (?:था|है))?)?"
    r"|(?:naan|nan) (?:illa|illai|pannala|pannale)|நான் (?:இல்ல|இல்லை|பண்ணல|பண்ணலை))"
)
_BUT = r"(?:but|balki|par|lekin|बल्कि|पर|लेकिन|aana|ஆனா)"
# Then "did it" is enough: "maine nahi, bhai ne kiya tha".
_SOMEBODY_ELSE_DID = (
    rf"{_SOMEBODY} (?:did|has|{_ORDERED})(?: {_IT})*",
    rf"{_FAMILY_IN_HINDI} ne(?: (?:hi|to|toh))? (?:kiya|kia)(?: (?:tha|hai|h|he|hoga))?",
    r"(?:(?:मेरे|मेरी|हमारे|हमारी) )?(?:(?:छोटे|बड़े|छोटी|बड़ी) )?(?:भाई|भैया|बहन|दीदी|पत्नी|बीवी|वाइफ|पति"
    r"|मम्मी|माँ|मां|पापा|बेटे|बेटी|दोस्त|बच्चों|किसी) ने(?: (?:ही|तो))? किया(?: (?:था|है|होगा))?",
)
_WHO = f"(?:{'|'.join((*_IN_ENGLISH, *_IN_HINDI, *_IN_TAMIL))})"
_ELSE = f"(?:{'|'.join(_SOMEBODY_ELSE_DID)})"
_SAYS_WHO = re.compile(rf"(?:{_SOFTLY} )*{_WHO}(?: {_SOFTLY})*")
_SAYS_NOT_I = re.compile(
    rf"(?:{_SOFTLY} )*(?:{_NOT_I} (?:{_BUT} )?(?:{_WHO}|{_ELSE})|{_WHO} {_NOT_I})(?: {_SOFTLY})*"
)


def says_who_ordered(sentence: str) -> bool:
    """`sentence` is folded and has one space between its words."""
    return _SAYS_WHO.fullmatch(sentence) is not None or says_somebody_else_did(sentence)


def says_somebody_else_did(sentence: str) -> bool:
    """ "Maine nahi, mere bhai ne order kiya tha": this "not" is no answer to our question."""
    return _SAYS_NOT_I.fullmatch(sentence) is not None
