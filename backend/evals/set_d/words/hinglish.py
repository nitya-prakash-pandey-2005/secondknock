"""Hindi typed in Latin letters, with some English. How a line is read: see `parts.py`."""

PARTS = {
    "HELLO": """
= hello
= hi
namaste
hello bhai
hlo
haaan hello
hello ji
p: Namaste ji
p: Namaskar sir
e: Namaste beta, abhi message dekha
e: Ram Ram ji
r: ram ram bhai
r: salaam bhai
r: radhe radhe
""",
    "OPENER": """
p: Namaste ji,
p: Hello sir,
p: Namaskar,
p: Sir ji,
p: Hello ma'am,
p: Bhaiya ji,
e: Beta,
e: Namaste beta,
e: Beta, mujhe chat karna theek se nahi aata.
e: Beta, main senior citizen hoon.
e: Suno beta,
r: Arre bhaiya,
r: Bhai saab,
r: Miyan,
r: Boss,
r: Arre yaar,
v: suniye
v: matlab
v: woh kya hai na
v: actually
v: dekho
v: arre suno
""",
    "CLOSER": """
= thanks
= thank you
shukriya
dhanyawad
thnx bhai
thank u ji
p: Dhanyavaad.
p: Bahut bahut shukriya.
p: Aapki badi meherbani.
p: Thank you so much ji.
e: Khush raho beta.
e: Bhagwan bhala kare.
e: Jeete raho.
r: shukriya bhai jaan
r: thanks yaar
r: dhanyawad bhaiya
""",
    "WISH": """
= {when}
= {when} bhej do
{when} bhej dena
{when} de dena
{when} aa jao
{when} deliver kar do
mujhe {when} chahiye
{when} ghar pe rahunga, tab bhejna
{when} wala rakh do
{when} mil jaye to accha hai
{when} try karo
dobara bhejo {when}
parcel {when} bhijwa do
{when} aana, main milunga
{when} free hoon, tab le aana
delivery {when} karwa do
{when} sahi rahega mere liye
{when} ka kar do
ek kaam karo, {when} bhejo
delivery boy ko {when} bhej do
{when} ho sakta hai kya?
s: {when} bhejo
s: {when} chalega
s: {when} pls
s: {when} ghar pe hu
p: Kripya {when} bhej dijiye
p: {when} bhijwa dijiyega please
p: Aap {when} delivery kar sakte hain kya?
p: Agar {when} ho jaye to badi meherbani hogi
p: Please {when} bhej dijiye, main ghar par rahungi
p: Ho sake to {when} karwa dijiye
a: {when} bhejo, aur is baar sach mein aana
a: chup chap {when} bhej do
a: {when} chahiye matlab {when} chahiye
a: kitni baar bolu, {when} bhejo
a: {when} aao aur ghanti bajao is baar
e: {when} bhej dena beta, main ghar par hi rehta hoon
e: Main {when} ghar par milungi, tab ladke ko bhej dena
e: {when} theek rahega, tab bahu bhi ghar par hogi
r: {when} bhijwa dijiyega, hum ghar par rahenge
r: {when} bhej de bhai
r: {when} lekar aana re
r: {when} bhejo na miyan
r: {when} aaiye, hum milenge
""",
    "WISH_DAY": """
= {day}
{day} bhej do
{day} aa jao
{day} de dena
mujhe {day} chahiye
{day} ka rakh lo
{day} deliver kar do
{day} theek hai mere liye
{day} mil sakta hai kya
{day} dobara bhejna
s: {day} chalega
s: {day} bhejo
p: Kripya {day} bhej dijiye
p: {day} delivery ho sakti hai kya?
p: {day} bhijwa dijiye please
a: {day} bhejo bas, aur bahana nahi
a: {day} hi chahiye mujhe
e: {day} bhej dena beta, ghar par hi hoon
e: {day} theek rahega, koi kaam nahi hai
r: {day} bhijwa dijiyega bhaiya
r: {day} bhej de yaar
""",
    "PICK_SLOT": """
= {slot}
= {slot} ko
{slot} theek hai
{slot} mein
{slot} wala
{slot} ko aa jana
{slot} best rahega
{slot} kar do
{slot} ko free rehta hu
s: {slot} chalega
s: {slot} hi
p: {slot} ko theek rahega ji
p: {slot} ka samay rakh dijiye please
a: {slot} ko, aur late mat hona
a: {slot}. bas aa jao
e: {slot} ko bhejna beta, tab aaram rehta hai
e: {slot} ko theek hai, main baitha rehta hoon
r: {slot} ko bhejiyega
r: {slot} ko aa ja bhai
""",
    "GENERAL_SLOT": """
main {slot} ko ghar pe hota hu
{slot} ka time sahi rehta hai
{slot} ko hi milta hoon ghar par
hum log {slot} ko hi free hote hain
{slot} ko aana better hai
mujhe {slot} ka time suit karta hai
delivery {slot} ko karo to accha
{slot} ko koi na koi ghar pe hota hai
s: {slot} ka time
p: Humein {slot} ka samay theek rehta hai ji
p: {slot} ko bhej sakein to accha rahega
a: {slot} ko aaya karo, tab hi milta hu
e: Beta, main {slot} ko ghar par rehta hoon
r: {slot} ko hum ghar par rehte hain
""",
    "PICK_DAY": """
= {day}
{day} kar do
{day} rakh lo
{day} sahi hai
{day} theek rahega
chalo {day}
{day} wala din
s: {day} ok
p: {day} rakh dijiye ji
p: {day} theek rahega, please
a: {day}, pakka aana
e: {day} hi rakh do beta
r: {day} rakh lijiye
r: {day} kar de bhai
""",
    "VAGUE": """
dobara bhej do please
parcel kab milega?
mujhe parcel chahiye
phir se try karo na
wapas delivery kab hogi
ek baar aur bhej do
ab kaise milega mera parcel
main bahar tha, fir se bhejo
mera order bhej do yaar
s: dobara bhejo
s: phir se bhejna
p: Kripya ek baar phir bhej dijiye
p: Mujhe yeh parcel chahiye, dobara bhijwa dijiye
a: mera parcel kahan hai, jaldi bhejo
a: itne din se wait kar raha hu, bhejo ab
e: Beta, ghanti sunai nahi di. Dobara bhej do
r: phir se bhijwa dijiye na
""",
    "YES": """
= haan
= ok
= ha
= haan ji
= theek hai
haan sahi hai
ji haan
haan kar do
thik h
bilkul
ji bilkul
haan bhai
sahi hai, kar do
ok kardo
pakka
done hai
haan haan
chalega
haan ye sahi hai
ek dum sahi
ho jayega, kar do
ok theek hai
han thik hai
yes kar do
haan 👍
ok bhai kar do
badhiya, kar do
haan yahi sahi hai
s: hn
s: haa
s: ok h
s: thik
s: done
s: hmm ok kardo
p: Ji haan, kar dijiye
p: Ji, bilkul sahi hai
p: Haan ji, theek hai, kar dijiye please
p: Ji, aage badhiye
p: Ji sahi hai
a: haan haan, kar do ab
a: haan bola na, kar do
a: haan, kitni baar puchoge
a: ok kar do, jaldi
e: Haan beta, theek hai
e: Haan beta, sahi hai, kar do
e: Ji beta, bilkul theek
e: Haan haan, yahi theek hai
r: haan ji, kar dijiye bhaiya
r: haan re, kar de
r: hao, theek hai
r: haanji paaji
""",
    "YES_DAY": """
haan book kar do
ok bhej do
haan aa jao
book kardo
haan, koi na koi ghar pe hoga
haan main ghar pe rahunga
theek hai, bhej dena
haan mummy ghar pe hongi, bhej do
done, book karo
ha bhej do, paise ready rakhunga
s: book kr do
s: ok aa jao
p: Ji, book kar dijiye
p: Ji haan, bhej dijiye. Main ghar par rahungi
a: haan book karo, aur sach mein aana
a: haan bhej do, time pe aana bas
e: Haan beta, bhej dena, main ghar par hi hoon
e: Haan beta, book kar do. Bahu le legi
r: haan bhijwa dijiye
r: haan bhej de bhai
""",
    "YES_REPEAT": """
haan {when} theek hai
ok {when} pakka
{when} done
haan {when} bhej do
sahi hai, {when} kar do
{when} final karo
theek hai {when} milte hain
s: ok {when}
p: Ji haan, {when} bilkul theek hai
p: Ji, {when} hi rakhiye
a: haan {when}, ab book karo
e: Haan beta, {when} theek rahega
r: haan {when} hi bhijwa dijiye
""",
    "YES_ADDRESS": """
haan address sahi hai
yahi address hai
ha yahi pata hai mera
address ekdum sahi hai
haan isi pate pe
haan save kar lo
s: address sahi
p: Ji haan, pata sahi hai
p: Ji, yahi address hai, update kar dijiye
a: haan yahi address hai, ab likh lo
e: Haan beta, yahi pata hai humara
r: haan yahi pata hai bhaiya
""",
    "YES_PAY": """
haan online kar do
ok online theek hai
haan prepaid kar do
online hi kar do haan
haan main online de dunga
s: online kr do
p: Ji haan, online payment kar dijiye
p: Ji, online kar dijiye please
a: haan online karo aur khatam karo
e: Haan beta, online kar do, beta pay kar dega
r: haan online hi kar dijiye
""",
    "YES_RETURN": """
haan wapas kar do
ok return kar do
haan le jao wapas
haan seller ko bhej do wapas
ha return hi karna hai
s: wapas kr do
p: Ji haan, wapas kar dijiye
p: Ji, return kar dijiye please
a: haan wapas karo, nahi chahiye
e: Haan beta, wapas le jao
r: haan wapas le jaiye
""",
    "CHANGE": """
nahi ruko, {when} kar do
nahi yaar, {when} rakho
sorry, {when} ho sakta hai kya
{old} nahi, {when}
arre tab to kaam hai, {when} bhejo
change kar do, {when}
nahi, {when} bhejna
tab main nahi hounga, {when} theek hai
galti se bol diya, {when} karna hai
us time nahi, {when}
s: nhi, {when}
s: {when} karo iske badle
p: Maaf kijiye, {when} kar sakte hain kya?
p: Sorry ji, ek kaam aa gaya. {when} kar dijiye please
a: nahi nahi, {when} bola maine
a: arre tab nahi, {when}. dhyan se suno
e: Nahi beta, tab doctor ke paas jana hai. {when} bhej do
e: Beta tab puja hai ghar mein, {when} rakh do
r: nahi bhaiya, {when} bhijwaiye
r: nakko, {when} bhejo
""",
    "YES_BUT": """
haan par {slot} ko, {old} nahi
din theek hai par {slot} ko
ok but {slot} ko karo
haan lekin {slot} ko aana
din wahi, bas {slot} kar do
{old} ki jagah {slot} kar do
haan magar {slot} mein
s: ok pr {slot}
s: {slot} ko, {old} nhi
p: Din theek hai ji, bas {slot} kar dijiye
p: Ji, lekin {old} ki jagah {slot} ho jaye to accha
a: din sahi, time galat. {slot} ko bola
e: Haan beta, din theek hai, par {slot} ko bhejna, {old} ko nahi
r: haan, magar {slot} ko bhijwaiyega
""",
    "NO": """
= nahi
= no
nhi
nahi ye galat hai
nahi yaar
ye nahi
na, aise nahi
nahi ho payega
galat hai
nahi tab nahi
s: na
p: Ji nahi, yeh theek nahi hai
p: Maaf kijiye, yeh nahi ho payega
a: nahi!! phir galat
e: Nahi beta, yeh sahi nahi hai
r: nakko
r: nahi bhaiya, ye nahi
""",
    "NOT_TODAY": """
aaj nahi, {when} aana
aaj mat bhejo, {when} bhejna
aaj main bahar hu, {when} bhej do
aaj nahi ho payega, {when} kar do
aaj rehne do, {when} dena
s: aaj nhi, {when}
p: Aaj mat bhejiye please, {when} bhej dijiye
p: Aaj possible nahi hai ji, {when} kar dijiye
a: aaj mat aana, {when} aana, samjhe
e: Aaj mehmaan aaye hain beta, {when} bhejna
r: aaj mat aaiye, {when} aaiyega
""",
    "TWO_DAYS": """
{day} ya {other}, {slot} ko
{slot} ko, {day} ya {other} kabhi bhi
{day} {slot} ya fir {other} {slot}
{day} ya {other} mein se koi, {slot} ko
s: {day}/{other} {slot}
p: {day} ya {other}, {slot} ko bhej dijiye ji
e: Beta, {day} bhej do ya {other}, {slot} ko
r: {day} ya {other}, {slot} ko bhijwa dijiye
""",
    "ANY_TIME": """
{day} kabhi bhi aa jao
{day} kisi bhi time
{day} pura din ghar pe hu
{day}, time koi bhi chalega
{day} jab marzi
s: {day} anytime
p: {day} kisi bhi samay bhej dijiye
e: {day} poora din ghar par hoon, jab chaho aana
r: {day} kabhi bhi aa jaiye
""",
    "ASK_FIRST": """
aap kaun?
kaunsa parcel hai ye
ye kis cheez ka message hai
ye fraud to nahi hai na
kya hai parcel mein
deliver kyu nahi hua
kis company se ho
mera number kahan se mila
kisne bheja hai ye parcel
kaun sa order?
s: kon?
s: konsa parcel
p: Ji aap kaun bol rahe hain?
p: Kripya bataiye yeh kaunsa parcel hai
a: kaun ho tum log, kaisa message hai ye
e: Beta, samajh nahi aaya. Kaun ho aap?
e: Mera pota order karta hai. Kaunsa parcel hai?
r: kaun bol rahe hain bhaiya
r: kaun hai be
""",
    "ASK_BETWEEN": """
kitna paisa dena hai?
aane se pehle phone karega kya
wahi delivery boy aayega kya?
padosi le sakta hai kya
parcel theek to hai na?
extra charge to nahi lagega na
kaun aayega dene
kholke dekh sakte hain kya
upi chalega kya darwaze pe?
s: kitne paise?
s: call karega kya
p: Ji kitni rakam deni hogi?
p: Kya delivery wale bhaiya pehle phone karenge?
a: phir se paise to nahi loge apni galti ke?
a: is baar sach mein aayega ya phir jhooth?
e: Beta, kitne paise taiyar rakhun?
e: Ladka teesri manzil tak aa jayega na? Lift nahi hai
r: kitna lagega bhaiya
r: phone karega na woh?
""",
    "WAIT": """
ruko, wife se puch lu
ek min, ghar pe puchta hu
ruko zara, check karta hu
2 min do, mummy se puch ke batata hu
wait karo, dekh ke batata hoon
thoda ruko
abhi ruko, koi aaya hai
s: ruko
s: 1 min
p: Ek minute rukiye please, ghar par pooch loon
p: Thoda samay dijiye, main dekh kar batati hoon
a: ruko to sahi, dekhne do
e: Ruko beta, bete se pooch kar batata hoon
r: tanik rukiye, ghar mein pooch lete hain
""",
    "MAYBE": """
haan bolo
hello?
haan kaun?
dekhta hu
abhi pakka nahi hai
baad mein batata hu
pata nahi ghar pe rahunga ya nahi
sochta hu
haan? kya hua
shayad
thodi der mein confirm karta hu
s: dekhte hai
s: pata nhi
s: baad me
p: Ji, main thodi der mein bataungi
p: Abhi kuch keh nahi sakta ji, baad mein bataunga
a: tum logo pe bharosa kaise karu
e: Abhi nahi keh sakta beta, dekhna padega
r: dekhte hain bhaiya, batayenge
""",
    "IF": """
haan, par pehle phone karna
haan agar pakka aaoge to
theek hai agar upar tak aa jaye to
haan bas extra paise nahi lagne chahiye
ok agar kholke dekhne do to
haan agar guard ke paas chhod sako to
s: ok pr call krna pehle
p: Ji, lekin aane se aadha ghanta pehle phone zaroor karein, tabhi
a: tabhi jab dusra ladka bhejo, wo badtameez tha
e: Haan beta, agar ladka upar tak saaman le aaye to
r: haan, magar pehle phone kijiyega, tabhi
""",
    "IF_CHEAPER": """
haan agar discount doge to
ok par 20% kam karo pehle
book karo agar daam kam karoge
theek hai, par 100 rupay kam dunga
s: discount do to haan
p: Ji, agar thoda discount mil jaye to
a: pehle discount do itni pareshani ka, tab haan
r: haan, thoda kam kar do to theek hai bhaiya
""",
    "COMPLAINT": """
koi aaya hi nahi, main ghar pe hi tha
phone bhi nahi kiya kisi ne
ghanti kisi ne nahi bajayi
jhooth likha hai, koi nahi aaya
na call na message, kuch nahi aaya
delivery wala jhooth bol raha hai, main yahin tha
ek bhi missed call nahi hai
guard bol raha hai koi nahi aaya
s: koi nhi aaya
s: call nhi aaya
p: Ji, koi aaya hi nahi tha, hum ghar par the
p: Shayad galti hui hai, mujhe koi phone nahi aaya
a: jhooth mat likho, koi nahi aaya tha
a: fake attempt dikha diya, main ghar pe baitha tha
e: Beta, main darwaze ke paas hi baitha tha, koi nahi aaya
r: hum to ghar par hi the, koi aaya hi nahi
""",
    "RANT": """
kya bakwas service hai
ekdum ghatiya courier hai ye
tum logo ne pareshan kar diya
dimag kharab kar rakha hai
third class service
kaam karna aata bhi hai ya nahi
hadd hai yaar
itni ghatiya service kabhi nahi dekhi
mazak bana rakha hai
time barbad kar diya mera
sharam karo thodi
bekar company hai
""",
    "EXCUSE": """
main office mein tha
meeting mein tha
phone silent pe tha
papa ko hospital le gaya tha
market gaya tha
phone ki battery khatam thi
gaadi chala raha tha
doorbell kharab hai
baccho ko school chhodne gayi thi
so raha tha, sorry
sheher se bahar tha
naha raha tha
phone band tha
traffic mein phas gaya tha
s: bahar tha
s: office me tha
s: phone off tha
p: Maaf kijiye, main ghar par nahi thi
p: Sorry ji, main office mein thi
e: Mandir gaya tha beta
e: Mujhe ghanti theek se sunai nahi deti
r: hum gaon gaye the
r: hum shaadi mein gaye hue the
""",
    "PAST_EXCUSE": """
kal main ghar pe nahi tha
kal bahar gaya tha
kal ghar pe koi nahi tha
sorry kal office mein tha
kal shaadi mein gaye the hum
kal phone nahi utha paya
s: kal ghr pe nhi tha
p: Maaf kijiye, kal main ghar par nahi thi
a: kal itna wait kiya, koi nahi aaya tha
e: Kal main aankh ke doctor ke paas gaya tha beta
r: kal hum log bahar gaye the
""",
    "FAMILY": """
main unki wife hu, wo office gaye hain
main uska bhai hu, order usne kiya tha
husband ne mangwaya hai, unke phone se likh rahi hu
ye papa ka number hai, main unka beta hu
main uski mummy hu
roommate ka parcel hai, main le lunga
s: uska bhai hu
p: Ji main unki patni bol rahi hoon
e: Meri poti ne mangwaya hai, main uska dada hoon
r: hum unki behen hain, bhaiya bahar gaye hain
""",
    "REFUSED_NOT": """
maine mana nahi kiya, mujhe chahiye
kisne bola mana kiya? chahiye mujhe
galat hai, maine refuse nahi kiya, parcel chahiye
ghar pe kisi ne mana nahi kiya, hume chahiye parcel
arre maine kab mana kiya, lena hai mujhe
s: mana nhi kiya, chahiye
p: Ji koi galatfehmi hui hai, maine mana nahi kiya. Mujhe parcel chahiye
a: jhooth hai, maine koi mana nahi kiya. mujhe chahiye
e: Beta humne mana nahi kiya, humein chahiye
r: hum mana nahi kiye the, humko chahiye
""",
    "CASH_READY": """
us din cash nahi tha, ab hai
cash ready hai ab
paise nikal liye hain ATM se
cash ka intezam ho gaya
cash hi dunga, ready rakhunga
paise ready hain
s: cash h ab
s: cash ready
p: Ji ab cash taiyar hai
p: Maaf kijiye, ab poore paise nakad rakhe hain
e: Pension aa gayi beta, paise taiyar hain
r: paisa ka intezam ho gaya hai
""",
    "AFTER_BOOKING": """
sorry yaar, plan change ho gaya. {when} kar do
change karna hai, {when} kar do
tab nahi rahunga, {when} kar sakte ho?
ek problem aa gayi, {when} bhejna
badal do isko, {when}
s: change kr do, {when}
p: Maaf kijiye, phir se pareshan kar rahi hoon, {when} kar dijiye
a: office ne phir plan bigad diya, {when} karo ab
e: Beta, thoda badalna hai. {when} bhej dena
r: bhaiya thoda change hai, {when} bhijwa dijiye
""",
    "CANCEL_BOOKING": """
ruko, book mat karo
nahi nahi, ye booking cancel karo
sorry, abhi book mat karna
arre mat karo book
s: book mt kro
p: Maaf kijiye, please book mat kijiye
a: ruko!! book mat karo
e: Arre beta, galti ho gayi, book mat karo
r: rukiye bhaiya, book mat kijiye
""",
    "RETURN": """
ab nahi chahiye
wapas le jao
seller ko wapas bhej do
kahin aur se le liya, return kar do
zarurat nahi hai ab, wapas karo
order cancel kar do
bahut late aaya, ab nahi chahiye
galti se order ho gaya, wapas kar do
mann badal gaya, nahi lena
mehenga hai, wapas bhej do
s: nhi chahiye
s: return krdo
p: Ji, ab iski zarurat nahi hai, wapas kar dijiye
p: Kripya parcel wapas bhej dijiye, mujhe nahi chahiye
a: rakho apna parcel, nahi chahiye mujhe
a: itna late, ab wapas le jao
e: Beta ne dusra la diya hai, yeh wapas le jao
r: humko nahi chahiye, wapas le jaiye
""",
    "NEVER_ORDERED": """
maine ye order hi nahi kiya, nahi chahiye
kuch mangwaya hi nahi, wapas le jao
ye mera order nahi hai, wapas karo
ghar pe kisi ne order nahi kiya, return kar do
s: order nhi kiya, wapas lo
p: Ji maine aisa koi order nahi kiya, kripya wapas kar dijiye
a: maine nahi mangwaya ye kachra, wapas le jao
e: Beta humne kuch nahi mangwaya, wapas le jao
r: hum to mangwaye hi nahi, wapas le jaiye
""",
    "KEEP": """
ruko, return mat karo, mujhe chahiye
nahi nahi wapas mat bhejo, le lunga
mann badal gaya, rakh lunga
return nahi karna, parcel chahiye
wife ko chahiye, wapas mat karo
s: return nhi, le lunga
p: Maaf kijiye, wapas mat kijiye. Mujhe parcel chahiye
a: nahi! wapas mat karo, lena hai mujhe
e: Nahi beta, wapas mat karo, pote ko chahiye
r: nahi bhaiya, wapas mat kijiye, hum le lenge
""",
    "ADDRESS": """
{line1}, {landmark} ke paas, {pincode}
mera address hai {line1}, {landmark} ke paas, pincode {pincode}
sahi address: {line1}, near {landmark}, pin {pincode}
{line1}, {landmark} ke saamne, {pincode}
pata likh lo, {line1}, {landmark} ke paas, {pincode}
naya address {line1}, {landmark} ke peeche, pin {pincode}
s: {line1}, near {landmark}, {pincode}
p: Ji sahi pata hai {line1}, {landmark} ke paas, pincode {pincode}
p: Kripya note kar lijiye: {line1}, {landmark} ke paas, pin code {pincode}
a: theek se likho: {line1}, {landmark} ke paas, {pincode}
e: Humara pata hai {line1}, {landmark} ke paas, pin code {pincode}
r: pata hai {line1}, {landmark} ke bagal mein, pincode {pincode}
""",
    "ADDRESS_NO_PIN": """
{line1}, {landmark} ke paas
mera address hai {line1}, {landmark} ke paas
{line1}, {landmark} ke saamne wala
address: {line1}, near {landmark}
main {line1} mein rehta hu, {landmark} ke peeche
s: {line1}, near {landmark}
p: Ji mera sahi pata {line1}, {landmark} ke paas hai
a: {line1}, {landmark} ke paas. itna mushkil nahi hai
e: Humara ghar hai {line1}, {landmark} ke paas
r: {line1}, {landmark} ke bagal mein
""",
    "ADDRESS_NO_LANDMARK": """
{line1}, {pincode}
mera address hai {line1}, pincode {pincode}
address: {line1}, pin {pincode}
sahi wala {line1}, {pincode}
s: {line1} {pincode}
p: Ji sahi pata hai {line1}, pin code {pincode}
e: Likh lo beta: {line1}, pin code {pincode}
r: pata hai {line1}, pincode {pincode}
""",
    "ADDRESS_LINE": """
{line1}
mera address hai {line1}
pata hai {line1}
address: {line1}
p: Ji sahi pata hai {line1}
r: humara ghar {line1}
""",
    "LANDMARK_PIN": """
{landmark} ke paas, {pincode}
{pincode}, {landmark} ke paas
pin {pincode} hai, landmark {landmark}
{landmark} ke saamne, pincode {pincode}
p: Ji pin code {pincode} hai, {landmark} ke paas
r: {landmark} ke bagal mein, pincode {pincode}
""",
    "PIN": """
= {pincode}
pincode {pincode} hai
pin {pincode}
{pincode} hai pincode
ye lo {pincode}
p: Ji pin code {pincode} hai
e: Beta, pin code {pincode} hai, bijli ke bill par likha hai
r: pincode hai {pincode} bhaiya
""",
    "PIN_FIX": """
sorry, {pincode}
galti se galat likha, {pincode} hai
arre sorry, pincode {pincode} hai
{pincode} hai, typing mistake
p: Maaf kijiye, sahi pin code {pincode} hai
a: {pincode}. ab theek hai?
e: Galat button dab gaya beta. {pincode} hai
r: maaf kijiye bhaiya, {pincode} sahi hai
""",
    "ADDRESS_FIX": """
nahi, ghar ka number galat hai. {line1}, {landmark} ke paas, {pincode}
nahi ye sahi nahi hai, {line1}, {landmark} ke paas, {pincode}
galat likh diya maine. {line1}, {landmark} ke paas, pincode {pincode}
s: nhi. {line1}, near {landmark}, {pincode}
p: Maaf kijiye, galti ho gayi. Sahi pata hai {line1}, {landmark} ke paas, pincode {pincode}
r: nahi bhaiya, galat hai. {line1}, {landmark} ke paas, {pincode}
""",
    "PAY_ONLINE": """
online pay kar sakta hu kya?
cash nahi hai, upi se de du?
payment link bhej do
online payment karna hai
gpay se kar du kya
isko prepaid kar do
ghar pe cash nahi hai, online ho jayega?
phonepe chalega? cash nahi hai
card se pay ho sakta hai kya
s: online krna h
s: upi chalega?
p: Kya main online payment kar sakti hoon ji?
p: Cash nahi hai ji, UPI se le lijiye please
a: aajkal cash kaun rakhta hai, online lo
e: Beta bol raha hai online kar dega. Ho jayega kya?
r: online de denge bhaiya, nakad nahi hai
""",
    "CASH_AFTER_ALL": """
nahi, cash hi dunga
online rehne do, cash hai mere paas
nahi nahi, cash hi theek hai
chhodo online, papa cash de denge
s: nhi cash hi
p: Maaf kijiye, cash hi dena chahungi
a: nahi, online nahi. cash dunga
e: Nahi beta, online par bharosa nahi. Nakad dunga
r: nahi bhaiya, nakad hi denge
""",
    "STOP": """
= STOP
= stop
message mat karo
mujhe message bhejna band karo
mera number apni list se nikaal do ab
ab koi msg mat bhejna
in messages ko band karo
dobara message mat karna mujhe
mujhe aapke messages nahi chahiye
list se naam hatao mera
s: msg mat kro
s: msg band kro
p: Kripya mujhe aage se message na bhejein
p: Mera number apni list se hata dijiye please
a: bas karo, msg bhejna band karo
a: ek bhi message aur nahi chahiye is number pe
e: Beta, is number par message mat bheja karo
r: humko message mat bhejiye ab
r: message bhejna band kar de bhai
""",
    "YES_STOP": """
haan book kar do, aur iske baad message mat karna
ok theek hai, par ab message bhejna band karo
haan. aur dobara msg mat bhejna
haan sahi hai, ab messages band karo
p: Ji haan, book kar dijiye, aur aage se message mat bhejiyega
a: haan kar do, aur msg karna band karo
""",
    "LIKE_STOP": """
delivery mat roko, {when} bhej do
bus stop pe hu abhi, {when} lana
cancel mat karna, {when} bhejo
dukaan band thi, {when} aana
gate band tha, {when} aa jao
lift band thi us din, {when} bhejna
s: cancel mt krna. {when}
p: Order cancel mat kijiye please, {when} bhej dijiye
a: delivery band kyu ki? {when} bhejo
r: order mat rokiye bhaiya, {when} bhijwaiye
""",
    "INSULT": """
tum sab gadhe ho
ekdum bewakoof log ho
chor company hai tumhari
kitne ghatiya log ho tum
nikamme log
jhoothe ho sab ke sab
pagal ho kya tum log, nalayak
sabse bekar aur kamchor log ho
s: gadhe log
s: nikamme
a: chor ho tum sab, dhokebaaz
a: sharam nahi aati, nalayko
e: Besharam log ho tum
r: ekdum faltu log ho be
r: nikamma company hai ekdum
""",
    "DISCOUNT": """
discount do to le lunga
itni deri hui, kuch paise kam karo
daam kam karo tab lunga
10% off milega kya?
cashback do pareshani ka
delivery free karo, galti tumhari hai
bahut mehenga hai, kam karo rate
kuch compensation milega kya
s: discount milega?
s: rate kam kro
p: Ji thoda discount mil sakta hai kya?
p: Kya aap daam thoda kam kar sakte hain?
a: itna pareshan kiya, ab discount do
e: Beta pension wala hoon, thoda kam kar do
r: thoda kam kijiye na bhaiya
r: last kitne mein doge? kam karo
""",
    "PERSON": """
kisi insaan se baat karni hai
customer care se baat karao
mujhe kisi aadmi se baat karni hai
apni team se kisi se baat karwa do
agent se connect karo
koi real banda hai kya baat karne ko
s: agent se baat krao
s: insaan se baat krni h
p: Kripya kisi adhikari se baat karwa dijiye
p: Ji, kya main aapke kisi colleague se baat kar sakti hoon?
a: bot nahi chahiye, kisi insaan ko do
a: apne manager se baat karao
e: Beta, mujhe machine se baat nahi karni, kisi aadmi se karao
r: kisi admi se baat karwaiye, machine se nahi
""",
    "STORY": """
parcel to mil gaya mujhe
ye to deliver ho chuka hai, mere paas hai
padosi ne de diya, mil gaya parcel
maine to online pay kar diya hai pehle hi
paise kat chuke hain mere account se, payment ho gaya hai
galat number hai, main wo nahi hu
wrong number hai bhai
s: mil gya h
s: wrong number
p: Ji mujhe parcel mil chuka hai, dhanyavaad
p: Maaf kijiye, yeh galat number hai
a: mil chuka hai mujhe, system check karo apna
e: Beta parcel to aa gaya hai, mez par rakha hai
r: humko to mil gaya hai bhaiya
""",
    "OFF_TOPIC": """
match kaun jeeta?
goa mein mausam kaisa hai
koi job hai kya mere liye
biryani kaise banate hain
aadhaar mein address kaise badlu
mera phone recharge kar do
ek joke sunao
india ki sabse lambi nadi kaunsi hai
kiraye pe flat milega kya
dost ke liye birthday wish likh do
sone ka rate kya chal raha hai
vajan kaise kam karu
s: ipl score kya h
s: joke sunao
p: Ji passport kaise banta hai, bata sakte hain?
p: Kya aap kisi acche school ka naam bata sakte hain?
e: Beta, ghutne ke dard ki koi dawai batao
e: Ramayan kaunse channel par aati hai?
r: kaunsi picture acchi lagi hai cinema mein
r: bhai ke liye koi naukri hai kya
""",
}
