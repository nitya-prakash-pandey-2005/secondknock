"""Ways to say STOP, built from parts: a word for our messages, and a way of refusing them.

Every mix must be a STOP, also behind a yes. The look-alikes use the same words and must never block
anybody. All of it was invented for this file. Each test collects what went wrong in one list,
because there are thousands of mixes.
"""

from itertools import product

import pytest

from secondknock.understanding.optout import is_opt_out

HINGLISH = """
    message|msg|messages|msgs|sms|whatsapp|msg wsg|message vessage|text|whatsapp message
    updates|notification|reminder|call ya message|ye message|aapke message|itne message
    koi message|koi bhi message
    """
HINGLISH_REFUSED = """
    mat bhejna|mat bhejo|mat bhejiye|mat bhejiyega|mat karna|mat karo|mat kariye
    mat kijiye|mat dena|mat daalna|mat dalna|na bhejein|na bheje|na karein|na kare
    na bhejo|nahi chahiye|nahi chahie|nhi chahiye|nahi aana chahiye|nahi aane chahiye
    nai mangta|band karo|band kar do|band kar dena|band kardo|band karein|band kijiye
    band kar dijiye|band karwa do|bhejna band karo|bhejna band kar do|karna band karo
    rok do|roko|rokiye|bhejne ki zarurat nahi|ki zarurat nahi hai|mat aane do
    mat bhejte raho
    """

HINGLISH_NUMBER = """
    mera number|mere number ko|mera no|mera nambar|mera mobile number|is number ko
    """
HINGLISH_NUMBER_REFUSED = """
    hata do|hatao|hata dena|hata dijiye|nikal do|nikaal do|nikal dena|nikalo|delete karo
    delete kar do|delete kardo|remove karo|remove kar do|list se hata do
    list se nikal do|apni list se hata do|apni list se nikal do
    apne list se delete kar do|block kar do|unsubscribe kar do
    """

HINDI = """
    मैसेज|मेसेज|मैसेजेस|संदेश|एसएमएस|व्हाट्सएप|वॉट्सऐप|मैसेज वैसेज|नोटिफिकेशन|ये मैसेज
    आपके मैसेज|इतने मैसेज|कोई मैसेज|कोई भी मैसेज
    """
HINDI_REFUSED = """
    मत भेजना|मत भेजो|मत भेजिए|मत भेजिएगा|मत करना|मत करो|मत कीजिए|मत करिए|मत डालना
    मत देना|न भेजें|ना भेजें|न भेजो|न करें|ना करें|नहीं चाहिए|नही चाहिए|नहीं आना चाहिए
    नहीं आने चाहिए|बंद करो|बंद कर दो|बंद कर देना|बंद करें|बंद कीजिए|बंद कर दीजिए
    भेजना बंद करो|भेजना बंद कर दो|भेजना बंद करें|करना बंद करो|रोक दो|रोको|रोकिए
    की जरूरत नहीं|भेजने की जरूरत नहीं
    """

HINDI_NUMBER = """
    मेरा नंबर|मेरे नंबर को|मेरा नम्बर|मेरा मोबाइल नंबर
    """
HINDI_NUMBER_REFUSED = """
    हटा दो|हटाओ|हटा देना|हटा दीजिए|निकाल दो|निकाल देना|निकालो|डिलीट करो|डिलीट कर दो
    लिस्ट से हटा दो|लिस्ट से निकाल दो|अपनी लिस्ट से हटा दो|अपनी लिस्ट से निकाल दो
    सूची से हटा दें
    """

TAMIL = """
    மெசேஜ்|மெஸேஜ்|மெசேஜ|மெசேஜஸ்|எஸ்எம்எஸ்|வாட்ஸ்அப்|வாட்ஸ்அப் மெசேஜ்|குறுஞ்செய்தி|செய்தி
    இந்த மெசேஜ்|எந்த மெசேஜும்|உங்க மெசேஜ்
    """
TAMIL_REFUSED = """
    அனுப்பாதீங்க|அனுப்பாதீர்கள்|அனுப்பாதே|அனுப்ப வேண்டாம்|அனுப்ப வேணாம்|அனுப்பவேண்டாம்
    பண்ணாதீங்க|பண்ணாதே|பண்ண வேண்டாம்|பண்ண வேணாம்|வேண்டாம்|வேணாம்|வேணாங்க|வரக்கூடாது
    வர வேண்டாம்|வர வேணாம்|நிறுத்துங்க|நிறுத்துங்கள்|நிறுத்திடுங்க|நிறுத்தவும்
    அனுப்புறத நிறுத்துங்க|அனுப்புவதை நிறுத்துங்கள்|போடாதீங்க|ஸ்டாப் பண்ணுங்க
    """

TAMIL_NUMBER = """
    என் நம்பர்|என் நம்பரை|என்னோட நம்பரை|என் நம்பர|என் எண்ணை
    """
TAMIL_NUMBER_REFUSED = """
    எடுத்துடுங்க|எடுத்திருங்க|எடுங்க|நீக்குங்க|நீக்கிடுங்க|நீக்கவும்|நீக்கி விடுங்கள்
    டெலிட் பண்ணுங்க|டெலிட் பண்ணிடுங்க|ரிமூவ் பண்ணுங்க|லிஸ்ட்ல இருந்து எடுத்துடுங்க
    லிஸ்ட்ல இருந்து நீக்குங்க|உங்க லிஸ்ட்ல இருந்து எடுத்துடுங்க
    உங்க லிஸ்ட்ல இருந்து நீக்கிடுங்க
    """

ROMAN_TAMIL = """
    message|msg|messages|msgs|sms|whatsapp|whatsapp message|text|indha message
    endha messageum|unga message
    """
ROMAN_TAMIL_REFUSED = """
    anupadhinga|anupadheenga|anuppadhinga|anupadha|anupathinga|anupaadhinga|anupa vendam
    anupa venam|anuppa vendam|pannadhinga|pannadheenga|pannathinga|pannadha|panna vendam
    panna venam|vendam|venam|venaam|vendaam|vara koodadhu|vara vendam|niruthunga
    niruthidunga|nirutthunga|stop pannunga|stop pannidunga|podadhinga
    """

ROMAN_TAMIL_NUMBER = """
    en number|en numbera|ennoda number|en numbarai
    """
ROMAN_TAMIL_NUMBER_REFUSED = """
    eduthudunga|eduthrunga|edunga|delete pannunga|delete pannidunga|remove pannunga
    remove pannidunga|neekkunga|list la irundhu eduthudunga|listla irundhu eduthudunga
    unga list la irundhu eduthudunga|unga listla irundhu remove pannunga
    """

ENGLISH = """
    message|messages|msgs|texts|whatsapp messages|sms|updates|notifications|reminders
    """
ENGLISH_REFUSED = """
    stop sending {}|stop these {}|no more {}|no more {} please|dont send me {}
    do not send {} again|please stop all {}|i dont want {}|i dont want any more {}
    i do not want your {}|cease all {}|quit sending {}|never send me {} again
    kindly stop {}
    """

ENGLISH_NUMBER = """
    my number|my no|my contact|my phone number
    """
ENGLISH_NUMBER_REFUSED = """
    remove {}|delete {}|take {} off your list|remove {} from your list|take {} off
    please remove {} from your system|delete {} from your records|unsubscribe {}
    opt {} out|block {}
    """

BEFORE = """
    yes|haan|theek hai|kal shaam|kal aana|gate|signal|bus stand|ghar|phone
    driver ko bolo|usko bol do|pehle call karo|message karo|call me|हाँ|कल आना|घर
    पहले कॉल करो|seri|call pannunga|வாங்க|naalaiku vaanga
    """
JOINS = """
    but|and then|then|and|now|par|lekin|aur|phir|bas|ab|पर|लेकिन|और|फिर|बस|अब|apram|aana
    inime|அப்புறம்|ஆனா|இனிமே
    """
NO_STOP = """
    message karna|message me first|call karna|message nahi aaya|koi message nahi mila
    call before coming|stop at the gate|bus stop ke paas aana|stop near the shop
    message karna mat bhoolna|message karo, late mat karna|driver ko message mat karna
    10 baje se pehle call mat karna|raat ko message mat karna
    call mat karna, message karo|do not call my wife|don't stop|you can stop trying
    मैसेज करना|मैसेज नहीं आया|कॉल करना|रात को कॉल मत करना|message pannunga|call pannunga
    message varala|மெசேஜ் பண்ணுங்க|மெசேஜ் வரல|bell mat bajana|der mat karna
    cancel mat karna|bhoolna mat|late mat karna|parcel wapas mat bhejna
    money nahi chahiye|bag nahi chahiye
    """
NO_STOP_ALONE = """
    no message|no message yet|no message came|update nahi chahiye|update mat karo
    address update mat karo|mera number note karo|mera number change karo
    mera number badal do|mera number hata do aur naya number likho
    remove my number and add the new one, new number is with my wife|old number hata do
    purana number hata do|driver ka number delete karo|mera order hata do
    parcel list se hata do|mera number galat hai|block C, 4th floor|road block hai
    mera number le lo|message mil gaya|message nahi aana tha kya|message nahi aaya
    koi message nahi mila|message bhejo na|message karo na|message kar do|message bhejna
    whatsapp karo|whatsapp pe bhejo|raat ko message mat karna|kal message mat karna
    10 baje se pehle message mat karna|meri biwi ko message mat karna
    driver ko message mat karna|call mat karna|call mat karna message karna
    message mat karna call karna|der mat karna|parcel mat bhejna|kal mat bhejna
    aaj mat aana|cash nahi chahiye|bag nahi chahiye|delivery band karo|order band karo
    bell band hai|phone band tha|stop near the gate|stop the car near gate|bus stop
    मेरा नंबर नोट करो|मेरा नंबर बदल दो|मैसेज नहीं आया|मैसेज करो ना|रात को मैसेज मत करना
    पार्सल मत भेजना|कल मत भेजना|கால் பண்ணாதீங்க|நாளைக்கு அனுப்பாதீங்க
    பார்சல் அனுப்பாதீங்க|மெசேஜ் வரல|மெசேஜ் பண்ணுங்க|என் நம்பர் மாத்துங்க
    parcel anupadhinga|message varala|naalaiku anupadhinga|en number maathunga
    remove the item|delete my order|block my card|no texts received
    i dont want the parcel|stop at my number 12 house
    """


def phrases(table: str) -> list[str]:
    lines = "|".join(line.strip() for line in table.strip().splitlines())
    return lines.split("|")


MIXES = [
    (HINGLISH, HINGLISH_REFUSED, ["", "ab ", "aage se ", "dobara "], "haan bhej do par "),
    (HINGLISH_NUMBER, HINGLISH_NUMBER_REFUSED, ["", "please "], "theek hai, bas "),
    (HINDI, HINDI_REFUSED, ["", "अब ", "आगे से ", "दोबारा "], "हाँ कल शाम ठीक है पर "),
    (HINDI_NUMBER, HINDI_NUMBER_REFUSED, ["", "प्लीज "], "ठीक है, फिर "),
    (TAMIL, TAMIL_REFUSED, ["", "இனிமே ", "தயவுசெய்து "], "சரி அப்புறம் "),
    (TAMIL_NUMBER, TAMIL_NUMBER_REFUSED, ["", "இனி "], "சரி அனுப்புங்க, "),
    (ROMAN_TAMIL, ROMAN_TAMIL_REFUSED, ["", "inime "], "seri apram "),
    (ROMAN_TAMIL_NUMBER, ROMAN_TAMIL_NUMBER_REFUSED, ["", "please "], "seri aana "),
]
ENGLISH_MIXES = [(ENGLISH, ENGLISH_REFUSED), (ENGLISH_NUMBER, ENGLISH_NUMBER_REFUSED)]


@pytest.mark.parametrize(("things", "refusals", "leads", "yes"), MIXES)
def test_every_mix_is_a_stop(things: str, refusals: str, leads: list[str], yes: str) -> None:
    mixes = [
        f"{lead}{thing} {refusal}"
        for lead, thing, refusal in product([*leads, yes], phrases(things), phrases(refusals))
    ]
    assert len(mixes) >= 100
    assert [text for text in mixes if not is_opt_out(text)] == []


@pytest.mark.parametrize(("things", "refusals"), ENGLISH_MIXES)
def test_every_english_mix_is_a_stop(things: str, refusals: str) -> None:
    mixes = [
        lead + refusal.format(thing)
        for lead, thing, refusal in product(
            ["", "please ", "yes book it, but "], phrases(things), phrases(refusals)
        )
    ]
    assert [text for text in mixes if not is_opt_out(text)] == []


@pytest.mark.parametrize("before", phrases(BEFORE))
def test_no_look_alike_blocks_a_customer(before: str) -> None:
    mixes = [f"{before} {join} {text}" for join, text in product(phrases(JOINS), phrases(NO_STOP))]
    assert [text for text in mixes if is_opt_out(text)] == []


@pytest.mark.parametrize("text", phrases(NO_STOP) + phrases(NO_STOP_ALONE))
def test_a_look_alike_alone_blocks_nobody(text: str) -> None:
    assert not is_opt_out(text)


@pytest.mark.parametrize(
    "text",
    phrases("""
    mera naam list se hata do|apni list se mera naam hata do|मेरा नाम लिस्ट से हटा दो
    is number par message mat karo|mujhse contact mat karo|मुझसे संपर्क मत करो
    என்னை தொடர்பு கொள்ள வேண்டாம்|இந்த நம்பருக்கு மெசேஜ் பண்ணாதீங்க
    please block karo|ब्लॉक कर दो|message mat karo, dhanyawad
    """),
)
def test_other_ways_to_say_leave_me_out(text: str) -> None:
    assert is_opt_out(text)
