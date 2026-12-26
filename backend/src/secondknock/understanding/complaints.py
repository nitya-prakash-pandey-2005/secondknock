"""Grumbling about the last attempt beside a yes: "delivery messed up but ok book it".

Nearly everybody we write to had a bad delivery, and many say so while they agree. The strict look
for a yes must not trip over that, so what only grumbles is cut off, and the rest has to be a yes
on its own.

A clause counts as grumbling only if every word of it is in the lists below. "The parcel was
broken", "nobody came" and "I will complain" are more than that, and they stay.
"""

import re

from secondknock.understanding.words import folded_set, split_words

_BAD = folded_set(
    """messed fail failed failure missed annoyed annoying angry mad upset frustrated frustrating
    irritated irritating disappointed disappointing worst pathetic joke unprofessional ridiculous
    disaster sucked sucks screwed unhappy disheartening mismanaged botched
    bakwas ghatiya gussa naraz naraaz pareshan gadbad garbar
    फेल बकवास घटिया गुस्सा नाराज परेशान गड़बड़
    mosam mosama kovam kovama kobam kadupu sothappal sothappiteenga sodhappal
    பெயில் ஃபெயில் மோசம் மோசமா கோபம் கோபமா கடுப்பு சொதப்பல்"""
)
# "A bit late" and "bad time" may be about the day that we have just shown.
_BAD_IF_PAST = folded_set(
    """late delayed delay miss mess bad poor terrible horrible awful kharab bekar der deri ganda
    लेट मिस खराब बेकार देर देरी thaamadham லேட் லேட்டா மிஸ் தாமதம்"""
)
_PAST = folded_set(
    """was were been last previous first earlier yesterday attempt attempts delivery deliveries
    service pichli pichla pichle pehli pahli pehla gayi gaya gaye gai hui hua hue tha thi
    पिछली पिछला पिछले पहली पहला गई गयी गया गए गये हुई हुआ हुए था थी डिलीवरी डिलिवरी सर्विस
    pona thadava dhadava thadavai aachu achu aayiduchu aayidichu aagiduchu aayduchu aagidichu
    irundhuchu irunthuchu irundhadhu irundhudhu nethu போன தடவை தடவ ஆச்சு ஆயிடுச்சு ஆகிடுச்சு
    ஆனது டெலிவரி இருந்துச்சு இருந்தது சர்வீஸ் நேத்து"""
)
_AROUND = folded_set(
    """a an the this that your you u guys it its is so very really quite pretty totally super bit
    little too i im am me my we us about with by of for at up before time times courier experience
    again already bro bruh yo man dude hey honestly frankly though although while even wtf omg ugh
    argh extremely truly deeply
    pichli pichla pichle pehli pahli pehla baar bar ho hui hua hue gayi gaya gaye gai thi tha the
    hai hain hu hun hoon bahut bohot bohut kaafi kafi ekdum aapki aapka aapke tumhari se ki ka ke ko
    mein main mai mujhe hamesha rahi raha rahe ye yeh wo woh bhai yaar sach thoda thodi kar di kiya
    पिछली पिछला पिछले पहली पहला बार हो हुई हुआ हुए गई गयी गया गए गये थी था थे है हैं हूं बहुत काफी
    आपकी आपका आपके से की का के में मैं मुझे हमेशा रही रहा रहे ये यह वो वह भाई यार सच थोड़ा थोड़ी कर दी
    दिया किया डिलीवरी डिलिवरी सर्विस एकदम
    pona thadava dhadava thadavai vaati murai romba aachu achu aayiduchu aayidichu aagiduchu
    aayduchu aagidichu dhaan than irundhuchu irunthuchu irundhadhu irundhudhu enakku unga nethu
    போன தடவை தடவ முறை முதல் ரொம்ப ஆச்சு ஆயிடுச்சு ஆகிடுச்சு ஆனது டெலிவரி தான் இருந்துச்சு இருந்தது
    எனக்கு உங்க உங்கள் சர்வீஸ் நேத்து"""
)
_BUT = (
    r"(?:but|still|anyway|anyways|nevertheless|nonetheless|however|yet|even so|so|phir bhi|fir bhi"
    r"|phirbhi|lekin|magar|par|pr|irundhalum|irunthalum|aanalum|aana|aanaa"
    r"|फिर भी|लेकिन|मगर|पर|இருந்தாலும்|ஆனாலும்|ஆனா|ஆனால்)"
)
_LETTER = r"\w\u0900-\u097f\u0b80-\u0bff"
_CUT = re.compile(
    rf"[ ]*(?:[.,!;:\n…।–—-]+[ ]*(?:{_BUT}(?![{_LETTER}])[ ,]*)*"
    rf"|(?<![{_LETTER}]){_BUT}(?![{_LETTER}])[ ,]*(?:{_BUT}(?![{_LETTER}])[ ,]*)*)"
)


def _only_grumbles(clause: str) -> bool:
    words = frozenset(split_words(clause))
    is_bad = words & _BAD or (words & _BAD_IF_PAST and words & _PAST)
    return bool(is_bad) and words <= _BAD | _BAD_IF_PAST | _PAST | _AROUND


def without_grumbling(folded: str) -> str:
    """The message without its clauses about the bad delivery, and without the "but" beside them."""
    kept, at, joint = "", 0, ""
    for cut in [*_CUT.finditer(folded), None]:
        clause = folded[at : cut.start()] if cut else folded[at:]
        if _only_grumbles(clause):
            # "Ok book it, but last time was late": the "but" belonged to the grumbling.
            joint = ". " if kept else ""
        else:
            kept += joint + clause
            joint = cut[0] if cut else ""
        at = cut.end() if cut else len(folded)
    return kept if kept.strip() else folded
