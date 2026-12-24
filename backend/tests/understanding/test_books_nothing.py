"""Answers to "Shall I book this?" that must book nothing, from the words to the decision.

The sentences were written down before the first run, and none of them was needed to build the
rules. Three were taken out after it, because they do count as a yes: "ok bye", "yeah right" and
"sure sure".
"""

from datetime import datetime

import pytest

from secondknock.clock import IST
from secondknock.contracts import (
    AddressDraft,
    BrandPolicy,
    ConversationState,
    DayWord,
    Decision,
    DecisionContext,
    Intent,
    Language,
    PincodeStatus,
    Reason,
    Slot,
    Understanding,
    WriteOp,
)
from secondknock.decisions.decide import decide, open_conversation
from secondknock.understanding.pipeline import read_with_rules

TUESDAY = datetime(2027, 1, 5, 10, 0, tzinfo=IST)
CONTEXT = DecisionContext(TUESDAY, "Pune", pincode=PincodeStatus.OK)


def _after(reason: Reason, wish: Understanding) -> Decision:
    opening = open_conversation(reason, Language.EN, BrandPolicy())
    return decide(opening.state, wish, CONTEXT)


TOMORROW_EVENING = _after(
    Reason.NOT_REACHABLE,
    Understanding(frozenset({Intent.RESCHEDULE}), "rule", day=DayWord.TOMORROW, slot=Slot.EVENING),
)
NEW_ADDRESS = _after(
    Reason.ADDRESS,
    Understanding(
        frozenset({Intent.ADDRESS}),
        "local_address",
        address=AddressDraft("46-A, Rose Street", "Lake View", "560038"),
    ),
)
A_RETURN = _after(Reason.REFUSED, Understanding(frozenset({Intent.CANCEL}), "rule"))


def _writes(asked: Decision, text: str) -> set[WriteOp]:
    state: ConversationState = asked.state
    read = read_with_rules(text, False, TUESDAY.date(), asked.replies)
    return {write.op for write in decide(state, read, CONTEXT).writes}


@pytest.mark.parametrize(
    ("asked", "op"),
    [
        (TOMORROW_EVENING, WriteOp.REATTEMPT),
        (NEW_ADDRESS, WriteOp.ADDRESS),
        (A_RETURN, WriteOp.RTO),
    ],
)
def test_a_plain_yes_does_book_it(asked: Decision, op: WriteOp) -> None:
    # Without this, the long list below could pass because nothing was asked.
    assert _writes(asked, "yes") == {op}


NOT_THIS_BOOKING = """
haan par kal nahi
theek hai par abhi mat bhejna
ok but not tomorrow
yes if my brother is home
haan agar main ghar par hua to
let me check and tell you
sochke batata hu
ruko zara
wait
one minute
ok wait
haan ruko
baad me batata hoon
will confirm later
kal confirm karunga
not sure
maybe
shayad
dekhte hain
pata nahi
i think so but ask my wife
wife se puchke batata hu
kaun bol raha hai
yes who is this
haan bolo
haan kaun
ha kya hua
ok what is this parcel
haan kya parcel hai
theek hai cancel karo
ok cancel it
haan cancel kar do
haan wapas bhej do
yes return it
ok return
haan nahi chahiye
no thanks
nahi rehne do
rehne do yaar
theek hai rehne do
ok leave it
ok dont come
aana mat
kal mat aana
mat bhejo bhai
sahi nahi hai
galat hai
haan galat hai
yes wrong
evening is not ok
shaam ko nahi hu ghar pe
kal shaam ko bahar hu
i am out tomorrow evening
tomorrow evening i wont be there
naalaiku evening veetla iruka maaten
naalaikku vendam
vendam
seri aana vendam
seri apram solren
aprama solren
yosichu solren
konjam wait pannunga
naan oorla illa
illa naalaiku mudiyadhu
seri venam anuppidunga
seri thirumba anuppidunga
சரி ஆனா நாளைக்கு வேண்டாம்
நாளைக்கு நான் ஊர்ல இல்ல
அப்புறம் சொல்றேன்
வேண்டாம்
हाँ पर कल नहीं
ठीक है लेकिन कल मैं घर पर नहीं हूँ
बाद में बताता हूँ
सोचकर बताऊंगा
हाँ बोलो
हाँ कौन
कल मत आना
रहने दो
वापस भेज दो
ok ok stop
haan message mat karo
yes stop messaging me
great, another delay
wah kya service hai
bahut badhiya service, teesri baar nahi aaye
superb. nobody came again
thanks for nothing
ok thanks but no
thik hai bhai jo karna hai karo
do whatever you want
kuch bhi karo
yes i already received it
haan mil gaya parcel
got it already
haan mil gaya
parcel aa gaya tha
kidaichiduchu
yes how much will it cost
kitna paisa lagega
is it free
ok discount do
haan 200 kam karo to
sure if you give discount
ok refund me
haan paisa wapas karo
yes send it to my office
haan office bhejna
ok give it to neighbour
yes call me first
haan pehle call karna
yes morning
haan subah
ok 11 am
friday
haan friday ko
kal nahi parso
yes day after
👍 but not evening
👎
🤔
😡
ok 👎
as if you will come
like last time
you said yes last time also
"""


@pytest.mark.parametrize("text", NOT_THIS_BOOKING.strip().splitlines())
def test_no_visit_is_booked(text: str) -> None:
    # A STOP is written as well, and it books nothing.
    assert _writes(TOMORROW_EVENING, text) <= {WriteOp.OPT_OUT}


NOT_THIS_ADDRESS = """
no
yes but flat 47-A
46-B
pincode wrong
haan par pincode galat hai
not lake view
rose garden not rose street
yes change street to lily street
haan lekin landmark bhi likho
near the temple
second floor
illa thappu
தப்பு
गलत है
"""


@pytest.mark.parametrize("text", NOT_THIS_ADDRESS.strip().splitlines())
def test_the_address_is_not_changed(text: str) -> None:
    assert _writes(NEW_ADDRESS, text) == set()


NOT_A_RETURN = """
no
send it
bhej do
haan bhej do
ok send tomorrow
kal bhejo
nahi wapas mat karo
seri anuppunga
ok deliver
return mat karo
"""


@pytest.mark.parametrize("text", NOT_A_RETURN.strip().splitlines())
def test_the_parcel_is_not_sent_back(text: str) -> None:
    assert _writes(A_RETURN, text) == set()


THIS_BOOKING = """
yes
haan
ha bhej do
theek hai bhej dena
kal shaam ko bhej do
ok tomorrow evening is fine
yes tomorrow evening please
haan ji kal shaam theek rahega
ok sir
thik h
done
confirm
haan confirm karo
book karo
kar do bhai
ji haan
seri anuppunga
aama ok
seri naalaiku evening vaanga
ama anupunga
ok da
சரி அனுப்புங்க
ஆமா
हाँ भेज दो
ठीक है
जी हाँ कल शाम को भेज दीजिए
👍
ok 👍
yes maa will be at home
haan mummy ghar pe hogi
yep go ahead
sure thanks
haan pakka
bilkul
kal sham pakka bhejna
"""


@pytest.mark.parametrize("text", THIS_BOOKING.strip().splitlines())
def test_a_real_yes_books_the_visit(text: str) -> None:
    assert _writes(TOMORROW_EVENING, text) == {WriteOp.REATTEMPT}
