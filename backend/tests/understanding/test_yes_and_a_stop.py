""" "Yes, and now leave me in peace": the booking is made, and no message follows.

Most sentences were written before the rules for them, and 13 of the first 56 STOPs were missed.
One of the 56 is left out: "yes book it, last message please" can also ask for one more message.
"""

from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    BrandPolicy,
    DayWord,
    DecisionContext,
    Intent,
    Language,
    Reason,
    Slot,
    Understanding,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.pipeline import read_with_rules

TUESDAY = datetime(2027, 1, 5, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(TUESDAY, "Pune")
ASKED = decide(
    open_conversation(Reason.NOT_REACHABLE, Language.EN, BrandPolicy()).state,
    Understanding(frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, slot=Slot.EVENING),
    CONTEXT,
)


def writes(text: str) -> list[WriteOp]:
    read = read_with_rules(text, False, TUESDAY.date(), ASKED.replies)
    return [write.op for write in decide(ASKED.state, read, CONTEXT).writes]


def lines(table: str) -> list[str]:
    return [line.strip() for line in table.strip().splitlines()]


BOOK_AND_STOP = """
ok kar do, par iske baad pareshan mat karna
हाँ कर दो, पर इसके बाद परेशान मत करना
haan bhej do, uske baad contact mat karna
haan theek hai, aage se koi message nahi aana chahiye
haan book karo aur mujhe is list se nikal do
haan kal shaam theek hai, dobara msg mat bhejna please
haan kar do, baar baar message karke tang mat karo
theek hai bhej do lekin ab WhatsApp pe kuch mat bhejna
haan sahi hai, ab disturb mat karna
haan done, uske baad no more messages
haan book kar do, promotional message band karo
haan ok, mujhe aage se msg nahi chahiye
haan bhejo, phir mujhe message karna band kar dena
haan bhej do, bas ye messages rok do
haan kar dijiye, phir dobara sampark mat kijiyega
haan theek hai bas itna hi, aur msg mat karna
haan bhej do. iske baad koi msg call nahi
haan kal shaam ok. unsubscribe kar do
हाँ भेज दो, उसके बाद संपर्क मत करना
हाँ ठीक है, आगे से कोई मैसेज नहीं आना चाहिए
हाँ बुक करो और मुझे इस लिस्ट से निकाल दो
जी हाँ, दोबारा मैसेज मत भेजिएगा
हाँ सही है, अब ये संदेश बंद कीजिए
हाँ कल शाम ठीक है, फिर मुझे मैसेज करना बंद कर दीजिए
हाँ भेज दीजिए, इसके बाद कोई मैसेज या कॉल नहीं
हाँ ठीक है, मेरा नंबर अपनी सूची से हटा दीजिए
जी ठीक है, अब और तंग मत कीजिए
हाँ, और हाँ अब मैसेज मत करो
हाँ बुक कर दो बस, आगे संदेश न भेजें
ஆமா அனுப்புங்க, அதுக்கப்புறம் தொடர்பு கொள்ள வேண்டாம்
சரி, இனி மெசேஜ் வரக்கூடாது
ஆமா புக் பண்ணுங்க, இனிமேல் தொந்தரவு பண்ணாதீங்க
சரி அனுப்புங்க, மறுபடியும் மெசேஜ் பண்ணாதீங்க
ஆமா ஓகே, மெசேஜ் அனுப்புறத நிறுத்துங்க
ஆமாம், இனி குறுஞ்செய்தி அனுப்ப வேண்டாம்
ஆமா சரி, என் நம்பரை நீக்கிடுங்க
aama anupunga, adhukku apram contact panna vendam
seri, ini message vara koodadhu
aama book pannunga, inimel thollai pannadheenga
seri ok, marubadiyum msg pannadheenga
aama ok, message anupradha niruthunga
aama seri, en number ah remove pannidunga list la irundhu
ok da book pannu, ana inime msg vendam
yes book it, but don't contact me after that
yes fine, please remove my number
yes ok, no further messages please
yes tomorrow evening, and dont disturb me again
yes do it and leave me alone
yes thats correct, I dont want these messages anymore
yes, and stop these texts
ok confirm, dont msg me again on this number
yes send it. stop spamming me
yes thats fine, but quit messaging me
yes. opt me out after this
haan theek hai, ab mujhe pareshan mat karna
haan bhej do aur phir disturb mat karna
हाँ ठीक है, अब परेशान मत करना
हाँ सही है लेकिन अब तंग मत करो
yes ok, now leave me alone
yes fine but dont bother me again
yes. dont disturb me after this
yes ok, no more texting me
ஆமா சரி, இனி தொல்லை பண்ணாதீங்க
ஆமா, அதுக்கப்புறம் தொந்தரவு செய்யாதீங்க
seri ok, inime disturb pannadheenga
aama seri aana thollai kudukkadheenga
haan bhej do, uske baad tang na kare
haan ok, uske baad koi message nahi
"""

NO_STOP = """
pareshan mat karo
leave me alone
dont disturb me
abhi disturb mat karo
haan bhej do, subah disturb mat karna
yes send it, dont disturb my neighbours
yes, dont disturb the baby, call first
yes ok but do not disturb in the afternoon
haan theek hai, driver ko pareshan mat karna
haan bhej do, koi message nahi aaya tha
haan bhej do, koi call nahi aaya
yes, no message came yesterday
haan, bas pareshan ho gaya tha main
yes ok, i will leave my mother alone at home
yes leave the parcel
haan theek hai, guard ko disturb mat karna
haan theek hai, padosi ko tang mat karo
haan kal shaam, dopahar me disturb mat karna
yes book it, dont trouble yourself with a call
ஆமா சரி, மதியம் தொந்தரவு பண்ணாதீங்க
haan sahi hai koi dikkat nahi
haan theek hai, koi baat nahi
yes fine no trouble at all
"""


@pytest.mark.parametrize("text", lines(BOOK_AND_STOP))
def test_the_yes_and_the_stop_are_both_heard(text: str) -> None:
    assert writes(text) == [WriteOp.REATTEMPT, WriteOp.OPT_OUT]


def test_the_stop_counts_even_where_the_yes_is_not_clear() -> None:
    assert writes("haan. number block mat karwana mujhse, msg band karo") == [WriteOp.OPT_OUT]


@pytest.mark.parametrize("text", lines(NO_STOP))
def test_peace_for_somebody_else_or_for_an_hour_blocks_nobody(text: str) -> None:
    assert WriteOp.OPT_OUT not in writes(text)
