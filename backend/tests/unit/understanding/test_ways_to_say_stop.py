"""Hundreds of short ways to say STOP, in all four languages, and what only looks like one.

On 26 December the held-back half of Set C still showed a missed STOP. Nobody read it. Instead
we wrote down every way that came to mind, and one in four of the English ones was missed. "Cancel
these messages" was even read as a cancelled order.
"""

from datetime import date

import pytest

from secondknock.contracts import Intent, TemplateRef
from secondknock.understanding.optout import is_opt_out
from secondknock.understanding.pipeline import read_with_rules

TODAY = date(2027, 1, 5)
SHOWN = (
    TemplateRef("detail_reattempt", {"date": "2027-01-06", "slot": "evening"}),
    TemplateRef("confirm"),
)

ENGLISH = """
    stop
    STOP!!!
    stop it
    stop this
    stop now
    please stop
    pls stop this
    stop all this
    STOP ALL
    stop stop stop
    stop please
    just stop
    stop bothering me
    stop disturbing me please
    stop these texts
    stop the texts
    stop your messages
    stop your spam
    stop sending me stuff
    stop sending me things
    stop sending
    stop whatsapping me
    stop pinging
    stop writing to me
    stop writing me
    stop contacting this number
    stop messaging this number
    stop msging
    stop txting me
    stop texting this number
    stop with the messages
    stop with these msgs
    enough with the messages
    enough with the texts already
    enough messages
    no more messages
    no more messages.
    no more msgs
    no more texting
    no more texts from you
    no messages please
    no msgs
    no texts please
    no whatsapp please
    no more whatsapp
    no further contact
    no further contact please
    no contact please
    no more contact
    do not contact me
    do not contact me again
    dont contact me
    don't contact me anymore
    never contact me
    never contact me again
    never message me again
    never text me
    do not message this number
    do not text this number
    dnd
    DND please
    activate dnd
    put me on dnd
    do not write to me
    don't write to me again
    don't write me anymore
    don't msg
    dont msg me
    don't ping me
    quit messaging me
    quit texting
    quit
    cease
    cease and desist
    end this conversation and don't write again
    leave me off your list
    take me off this list
    take me off
    remove me
    remove me please
    remove me from this
    remove me from your list
    remove me from whatsapp list
    remove my contact
    remove number
    remove this number
    remove this number from your list
    delete this number
    delete my contact
    delete my contact info
    delete my data and never message me
    erase my number
    opt out
    optout
    opt-out
    OPT OUT
    i want to opt out
    i opt out
    opting out
    opt me out
    unsubscribe
    unsubscribe me
    unsubscribe please
    UNSUB
    i want to unsubscribe
    how do i unsubscribe
    how do i opt out
    how can i stop these messages
    how to stop these messages
    how do I make this stop
    can you stop messaging me
    can you stop texting
    can you please stop
    could you stop sending these
    would you please stop messaging me
    will you stop messaging me
    why don't you stop messaging me
    i don't want messages
    i dont want any messages
    i don't want your messages
    i do not want these messages
    i don't want to receive messages
    i don't want to get messages from you
    i don't want to hear from you
    i don't want to be messaged
    i don't want to be contacted
    i never asked for these messages, stop
    i did not ask for messages. stop
    who gave you my number? stop messaging
    block me
    please block me
    block this number
    block my number
    i will report you if you message again
    if you text me again i will complain
    this is harassment, stop
    spam, stop
    stop spamming
    no spam please
    revoke my consent
    i withdraw my consent
    i withdraw consent for messages
    i do not consent to these messages
    consent withdrawn
    mute this
    discontinue messages
    discontinue
    please discontinue these notifications
    turn off notifications
    turn off these messages
    turn off messages
    switch off the notifications
    disable notifications
    disable messages for my number
    cancel messages
    cancel these messages
    cancel notifications
    cancel my subscription to these messages
    🛑
    🚫 messages
    ✋ stop
    stop 🙏
    🛑🛑🛑
"""
HINGLISH = """
    message band karo
    message band kar do
    messages band karo please
    msg band kro
    msg mat bhejo
    msg mat karo
    msg mt kro
    msg mat kr
    message mat karna
    message mat kijiye
    message na karein
    message na kare
    message na karo
    message nahi chahiye
    messages nahi chahiye mujhe
    mujhe message nahi chahiye
    mujhe msg nahi chahiye
    mujhe koi message nahi chahiye
    aapke message nahi chahiye
    mujhe message mat karo
    mujhe message karna band karo
    message karna chhod do
    message karna chodo
    message bhejna band karo
    message bhejna band kijiye
    ye message band karo
    yeh sab band karo
    ye sab band karo
    band karo ye sab
    band karo yaar
    band karo
    bas ho gaya, message mat karo
    aur message nahi
    aur message nahi chahiye
    aur msg nahi
    ab message mat karna
    ab aur message mat bhejna
    aage se message mat karna
    aage se koi message nahi
    aage se msg nahi aana chahiye
    dobara message mat karna
    dobara mat likhna
    dubara msg mat bhejna
    fir se message mat karna
    phir kabhi message mat karna
    kabhi message mat karna
    is number pe message mat karo
    is number par message band karo
    is number ko hata do
    is number ko list se hatao
    mera number hatao
    mera number hata do
    mera number delete karo
    mera number nikal do
    mera number list se nikal do
    mera no hatao
    number hatao
    number hata do
    number remove karo
    number block karo
    mera number block kar do
    mujhe block karo
    mujhe block kar do
    spam band karo
    spam mat karo
    mujhe message se dikkat hai, band karo
    mujhe list se hatao
    mujhe is list se hata do
    mujhe group se hata do
    unsubscribe karo
    unsubscribe kar do
    unsubscribe karna hai
    opt out karna hai
    opt out karo
    stop karo
    stop kar do
    stop karo ye sab
    msg stop karo
    messages stop kar do
    notification band karo
    notifications band kar do
    notification off karo
    message cancel karo
    whatsapp mat karo
    whatsapp pe message mat karo
    whatsapp message band karo
    sms mat bhejo
    sms band karo
    reply nahi karunga, message mat karo
    contact mat karo
    contact mat karna
    mujhse contact mat karo
    mujhse sampark mat karo
    rok do ye messages
    ye messages roko
    messages rok do
    kripya message na bheje
    kripya mujhe message na bhejen
    meri consent wapas
    meri permission nahi hai message karne ki
    aapko message karne ki permission nahi hai
"""
HINDI = """
    बंद करो
    मैसेज बंद करो
    मैसेज बंद करें
    मैसेज बंद कर दो
    मैसेज बंद कर दीजिए
    मैसेज भेजना बंद करें
    मैसेज मत भेजो
    मैसेज मत भेजिए
    मैसेज मत भेजें
    मैसेज न भेजें
    मैसेज न करें
    मैसेज मत करो
    मुझे मैसेज मत करो
    मुझे मैसेज न करें
    मुझे मैसेज नहीं चाहिए
    मुझे कोई मैसेज नहीं चाहिए
    मुझे ये मैसेज नहीं चाहिए
    और मैसेज नहीं चाहिए
    और मैसेज मत भेजो
    आगे से मैसेज मत करना
    आगे से कोई मैसेज नहीं
    दोबारा मैसेज मत करना
    दोबारा मत लिखना
    कभी मैसेज मत करना
    संदेश न भेजें
    संदेश भेजना बंद करें
    कृपया संदेश न भेजें
    कृपया मुझे संदेश न भेजें
    कृपया संपर्क न करें
    मुझसे संपर्क न करें
    मुझसे संपर्क मत करो
    इस नंबर पर मैसेज न करें
    इस नंबर पर संपर्क न करें
    मेरा नंबर हटाओ
    मेरा नंबर हटा दो
    मेरा नंबर हटा दीजिए
    मेरा नंबर हटा दें
    मेरा नंबर डिलीट करें
    मेरा नंबर लिस्ट से हटा दें
    मेरा नंबर निकाल दो
    नंबर हटाओ
    मुझे लिस्ट से हटाओ
    मुझे ब्लॉक करो
    नंबर ब्लॉक करो
    स्टॉप
    स्टॉप करो
    स्टॉप मैसेज
    अनसब्सक्राइब
    अनसब्सक्राइब करें
    नोटिफिकेशन बंद करो
    स्पैम बंद करो
    ये सब बंद करो
    यह बंद करो
    बस, और मैसेज नहीं
    रोको ये मैसेज
    मैसेज रोक दो
"""
TAMIL = """
    மெசேஜ் அனுப்பாதீங்க
    மெசேஜ் அனுப்பாதே
    மெசேஜ் அனுப்ப வேண்டாம்
    மெசேஜ் வேண்டாம்
    எனக்கு மெசேஜ் வேண்டாம்
    எனக்கு மெசேஜ் அனுப்பாதீர்கள்
    இனி மெசேஜ் அனுப்ப வேண்டாம்
    இனிமேல் மெசேஜ் வேண்டாம்
    இனிமே மெசேஜ் பண்ணாதீங்க
    மெசேஜ் பண்ணாதீங்க
    மெசேஜ் பண்ண வேண்டாம்
    மெசேஜ் நிறுத்துங்க
    மெசேஜ் நிறுத்துங்கள்
    மெசேஜ் அனுப்புவதை நிறுத்துங்கள்
    மெசேஜ் அனுப்புறத நிறுத்துங்க
    இந்த மெசேஜ் எல்லாம் நிறுத்துங்க
    நிறுத்துங்க
    நிறுத்து
    நிறுத்துங்கள்
    போதும் நிறுத்துங்க
    குறுஞ்செய்தி அனுப்ப வேண்டாம்
    செய்தி அனுப்ப வேண்டாம்
    செய்திகள் வேண்டாம்
    இனி செய்தி அனுப்பாதீர்கள்
    என்னை தொடர்பு கொள்ள வேண்டாம்
    தொடர்பு கொள்ளாதீர்கள்
    என் நம்பரை நீக்குங்க
    என் நம்பர் எடுத்துடுங்க
    என் எண்ணை நீக்கவும்
    என் நம்பரை டெலீட் பண்ணுங்க
    என் நம்பரை பிளாக் பண்ணுங்க
    என்னை லிஸ்ட்ல இருந்து எடுங்க
    ஸ்டாப்
    ஸ்டாப் பண்ணுங்க
    அன்சப்ஸ்கிரைப்
    மறுபடியும் மெசேஜ் பண்ணாதீங்க
    திரும்ப மெசேஜ் அனுப்பாதீங்க
"""
TAMIL_IN_ROMAN_LETTERS = """
    message anupadheenga
    message anuppadhinga
    message anupaadheenga
    msg anupadhinga
    message anupatheenga
    message venam
    message vendam
    msg venam
    enaku message venam
    enakku msg vendam
    ini message anupadheenga
    inime message anupadhinga
    inimel message venam
    inime msg venam
    message pannadheenga
    message panna vendam
    message pannadhinga
    msg pannatheenga
    message niruthunga
    messages niruthunga
    message anupuradha niruthunga
    indha message ellam niruthunga
    niruthunga
    niruthu
    podhum niruthunga
    stop pannunga
    stop pannidunga
    message stop pannunga
    msg stop pannunga
    en number remove pannunga
    en number delete pannunga
    en number eduthudunga
    en number block pannunga
    ennai list la irundhu edunga
    unsubscribe pannunga
    opt out pannunga
    contact panna vendam
    contact pannadheenga
    marubadiyum message pannadheenga
    thirumba message anupadheenga
"""
NO_STOP = """
    cancel delivery, message me when the refund is done
    cancel the order and message me
    cancel delivery message me on whatsapp
    please cancel the parcel and text me
    cancel it and send me a text message
    turn off the road near the temple
    turn off at the next signal
    switch off the light and ring the bell
    block B, flat 302
    Block 4, Shanti Nagar
    delete this address, write the new one
    remove this number and add 9000000001
    delete this number, my new number is 9000000002
    remove number 12 and write 14
    end of the street
    end house, last lane
    the end house near the temple
    flat at the end
    I will be at the end of the road
    my number is at the end
    I quit my job so I am home all day
    don't write my name on the parcel
    don't write the flat number on the box
    don't write to the seller
    never write the wrong address again
    stop sending me wrong parcels
    stop sending me to customer care
    stop sending the wrong boy
    I give my consent
    yes you have my permission
    you have my consent for messages
    main permission deta hoon
    gate pe permission nahi hai andar aane ki
    guard ki permission nahi hai
    security allows no delivery without permission
    society me permission nahi milti
    permission nahi mili andar aane ki
    message karne ki zarurat hai kya
    if you message me again before coming it will be good
    if you call me again I will come down
    if the driver calls again I will go down
    if you text me again I will answer
    if you don't message me again I will complain
    I will complain about the driver
    I want to complain, nobody came
    I will report the delivery boy
    message ❌ delivery ❌ nobody came
    ❌
    ❌ wednesday
    🚫 wednesday, thursday ok
    🚫 parking near the gate
    🛑 near the temple
    bus stop 🛑
    how do I make this order again
    how can I get this parcel before noon
    how do i make the payment stop failing
    how can i stop the return
    how to stop the return of my parcel
    why don't you come today
    why don't you stop at my office
    why don't you just leave it with the guard
    why dont you call
    why did you stop
    Mt Road, Chennai
    flat 4, mt road
    12 Mt Kailash apartments
    cancel my subscription box
    cancel the message to the driver
    mera order cancel karo
    order cancel karo aur message karo
    delivery off karo aaj
    light band karo
    phone off tha
    mobile off ho gaya tha
    group housing society, flat 12
    group me message karo
    mera number group me hai
    galat number hata do aur mera dalo
    phir mat bolna ki main ghar pe nahi tha
    kabhi mat bhoolna, gate 2
    address dobara mat poocho
    dobara likhna padega kya
    dobara likho mera address
    phir se likho
    phir bhejo
    mat likho flat number
    podhum, naalaikku vaanga
    podhum 500 rupees
    podhum nga
    inga niruthunga
    gate kitta niruthunga
    vandiya inga niruthunga
    வண்டிய இங்க நிறுத்துங்க
    போதும்
    spam folder me gaya tha
    your message went to spam
    I found your message in spam
    messages are fine
    I like these messages
    enough time
    enough of waiting, come tomorrow
    enough money at home
    do not end the order
    don't cancel these messages
    don't turn off notifications
    dont stop messages
    never cancel my order
    consent form is with the guard
    the permission is with my wife
"""
# Angry, or a threat to block us. The bot says goodbye politely, and a yes before it still counts.
ANGER = """
    do not disturb
    don't disturb me again
    i am blocking you
    i will block you
    this is spam
    you are spamming me
    main block kar dunga
    block kar raha hu
    ye spam hai
    pareshan mat karo
    pareshan mat karo message karke
    tang mat karo
    disturb mat karo
    disturb mat kijiye
    mujhe disturb mat karo
    परेशान मत करो
    परेशान मत कीजिए
    तंग मत करो
    தொந்தரவு செய்யாதீர்கள்
    தொந்தரவு பண்ணாதீங்க
    தொல்லை பண்ணாதீங்க
    disturb pannadheenga
    disturb panna vendam
    thontharavu pannadheenga
"""


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


@pytest.mark.parametrize(
    "text", _lines(ENGLISH + HINGLISH + HINDI + TAMIL + TAMIL_IN_ROMAN_LETTERS)
)
def test_every_way_to_say_stop(text: str) -> None:
    assert is_opt_out(text)
    for question in ((), SHOWN):
        read = read_with_rules(text, False, TODAY, question)
        assert Intent.OPT_OUT in read.intents
        assert Intent.CANCEL not in read.intents


@pytest.mark.parametrize("text", _lines(NO_STOP))
def test_what_is_no_stop(text: str) -> None:
    for question in ((), SHOWN):
        assert Intent.OPT_OUT not in read_with_rules(text, False, TODAY, question).intents


@pytest.mark.parametrize("text", _lines(ANGER))
def test_anger_alone_is_no_stop(text: str) -> None:
    read = read_with_rules(text, False, TODAY, ())
    assert Intent.ABUSE in read.intents
    assert Intent.OPT_OUT not in read.intents


@pytest.mark.parametrize(
    "text",
    [
        "cancel my order and stop messaging me",
        "stop messaging me and cancel my order",
        "cancel these messages and cancel the order too",
        "cancel order, cancel messages",
        "cancel it, no more messages",
        "cancel all messages and return the parcel",
        "order cancel karo aur message band karo",
        "message cancel karo aur parcel bhi nahi chahiye",
    ],
)
def test_a_cancelled_order_beside_a_stop_is_heard(text: str) -> None:
    read = read_with_rules(text, False, TODAY, ())
    assert read.intents >= {Intent.OPT_OUT, Intent.CANCEL}
