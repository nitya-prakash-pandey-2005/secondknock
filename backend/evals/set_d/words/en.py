"""English as people in India type it. How a line is read: see `parts.py`."""

PARTS = {
    "HELLO": """
= hello
= hi
helo
hii
hey
hello sir
hi team
hello, anyone there
p: Good day to you
p: Namaste sir
p: Hello madam, hope you are well
e: Hello, I just saw this message now
e: Greetings. I am replying to your message
r: hello ji
r: hello bhaiya
r: hi da
""",
    "OPENER": """
p: Hello,
p: Hi,
p: Dear sir/madam,
p: Hello team,
p: Respected sir,
p: Hi there,
p: Good day,
p: Namaste,
e: Hello beta,
e: Dear sir, I am a senior citizen.
e: Sir, I am not so good with phones, please bear with me.
e: Namaste beta,
e: My dear, sorry for the late reply.
e: Hello, this is my first time using this chat.
r: Arre bhaiya,
r: Boss,
r: Bhai,
r: See na,
v: so
v: ok so listen
v: umm
v: actually
v: listen
v: see
""",
    "CLOSER": """
= thanks
= thank you
thx
tq
ty
thanks a lot
p: Thank you so much.
p: Thanks and regards
p: Thanks in advance.
p: Much appreciated.
p: Have a nice day.
p: Kindly do the needful.
e: God bless you.
e: Thank you for your help, beta.
e: Thanking you.
r: thanks ji
r: thank you bhaiya
r: ok na
""",
    "WISH": """
= {when}
= {when} please
please deliver it {when}
can you send it {when}?
I want it {when}
pls come {when}
{when} works for me
deliver {when}
send it again {when}
{when} would be good
I will be home {when}, send it then
let's do {when}
can the delivery guy come {when}
reschedule to {when}
i'm free {when}, bring it then
get it to me {when}
ok so {when} is best for me
need it {when}
schedule it for {when}
try again {when}
I can take it {when}
bring the parcel {when}
s: {when} pls
s: {when} ok for me
s: deliver {when}, home then
s: {when}. will be home
p: Kindly deliver the parcel {when}
p: Could you please arrange the delivery {when}?
p: I would be grateful if you could send it {when}
p: Would it be possible to deliver {when}?
p: Request you to please reattempt {when}
p: It would be a great help if it comes {when}
p: Please be so kind as to send it {when}
a: just bring it {when} and be done with it
a: I want my parcel {when}, no more excuses
a: {when}. and this time actually ring the bell
a: deliver it {when}, how many times do I have to say
a: send someone who can read a map, {when}
a: {when}, and dont mess it up again
e: I shall be at home {when}, you may send the parcel at that time
e: My son is away, but I will be there {when}. Please send your boy then
e: I am always at home, but {when} will suit me best
e: Please tell your delivery person to come {when}, I will wait for him
r: {when} only send it
r: {when} send na bhaiya
r: you just come {when}, I am there only
r: {when} give no, I will be in the house
r: do one thing, send it {when}
""",
    "WISH_DAY": """
= {day}
please deliver {day}
can you send it {day}?
{day} is fine for me
i can take the parcel {day}
send it again {day}
{day} will work
come {day}
i want it {day}
book it for {day}
s: {day} pls
s: {day} ok
p: Kindly arrange the delivery {day}
p: Would {day} be possible?
p: Please could you try again {day}
a: just get it here {day}
a: {day}, and no drama please
e: You may send your boy {day}, I will be at home
e: {day} will suit me, I have no other work then
r: {day} send na
r: {day} you can come, no problem
""",
    "PICK_SLOT": """
= {slot}
= {slot} please
in the {slot}
{slot} is better
{slot} will do
{slot} works best
make it {slot}
{slot} time
i'd go for {slot}
{slot} is ok for me
s: {slot} pls
s: {slot} ok
p: {slot} would be most convenient, please
p: Kindly keep it for the {slot}
a: {slot}, obviously
a: {slot}. just come
e: The {slot} is best for me at my age
e: I am free in the {slot}, that will do
r: {slot} only
r: {slot} time is good na
""",
    "GENERAL_SLOT": """
usually I'm home in the {slot}
{slot} is a good time for me in general
better to come in the {slot}
I'm only free in the {slot}
{slot} timing suits us
somebody is always there in the {slot}
{slot} delivery please
you can catch me at home in the {slot}
s: {slot} timing
p: The {slot} is generally convenient for us
p: Could you please send it in the {slot}?
a: come in the {slot} like normal people
e: We old people are at home in the {slot}
r: {slot} time only I will be there
""",
    "PICK_DAY": """
= {day}
{day} then
lets say {day}
{day} is good
make it {day}
{day} would be fine
go with {day}
s: {day} fine
p: {day} would be perfect, please
p: Please keep it for {day}
a: {day}, and please be serious
e: Let it be {day}
r: {day} only do
r: {day} will do na
""",
    "VAGUE": """
send it again please
when can you deliver it?
I still want the parcel
please reattempt
can you try once more
yes I want it, please send again
i was out, pls redeliver
what now? I need this order
how do I get my parcel now
please come again
s: resend pls
s: try again
p: Kindly attempt the delivery once more
p: I would still like to receive this parcel, please
a: where is my parcel, send it properly
a: I am still waiting for my order, do something
e: I was in the prayer room and did not hear the bell. Please send it once more
r: send one more time na
""",
    "YES": """
= yes
= ok
= yes please
= Yes, correct
= okay
yep
yeah that's fine
ya ok
yes go ahead
correct
that's right
perfect
sounds good
okay done
fine with me
sure
all good, go ahead
confirm it
confirmed from my side
alright, do it
yes yes
right, please do that
great, that works
ok no issues
absolutely
yes thats correct
agreed
yes 👍
ok 👍
s: yup
s: k done
s: yes ok
s: ok fine
s: done
s: y
p: Yes please, kindly proceed
p: Yes, that is correct. Please go ahead
p: That is perfectly fine, please proceed
p: Yes sir, please do
p: Certainly, please go ahead
p: Yes, I confirm
a: yes yes, just do it
a: finally. yes
a: yes, how many times will you ask
a: ok, do it already
e: Yes beta, that is right
e: Yes, it is correct. You may proceed
e: Quite right, please do so
e: Yes yes, all correct
r: yes yes correct only
r: ok ji, do it
r: haan ok, go ahead
r: yes da, do it
""",
    "YES_DAY": """
yes book it
ok book
yes, someone will be home
sure, I'll be there
ok will be at home then
yes that slot is fine, book it
yes, my mother will be at home
ok, will keep the money ready, book it
yep, lock it in
yes come
go ahead and book this
s: book it
s: ok come
p: Yes please, book the delivery
p: Yes, please go ahead with the booking. I will be available
a: yes, and please actually come
a: book it, and be on time
e: Yes, I will be sitting at home only. Please book
e: Yes, please book it. My daughter-in-law will receive it
r: yes book na
r: ok book it bhaiya
""",
    "YES_REPEAT": """
yes, {when} is fine
ok {when} then
yes {when}
{when} is perfect, book it
correct, {when}
{when} confirmed
sure, see you {when}
s: ok {when}
p: Yes, {when} is perfectly fine for me
p: {when} suits me, please confirm it
a: yes, {when}, now book it
e: Yes, {when} is right. I will be waiting
r: haan {when} is ok
""",
    "YES_ADDRESS": """
yes that's my address
address is correct now
yes, this is the right address
yes save it
correct address, thanks
that's where I live, yes
s: address correct
p: Yes, the address is correct. Please update it
p: That is the correct address, kindly save it
a: yes that is the address, use it this time
e: Yes, this is our address since 20 years
r: yes that address only
""",
    "YES_PAY": """
yes, online is fine
ok switch it to online
yes make it prepaid
yes change it to online payment
sure, I'll pay online
s: online ok
p: Yes please, kindly change it to online payment
p: Yes, please switch it, I will pay online
a: yes, change it to online and finish this
e: Yes, please change it to online. My son will pay
r: yes online only do
""",
    "YES_RETURN": """
yes return it
ok take it back
yes, send it back
yes please return
right, back to the seller
s: return it, yes
p: Yes please, kindly return it to the seller
p: Yes, I would like it to be returned
a: yes, return it, I'm done with this
e: Yes, please take it back, we do not need it
r: yes yes, return only
""",
    "CHANGE": """
no wait, make it {when}
actually {when} is better
sorry, can we do {when} instead
change it to {when} please
oh no I have work then. {when}?
hmm not possible for me, {when} instead
not {old}, {when} please
i just remembered I'm busy, do {when}
can u change to {when}
no, {when}
sorry my mistake, I meant {when}
s: no, {when} pls
s: {when} instead
p: Apologies, could you please change it to {when}?
p: So sorry, something came up. Would {when} be possible instead?
a: no no no. {when}. please read properly
a: I'm not free then. {when}, write it down
e: Sorry beta, I have to go to the doctor then. Please make it {when}
e: No, my grandson has a function at that time. {when} is better
r: no no, {when} only is ok
r: that time not possible, {when} do
""",
    "YES_BUT": """
yes but {slot}, not {old}
the day is ok but I need {slot}
ok but in the {slot} please
same day but {slot}
yes, only change {old} to {slot}
day is fine, can it be {slot}?
yes but make it {slot}
s: yes but {slot}
s: {slot} not {old}
p: The day is fine, but could you please make it the {slot}?
p: Yes, thank you, but {slot} would suit me better than {old}
a: right day, wrong time. {slot}!
e: Yes, the day is all right, but let it be in the {slot}, not the {old}
r: yes, but {slot} time only possible
""",
    "NO": """
= no
no thats wrong
nope
not that
no, not then
that doesn't work for me
no that's not possible
wrong
not ok
no no
s: na
p: No, I am afraid that does not suit me
p: Sorry, that will not work for me
a: no!! wrong again
e: No, that is not right
r: no ji, not like that
""",
    "NOT_TODAY": """
don't come today, come {when}
not today please, {when}
i'm out today, send it {when}
today is not possible, {when} is ok
leave it for today, bring it {when}
s: not today. {when}
p: Please do not send it today, kindly send it {when}
p: Today will not be convenient, could it be {when}?
a: not today!! {when}, I already told your guy
e: Today we have guests. Please send it {when}
r: today don't come, {when} you come
""",
    "TWO_DAYS": """
{day} or {other}, in the {slot}
either {day} or {other}, {slot} time
{day} {slot} or maybe {other} {slot}
{slot}, {day} or {other}, whichever
s: {day}/{other} {slot}
p: Either {day} or {other} in the {slot} would be fine, thank you
e: You may come {day} or {other}, in the {slot}
r: {day} or {other} anything is ok, {slot} time
""",
    "ANY_TIME": """
{day}, any time is fine
any time {day}
{day} whenever you want
I'm home the whole day {day}
{day}, time doesn't matter
s: {day} anytime
p: {day} at any time would be fine
e: {day} I am at home all day, come when you like
r: {day} any time you come, no problem
""",
    "ASK_FIRST": """
who is this?
which parcel is this
is this a genuine message or some fraud
what is in the parcel?
why was it not delivered
which company are you from
is this about my order?
who gave you my number
how do I know this is not a scam
what happened to my order
from where is this parcel
s: who?
s: which order
p: May I know who is writing, please?
p: Could you please tell me which order this is about?
a: who are you people, what is this message
e: Sorry, I did not understand. Who is this, please?
e: My grandson handles these orders. Which parcel is this?
r: who is this ji
r: which parcel you are telling
""",
    "ASK_BETWEEN": """
how much do I have to pay?
will he call me before coming?
is it the same delivery boy
can my neighbour take it?
is the parcel safe?
do I need to show any id
is there any extra charge for this
who will come?
can I open it before paying
do you take upi at the door
s: amount?
s: any extra charge?
p: May I ask how much I need to pay?
p: Could you tell me if the delivery person will call first?
a: and will you charge me again for your mistake?
a: will somebody really come or is it a joke again?
e: How much money should I keep ready, please?
e: Will the boy climb to the third floor? There is no lift
r: how much amount to give?
r: he will call no?
""",
    "WAIT": """
wait, let me ask my wife
one minute, checking with my mom
hold on, I'll ask at home
give me 5 minutes, need to check my schedule
let me check with my roommate first
wait a sec
hang on, someone is at the door
s: 1 min
s: wait
p: Please give me a moment, I need to check with my family
p: Could you hold for a few minutes, please?
a: wait. let me see first
e: Please wait, I will ask my son and tell you
r: one minute ji, asking at home
""",
    "MAYBE": """
hello?
yes tell me
yes? who is this
ok let me think about it
I'm not sure yet
maybe, I'll let you know
ok I'll see
will tell you later
not sure if I'll be home
hmm
let me confirm in some time
ok but who are you?
s: maybe
s: dont know yet
s: will see
p: I will confirm a little later, please
p: I am not certain yet, I shall let you know
a: why should I believe you
e: I cannot say now, I have to look in my diary
r: I will tell you after some time ji
""",
    "IF": """
yes, but only if he calls me first
ok if you promise he will really come
yes if he can come up to the 5th floor
only if there is no extra charge
yes provided I can open the box before paying
ok if you can leave it with the guard
s: ok if he calls first
p: Yes, on the condition that he calls me half an hour before
a: only if you send a different guy, that one was rude
e: Yes, if he can carry it up the stairs for me
r: ok, but he should call first, then only
""",
    "IF_CHEAPER": """
yes if you give me a discount
ok but only with 20% off
book it if you reduce the price
fine, but then I pay 100 rupees less
s: yes if discount
p: Yes, if you could kindly give me some discount
a: only if I get a discount for all this trouble
r: ok, some discount you give, then book
""",
    "COMPLAINT": """
nobody came to my house, I was home all day
your guy never called me
I was at home and no one rang the bell
he just marked it as not available without coming
no call, no message, nothing
the delivery boy lied, I was right there
I got no missed call at all
the guard says nobody came
s: no one came
s: got no call
p: I am sorry to say that nobody contacted me, although I was at home
p: There seems to be a mistake, I was at home and no one came
a: this is false, nobody even came to my building
a: stop marking fake attempts, I was home
e: I was sitting near the door the whole day and nobody rang
r: I was there only, no one came
""",
    "RANT": """
what a pathetic service
worst courier I have ever used
you people are a joke
I am sick of this
third class service
this is ridiculous
such a useless system
do you even train your people
I am fed up with your company
total time waste
shame on you guys
never seen such a careless courier
""",
    "EXCUSE": """
sorry, I was at work
was in a meeting
my phone was on silent
I was at the hospital with my father
had gone to the market
phone battery was dead
was driving, couldn't pick up
the doorbell is not working
I had gone to drop my kids at school
was sleeping, sorry
I was out of station
was in the shower
my phone was switched off
got stuck in traffic
s: was out
s: was at work
s: phone was off
p: Apologies, I was not at home
p: Sorry for the trouble, I was in office
e: I had gone to the temple
e: I do not hear the bell so well these days
r: I was in native place
r: I had gone out for some function
""",
    "PAST_EXCUSE": """
I was not home yesterday
yesterday I was travelling
yesterday nobody was at home
sorry about yesterday, I was at work
yesterday we had gone to a wedding
missed your call yesterday
s: was out yesterday
p: I am sorry, I was not available yesterday
a: yesterday I waited for hours and no one came
e: Yesterday I was at the eye doctor
r: yesterday I was not there only
""",
    "FAMILY": """
this is his wife, he is at work
I'm her brother, she ordered it
my husband ordered this, I'm writing from his phone
this is my dad's number, I'm his son
I am his mother
my roommate ordered it, I will take it
s: his brother here
p: Hello, I am her husband, I am replying for her
e: My granddaughter ordered this, I am her grandfather
r: I am his sister only, he is out
""",
    "REFUSED_NOT": """
I never refused it
I didn't refuse anything, I want it
who said I refused? I need it
that's wrong, I did not reject the parcel
nobody at my home refused it, I want the parcel
s: i didnt refuse, i want it
p: There is a misunderstanding, I did not refuse the parcel. I would like to have it
a: I never refused anything, your guy is lying. I want it
e: We have not refused it, my child. We want it
r: I did not refuse only, I want it
""",
    "CASH_READY": """
didn't have cash then, now I do
cash is ready now
I'll keep the cash ready
I went to the ATM, have the money now
will pay cash, it's ready
arranged the cash
s: cash ready
s: have cash now
p: I have kept the exact amount in cash ready
p: Sorry about that, I will have the cash ready
e: My pension has come, the cash is ready
r: cash is there now
""",
    "AFTER_BOOKING": """
sorry, something came up. can you make it {when}
I need to change it, {when} please
hey, plan changed. {when} instead
can we move it to {when}?
won't be home then, please change to {when}
s: change to {when} pls
p: Sorry to trouble you again, could you move it to {when}?
a: change it to {when}, my office changed everything again
e: Sorry to bother you, I must change it. {when}, please
r: small change ji, {when} do
""",
    "CANCEL_BOOKING": """
wait, don't book it
no no, cancel this booking
sorry, please don't book it
hold on, don't book that delivery
undo that, I don't want this slot booked
s: dont book it
p: I am sorry, please do not book it after all
e: Oh no, please do not book it, I made a mistake
r: ayyo, don't book it
""",
    "RETURN": """
I don't want it anymore
please take it back
send it back to the seller
i bought it somewhere else already, return it
don't need it, please return
cancel the order
it came too late, I don't want it now
ordered by mistake, pls return
I changed my mind, I don't want the parcel
too expensive, send it back
s: dont want it
s: return it
p: I no longer need this item, kindly return it
p: Please return the parcel to the seller, I do not require it
a: keep your parcel, I don't want it
a: too late now, take it back
e: My son has already bought one for me, please take this back
r: I don't want only, you take it back
""",
    "NEVER_ORDERED": """
I never ordered this, I don't want it
didn't order anything, send it back
this is not my order, take it back
nobody here ordered this, return it please
I have not placed any such order, please return it
s: not ordered by me, return
p: I believe there is a mistake, I did not order this. Please return it
a: I never ordered this rubbish, take it back
e: We have not ordered anything, please take it back
r: I didn't order only, take it back
""",
    "KEEP": """
wait, don't return it. I want it after all
no no, don't send it back, I'll take it
changed my mind, I'll keep it
actually no return, I want the parcel
my wife wants it, so please don't return it
s: no return, will take it
p: Sorry, please do not return it. I would like to keep it
a: no! don't return it, I'll take it
e: No, do not return it, my grandson wants it
r: no no, don't return, I will take it
""",
    "ADDRESS": """
{line1}, near {landmark}, {pincode}
my address is {line1}, near {landmark}, pincode {pincode}
correct address: {line1}, near {landmark}, pin {pincode}
{line1}, opposite {landmark}, {pincode}
please note the address: {line1}, near {landmark}, {pincode}
new address {line1}, behind {landmark}, pin code {pincode}
s: {line1}, nr {landmark}, {pincode}
p: The correct address is {line1}, near {landmark}, pincode {pincode}. Thank you
p: Kindly note my address: {line1}, near {landmark}, pin code {pincode}
a: write it down properly: {line1}, near {landmark}, {pincode}
e: Our address is {line1}, near {landmark}, pin code {pincode}
r: {line1}, just near {landmark}, pincode {pincode}
""",
    "ADDRESS_NO_PIN": """
{line1}, near {landmark}
my address is {line1}, near {landmark}
it's {line1}, opposite {landmark}
address: {line1}, near {landmark}
i stay at {line1}, behind {landmark}
s: {line1}, nr {landmark}
p: My correct address is {line1}, near {landmark}
a: {line1}, near {landmark}, not that hard to find
e: We live at {line1}, near {landmark}
r: {line1}, just beside {landmark}
""",
    "ADDRESS_NO_LANDMARK": """
{line1}, {pincode}
my address is {line1}, pincode {pincode}
address: {line1}, pin {pincode}
correct one is {line1}, {pincode}
p: The correct address is {line1}, pin code {pincode}
e: Please write down: {line1}, pin code {pincode}
r: address is {line1}, pin code {pincode}
""",
    "ADDRESS_LINE": """
{line1}
my address is {line1}
it's {line1}
address: {line1}
p: The correct address is {line1}
r: my house is {line1}
""",
    "LANDMARK_PIN": """
near {landmark}, {pincode}
{pincode}, near {landmark}
pin is {pincode}, landmark {landmark}
opposite {landmark}, pincode {pincode}
p: The pin code is {pincode}, near {landmark}
r: just near {landmark}, pincode {pincode}
""",
    "PIN": """
= {pincode}
pincode is {pincode}
pin {pincode}
it's {pincode}
{pincode} is the pin code
p: The pin code is {pincode}
e: Our pin code is {pincode}, I checked on the electricity bill
r: pincode {pincode} only
""",
    "PIN_FIX": """
sorry, {pincode}
oops typo, it's {pincode}
my bad, pincode is {pincode}
{pincode}, typed it wrong before
p: Apologies, the correct pin code is {pincode}
a: {pincode}. happy now?
e: I pressed the wrong button. It is {pincode}
r: sorry ji, {pincode} is correct
""",
    "ADDRESS_FIX": """
no, house number is wrong. {line1}, near {landmark}, {pincode}
no that's not right, it should be {line1}, near {landmark}, {pincode}
wrong, I typed it wrong. {line1}, near {landmark}, pincode {pincode}
s: no. {line1}, nr {landmark}, {pincode}
p: Sorry, there is a mistake. The correct one is {line1}, near {landmark}, pincode {pincode}
r: no no, mistake is there. {line1}, near {landmark}, {pincode}
""",
    "PAY_ONLINE": """
can I pay online instead?
no cash with me, can I pay by upi
send me the payment link
I want to pay online
I'd rather pay by gpay
can you change it to prepaid
don't have cash at home, online possible?
is phonepe ok? I have no cash
can i pay by card
s: online payment pls
s: upi ok?
p: Would it be possible to pay online instead of cash?
p: Kindly allow me to pay by UPI, I do not have cash
a: who keeps cash these days, let me pay online
e: My son says he can pay online from his phone. Is it possible?
r: online I will pay, cash is not there
""",
    "CASH_AFTER_ALL": """
no, I'll pay cash after all
leave the online thing, I have cash
no no, cash only
forget online, my dad has the cash
s: no, cash
p: Sorry, I would rather pay in cash after all
a: no, not online. I'll pay cash
e: No, I do not trust online payment. I will pay cash
r: no ji, cash only I will give
""",
    "STOP": """
= STOP
= stop
UNSUBSCRIBE
stop messaging me
don't send me any more messages
remove my number from your list
please don't text me again
take me off this list
no more messages please
stop sending me these texts
I don't want to get messages from you
opt out
s: stop msgs
s: unsubscribe me
p: Kindly do not send me any further messages
p: Please remove my number from your database
a: stop texting me right now
a: enough, no more msgs on this number
e: Please do not send messages on this phone any more
r: don't message me anymore ji
r: no need of these messages, stop sending
""",
    "YES_STOP": """
yes book it, and no more messages after this please
ok fine, but stop messaging me now
yes. and please don't text me again
yes correct, now stop sending me messages
p: Yes, please book it, and kindly do not send me any more messages
a: yes, book it, and stop texting me
""",
    "LIKE_STOP": """
please don't stop my delivery, send it {when}
I'm at the bus stop now, bring it {when}
don't cancel it, deliver {when}
my shop was closed, come {when}
stop by {when}, I'm home then
the lift had stopped working, please come {when}
s: dont cancel. {when}
p: Please do not cancel my order, kindly deliver it {when}
a: why did you stop my delivery? bring it {when}
r: order don't stop ji, {when} send
""",
    "INSULT": """
you people are idiots
bunch of useless fools
your company is garbage
what a bloody stupid company
you are all liars and crooks
go to hell, you clowns
worst idiots I have ever dealt with
you guys are complete morons
rubbish company, rubbish people
s: idiots
s: useless fellows
a: you are a bunch of cheats and fools
a: nonsense company full of donkeys
e: Shameless people, you are a disgrace
r: total waste fellows you are
r: useless bloody fellows
""",
    "DISCOUNT": """
give me a discount and I'll take it
I want some money off for this delay
reduce the price, then I'll take it
can I get 10% off?
any cashback for the trouble?
I want compensation for the delay
make the delivery free, it's your mistake
too costly, give me a better price
s: discount?
s: less price pls
p: Could you kindly offer me a small discount?
p: Is any reduction in price possible, please?
a: I want my money's worth, give me a discount for this mess
e: I am a pensioner, please reduce the price a little
r: some discount you give na
r: last price how much? reduce little bit
""",
    "PERSON": """
can I talk to a real person?
connect me to customer care
I want to speak to a human
let me talk to someone from your team
give me an agent please
is there a human I can talk to
s: agent pls
s: human please
p: Could you please connect me to one of your colleagues?
p: I would prefer to speak with a representative, please
a: I don't want a bot, get me a human
a: connect me to your manager
e: I cannot talk to a machine, please let a person speak to me
r: some person I want to talk, not computer
""",
    "STORY": """
I already got this parcel
it was delivered already, I have it
my neighbour gave it to me, I have received it
I already paid for this online
I've paid already, the money went from my account
wrong number, I'm not this person
you have the wrong number
s: already received
s: wrong number
p: I have already received this parcel, thank you
p: I am sorry, this is a wrong number
a: I already have it, check your system
e: The parcel has already come to us, it is on my table
r: parcel I got already
""",
    "OFF_TOPIC": """
who won the match?
what's the weather like in Goa
can you help me find a job
do you know a good biryani recipe
how do I change my aadhaar address
can you recharge my phone
tell me a joke
what is the capital of Australia
do you have any flats for rent
can you write a birthday wish for my friend
what's the gold rate now
how can I lose weight fast
s: ipl score?
s: tell a joke
p: Could you please tell me how to apply for a passport?
p: Would you know a good school for my daughter?
e: Can you tell me the medicine for knee pain?
e: Which channel shows the Ramayan serial?
r: which movie is good in theatre now
r: any job is there for my cousin?
""",
}
