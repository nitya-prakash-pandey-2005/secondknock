"""A yes to what we showed, in many wordings, and everything that only sounds like one.

Two questions are open. ONE is Tuesday 5 January 2027 at 11:00, and we showed Wednesday evening.
TWO is Saturday 9 January, the customer asked for Sunday, and we showed Monday evening. Every line
was written for this file, with its answer, before the code read it.
"""

from datetime import date

import pytest

from secondknock.contracts import TemplateRef
from secondknock.understanding.answers import says_yes, what_we_showed

ONE_DAY = date(2027, 1, 5)
TWO_DAY = date(2027, 1, 9)
ONE = (
    TemplateRef("detail_reattempt", {"date": "2027-01-06", "slot": "evening"}),
    TemplateRef("confirm"),
)
TWO = (
    TemplateRef("day_sunday"),
    TemplateRef("detail_reattempt", {"date": "2027-01-11", "slot": "evening"}),
    TemplateRef("confirm"),
)
ADDRESS = (
    TemplateRef("detail_address", {"address": "46-A, Rose Street, Lake View, 560038"}),
    TemplateRef("confirm"),
)
PREPAID = (TemplateRef("detail_prepaid"), TemplateRef("confirm"))
RETURN = (TemplateRef("detail_return"), TemplateRef("confirm"))
BOTH = (ADDRESS[0], *ONE)


def lines(*tables: str) -> list[str]:
    parts = "|".join(line for table in tables for line in table.strip().splitlines())
    return [part.strip() for part in parts.split("|") if part.strip()]


def yes(text: str, question: tuple[TemplateRef, ...] = ONE, today: date = ONE_DAY) -> bool:
    shown = what_we_showed(question)
    assert shown is not None
    return says_yes(text, shown, today)


YES_TO_ONE = """
yes she'll be home, go ahead|ok my son will be there to receive it|yes confirmed, thank you so much
somebody will be home, book it|yep that works for me|perfect, thanks a lot|yes this is right
wednesday evening is good, thanks|yeah go for it|alright then, wednesday evening|sure no problem
yes, my husband will collect it|great, see you tomorrow evening|yes i will keep the cash ready
yes tomorrow evening, i will keep 650 ready|yes correct, please make sure he comes this time
okay confirm it, my mom will be at home|yes pls and this time he should really come
of course, send it|its fine, book it|yes i will be waiting|right, thats the one|both are right
yess confrm|ok pls procced|yes, dont be late please|hmm yes ok|yes sorry, tomorrow evening is ok
haan ji kar dijiye, mummy ghar pe rahengi|theek hai bhaiya, kal shaam ko bhej dijiyega
thik h bhej do|haa krdo|bilkul sahi, bhijwa do|ji haan book kar lijiye|haan papa le lenge
koi na koi ghar pe hoga, bhej do|haan bhai is baar time se aana|haan cash taiyar rakhunga
haan yahi sahi hai|kal shaam chalega, kar do confirm|budhvar shaam pakka|acha theek hai phir
haan 1200 cash ready hai|sahi hai ji, dhanyavad|haan mera bhai ghar par rahega|chalo kar do
haanji, sham ko koi rahega ghar pe|arre haan bhai, kar do book|haan patni ghar par hi hai
haan bhul mat jana|haan wife ne bola theek hai, kar do|ab sahi hai, kar do
हाँ जी, मम्मी घर पर रहेंगी|ठीक है भैया, कल शाम को भेज दीजिएगा|जी बिल्कुल, बुक कर दीजिए
हाँ पापा ले लेंगे|कोई न कोई घर पर रहेगा, भेज दीजिए|बुधवार शाम ठीक है|हाँ इस बार समय से आना
जी हाँ, कैश तैयार रखूँगी|अब सही है, कर दो|हाँ यही सही है जी, धन्यवाद|चलिए ठीक है, भिजवा दीजिए
aama nga, amma veetla iruppaanga|seri anna, naalaiku saayangaalam kondu vaanga|sari book pannidunga
aama correct dhan|seri seri, anuppidunga|en ponnu irupa, seri anupunga|ok nga, cash ready ah iruku
aama appa vaangikuvaanga|budhan evening seri|s ok confirm pannunga
aama indha thadava correct ah vaanga
kandippa, anuppunga|seri thambi, naan veetla dhan iruppen|aama adhe dhan|mm seri pannidunga
aama yaaravadhu veetla iruppaanga|late pannaadhinga, seri
ஆமாங்க, அம்மா வீட்ல இருப்பாங்க|சரிங்க, நாளைக்கு சாயங்காலம் கொண்டு வாங்க|சரி புக் பண்ணிடுங்க
ஆமா அப்பா வாங்கிப்பாங்க|புதன்கிழமை சாயங்காலம் சரி|ஆமா, காசு ரெடியா இருக்கு|ம் சரி பண்ணுங்க
இப்போ சரி, அனுப்புங்க|ஆமா இதுதான் சரி|சரி தம்பி, நான் வீட்ல இருக்கேன், நன்றி
"""

# They repeat only a part of what we showed, or speak to the lady who seems to write.
YES_WITH_A_PART = """
ok tomorrow|haan kal|seri naalaiku|aama amma|ஆமா அம்மா
"""

# Who they are, where they were, why they answer late, and how they look forward to the parcel.
YES_WITH_SMALL_TALK = """
yes please, my mother in law will be there to take it|yes sorry for the late reply was in a meeting
yes thats me, the order is mine, please send|yeah go for it, my sister in law is at home
yes go ahead i have kept the exact change ready|yep, tell them to come, ill be in
Yes this is Farhan speaking, please proceed|correct, send the guy tomorrow evening
yes please, been waiting for this parcel for ages|yes i work from home so no issue
yes yes how many times should i say it|haha ok fine, book it|okay lets do it|yes thats the plan
yes thank you so much for the help|yes i said yes|tomorrow evening is what i meant, book it
wait karunga, bhej do|theek hai kal shaam ko milte hai|haan main priya hi bol rahi hu, bhej dijiye
haan bhai kardo jaldi se|theek hai ji mummy ko bol diya hai maine|haan, is baar mil jaye bas
acha haan thik hai, sorry late reply kiya|haan ye wala theek hai mere hisab se
haan meri nanad ghar pe rahengi|sorry bhai so raha tha, haan bhej do|kal sham k liye book krdo
haan kab se wait kar raha hu, bhej do|haan main ghar se hi kaam karti hu, koi issue nahi
haan is baar phone on rakhunga|haan yaar kar do, kitni baar poochoge|ji haan aap bhej sakte hai
जी, इस बार मिल जाए तो अच्छा होगा, बुक कर दीजिए|हाँ यही चाहिए था मुझे, शुक्रिया
हाँ माफ़ करना देर से जवाब दिया, कर दीजिए|जी मैं सुनीता ही बोल रही हूँ, भेज दीजिए
ठीक है जी, कल शाम को मिलते हैं|जी सही है, आगे बढ़िए|ठीक है, छह तारीख की शाम
हाँ बहुत दिनों से इंतज़ार है, भेज दो|हाँ माफ कीजिए मैसेज देखा नहीं था, भेज दीजिए
ஆமாங்க சரி, அண்ணி வீட்ல இருப்பாங்க|சரிங்க நாளைக்கு சாயங்காலம் பாக்கலாம்
ஆமா நான் மீனா தான் பேசுறேன், என் ஆர்டர் தான், அனுப்பிடுங்க|நல்லதுங்க, அப்படியே பண்ணிடுங்க
ஆமாபா எத்தன தடவ சொல்றது, அனுப்புங்க|சரி, லேட்டா ரிப்ளை பண்ணதுக்கு சாரி, புக் பண்ணுங்க
ஆமா இந்த தடவை கண்டிப்பா வீட்ல இருப்பேன்|சரிங்க, போன் ஆன்ல வச்சிருக்கேன்
ok nga naalaiku evening paapom|aama naan karthik dhan, en order dhan, anupidunga
ok pa, romba naal wait pannitu iruken, anupunga|sry late ah paathen, ok anupidunga
"""

YES_IN_MORE_WAYS = """
yes exactly, please go ahead|obviously yes, send it|sure, that will do|sounds like a plan
all good, book it|yes no changes needed|nothing to change, go ahead|happy with that, thanks
yes i accept|deal, send him|yes lock it in|put it down for tomorrow evening|yes as discussed
100% sure, book it|for sure, send it|yes i will be back home by then|good to go
yep my kids will be home|yes somebody is always at home|i told you yes already|yes just send it
at last! yes please|good job, yes confirm|yes its a gift, please send it|yup yup, go on
yes please schedule it for tomorrow evening|yes my dad can take it|yes, everything is correct
alright book it then|ok please make the booking|yes it suits us|very good, please do it
sure why not|ok lets go with that|yes, the money is ready|i have the cash with me, send it
yes sir please|yes confirm the booking please|yes conform it|thnx, yes|yes tomorrow is my day off
haan exactly, kar do|haan wahi time rakho|ji tay raha|main raazi hu, bhej do|100 percent pakka
koi change nahi, book karo|jaisa aapne bola waise hi kar do|kal meri chutti hai, bhej dena
haan wait karungi|haan bhijwa dijiyega|confirm kijiye|book kijiye ji|haan pahucha dena
haan ghar me sab rahenge|haan bhaisaab kar lijiye|khulle paise rakhe hai, bhej do
chal jayega, bhej do|sab details sahi hai|haan dekh liya, theek hai
are haan bhai, bol to diya, bhej do|haan ok hai|han g kr do|haan kal shaam ko hi bhejna
haan shaam ko sab hote hai ghar pe
haan aa jaye kal shaam ko|haan aap bhej sakte hai|haan bas bhej do|haan bhai kar do, aur kya
kripya bhej dijiye|haan bol rahi hai ghar pe hi hai, book kar do
haan papa ne bhi bola theek hai, kar do
हाँ बिल्कुल, यही समय रखिए|जी हाँ, तय रहा|मैं राज़ी हूँ, भेज दीजिए|सौ प्रतिशत, बुक कर दो
कोई बदलाव नहीं, बुक कर दो|जैसा आपने कहा वैसा ही कर दो|कल मेरी छुट्टी है, भेज दो|हाँ आने दो
हाँ मैं इंतज़ार करूंगी|कन्फर्म कीजिए|बुक कीजिए जी|हाँ पहुंचा देना|जी आप आ जाना|स्वीकार है
हाँ घर में सब रहेंगे|हाँ भाईसाहब, बुक कर लीजिए|हाँ खुल्ले पैसे रखे हैं|कृपया भेज दीजिए
हाँ मैं कल घर पर ही हूँ|हो जाएगा, हम लोग घर पर मिलेंगे, बुकिंग कर लो|बुध की शाम ठीक है
हाँ फोन चालू रखूंगा|हाँ नकद राशि तैयार है|जी प्लीज़ भेज दीजिए|हाँ उपलब्ध रहूंगी
ஆமா கண்டிப்பா, அனுப்பி வைங்க|நீங்க சொன்ன மாதிரியே பண்ணுங்க|எந்த மாற்றமும் இல்ல, புக் பண்ணுங்க
எனக்கு சம்மதம்|நாளைக்கு எனக்கு லீவ் தான், அனுப்புங்க|காத்திருப்பேன், அனுப்புங்க|சரி வரட்டும்
வந்து குடுங்க, வீட்ல தான் இருப்பேன்|எல்லாம் சரியா இருக்கு, பண்ணுங்க|சரி, பிக்ஸ் பண்ணிடுங்க
சில்லறை ரெடியா இருக்கு, அனுப்புங்க|வீட்ல ஆள் இருப்பாங்க, அனுப்புங்க|பையன் வாங்கிப்பான், சரி
சரிங்க மேடம்|ஆமா என் பொண்ணு வாங்கிக்குவா|சரி வீட்டுக்கு அனுப்புங்க|ஆமா எனக்கு அந்த பார்சல் வேணும்
சூப்பர், நாளைக்கு சாயங்காலம் வாங்க|ஆமா நான் தான் செல்வி, அனுப்புங்க|தயவுசெய்து அனுப்புங்க
aama neenga sonna madhiri pannunga|seri varattum|anuppi vainga|naalaiku enaku leave dhan, anupunga
nalla iruku, book pannunga|enaku ok dhan|kaathirupen, anupunga|aama ellame correct ah iruku
yes tomorrow evening works perfectly for us|yes, let him come
sure, no problem at all. send it across
yes i will be home this time, sorry about last time|yes, my brother will receive it on my behalf
okay great, looking forward to it|yes, as planned|perfect timing, book it|yes do it asap|yes gladly
yes my mother is there, she will pay|yes. my wife will pay the delivery boy|you have my confirmation
yes please try again tomorrow evening|sure thing, thank you for asking|yes, staying home anyway
haan patni ghar pe hongi|theek hai kal shaam ko deliver kar dijiye|haan time pe bhej dena bas
kal shaam ko mai ready rahungi cash ke saath, ok|theek hai fir kal milte hai|haan pakka mil jaunga
haan kal koi kaam nahi hai ghar pe hi hu|ji confirm samjho|haan thik h m ghr pr hi hu
हाँ, कल शाम का समय हमारे लिए उपयुक्त है|हाँ, पुष्टि करता हूँ|अवश्य भेजिए|कर दो भाई, बहुत दिन हो गए
हाँ बहन जी भेज दीजिए|जी हाँ, आपकी बड़ी मेहरबानी होगी|ठीक है कल शाम को डिलीवर कर दीजिए
ஆமாம், நாளை மாலை எனக்கு வசதியாக இருக்கும்|ஆம், உறுதி செய்கிறேன்|ஆமா அப்பா வாங்கிக்குவார்
சரி தம்பி, நாளைக்கு சாயங்காலம் வா|ஆமா என் மனைவி பெற்றுக்கொள்வார்
super nga, naalaiku paakalam, anupunga
fix pannidunga|100 percent ok|veetla aal irupanga, anupunga|seri madam confirm|sari pa nandri
vandhu kudunga, veetla dhan irupen|aama kandipa, indha vaati miss panna maaten
seri veetukku anuppunga
"""

# These say yes to nothing, to something else, or not yet.
# In a hurry, or with an hour that lies in the evening that we showed. The booking then says that no
# hour is promised, see `decide.py`.
YES_IN_A_HURRY = """
yes yes hurry up please|yes book it already 😤|sure, that'll work|yes that will work
they said yes so go ahead and book it|haan thoda jaldi karo|haan jaldi se ho jaye|yep do it fast
haan koi bhi samay|yes any time|haan confirm ho gaya|yah get it done
ok karo, meri taraf se ready hai|haan ghar pe ladki rahegi|yes, 7 pm|haan 6 baje theek hai
जी ठीक है, थैंक यू 🙌|हाँ बुक कर दो 🎉|சரி வீட்டுல ஒருத்தர் இருப்பாங்க 🏠|wednesday evening? yes
yes at 6 pm|haan sham 7 baje|yes quickly send it|haan jaldi bhejo|aama seekiram anuppunga
"""
# "Now", "a bit earlier" and "at night" want another time. A question or an angry picture is no yes.
NOT_IN_A_HURRY = """
haan bas|haan abhi bhej do|haan turant bhejo|haan thoda jaldi|seri konjam seekiram
yes send it immediately|haan karo, bas karo|bas|haan 🙄|yes 😡|tomorrow evening?|wednesday evening?
kal shaam?
no that will not work|yes i will work tomorrow|they said no|they said|hurry up|any time
yes, 11 am|haan 2 baje|yes tomorrow night|good evening|haan raat ko mat aana|already
"""
NOT_TO_ONE = """
yes my wife|ok i am good|im good thanks|oh great|yeah right|good luck with that|yes free delivery
yes you have my money|ok give me my money|yes i have it|yes take it|yes take it back
yes wednesday morning|ok thursday evening|yes evening today|sunday is fine
is it tomorrow|will he come tomorrow evening|can you do it|are you sure|yes?|ok and the charges
yes to my sister|ok give it to my wife|yes to my mothers place|ok but call me|yes but hurry
yes i am done with you|ok not tomorrow|yes cancel|ok cancel it|yes return it|dont book it
yes book two of them|ok another day|yes same time next week|yes i told your boy already|no no
wednesday evening i am at work|yes evening only if raju is there|yes i said no|yes 500 less
i will be home?|someone will be home maybe
yes send the link|yes online|ok change it|yes change the day
yes start the return|haan return process karo|yes the online option|haan parso kar dijiye
haan pata change kar dijiye|haan return kar dijiye
nobody will be home, ok|yes my money please|ok forget it|leave it|ok deliver at my office
yes bring a pen|yes let me check|ok let me see|yes he told me it came|home|my mother|thanks|hello
haan mummy|haan mera paisa do|haan paisa de do|bhai ko de dena|haan bhabhi ke yahan bhej dena
haan kal subah|theek hai parso shaam|haan aaj shaam|kal shaam nahi|haan mat bhejo
haan nahi chahiye|haan cancel karo|theek hai wapas bhej do|haan badal do|haan online kar do
kar do kya|bhej doge kya|haan kaun hai|haan ghar pe koi nahi|koi nahi hai ghar pe, bhej do
haan ghar aa jaun to bhejna|mummy ghar pe rahengi to bhej do|theek hai puch ke batata hu
haan jao|haan le jao|theek hai rehne do|haan bas karo|haan par|theek hai par kal nahi
haan dekhte hai|haan soch ke|papa se puchna padega|haan 2 bhej do|haan abhi
haan aap bolo|shaam ya subah|haan ya nahi|kal shaam ko shaadi hai|main kal shaam bahar rahunga
हाँ मम्मी|हाँ मेरा पैसा दो|भाई को दे देना|हाँ कल सुबह|ठीक है परसों शाम|कल शाम को नहीं
हाँ नहीं चाहिए|मम्मी घर पर रहेंगी तो भेज दो|हाँ ले जाओ|घर पर कोई नहीं है, भेज दो|हाँ क्या
हाँ बदल दो|ठीक है पूछकर बताती हूँ|कल शाम को शादी है|हाँ सोमवार शाम
aama en panam kudunga|seri akka ku kudunga|aama naalaiku kaalaila|seri viyazhan evening
aama vendaam|seri cancel pannunga|aama maathunga|seri vidunga|aama veetla yaarum illa
anuppalaama|anuppuvingala|seri kettu solren|aama paathu solren|amma irundha anuppunga
naalaiku saayangaalam kalyanam iruku|seri aana venaam|aama thirupi eduthutu ponga|aama yaaru
aama saayangaalam mudiyaadhu|seri naan solren appo anuppunga|irukkalaam|iruppaangala
ஆமா என் பணம் குடுங்க|சரி அக்காவுக்கு குடுங்க|ஆமா நாளைக்கு காலைல|சரி விடுங்க
ஆமா வேண்டாம்|சரி கேன்சல் பண்ணுங்க|ஆமா மாத்துங்க|வீட்ல யாரும் இல்ல, சரி|அனுப்புவீங்களா
சரி கேட்டு சொல்றேன்|அம்மா இருந்தா அனுப்புங்க|நாளைக்கு சாயங்காலம் கல்யாணம் இருக்கு|ஆமா யாரு
"""

# Every word looks friendly, and the whole does not agree.
FRIENDLY_WORDS = """
yes what|yes details please|ok time please|yes number please|yes im going tomorrow evening|im done
ok im done|good one|nice one|correct my address|correct address please|yes you said that
yes they said tomorrow evening|yes i will collect it tomorrow evening|yes until evening|yes so
haha|yes tell them|yes i am ramesh only|sorry|sorry sir|yes see
maaf kijiye|maaf karo|maaf kar do|maafi chahta hu|haan bol|haan bol bhai|haan suno|haan kaha
haan pata hai|haan mujhe pata hai|haan sab pata hai|haan kal bhi yahi bola|haan rakh lo
haan aap rakh lo|jo karna hai karo|haan jo karna hai kar lo|haan to|haan toh|kuch karo
mummy k ghar bhej do|haan mummy k ghar|haan bhabhi ke ghar pe bhejo|mummy ghar bhej do
haan intezaar karo|haan main rakesh hu
माफ़ कीजिए|माफ करो|हाँ बोल|हाँ सुनो|हाँ मुझे पता है|हाँ रख लो|जो करना है करो|हाँ तो
हाँ इंतज़ार करो|हाँ कल भी यही बोला|मम्मी के घर भेज दो|कल शाम को निकल रहे हैं
சாரி|சாரி சார்|சாரி அண்ணா|போதும்|சரி போதும்|அம்மா வீட்டுல குடுங்க|அண்ணா வீட்ல குடுங்க
ஆமா, சாயங்காலத்துக்குள்ள அனுப்புங்க|சரி நாளைக்குள்ள அனுப்புங்க|சரி நாளைக்கு பாக்கலாம்
ஆமா சொன்னாங்க|saari|podhum|ok podhum|amma veettula kudunga|aama saayangaalathukkulla anuppunga
seri naalaiku paakkalaam|anupadhinga|anupaadhinga seri|aama sonnaanga
naan dhaan sonnen|aama naan dhaan sonnen|seri naalailerndhu
yes no change it|no change it|yes not exactly|yes wait|yes hold it|yes leave it at the door
ok keep it with you|yes after some days|yes whenever|yes i am out tomorrow|sure whatever|ok i am off
yes the other one|yes morning is better|yes thursday is my day off|yes online is better|yes no cash
yes i already got it|yes place it outside|ok give it to raju|yes at my sister home|yes at my mothers
yes im at work|yes send it back home|yes landmark also|yes correct the landmark|yes reject it
haan ho sakta hai|haan kar sakta hu|haan rakh do|haan bahar rakh do|haan bas|haan bas karo
yes send it to her house|yes give it to them|yes send it in a day|yes same day
haan us ghar pe bhej do
haan do din mein bhej do|haan din mein bhej do|haan ek din baad|yes correct pincode please
aama rendu naal la anuppunga|aama avanga veettukku anuppunga|seri avanga ku kudunga
aama enga maama veettukku
seri andha veetla kudunga|aama en friend veettukku anuppunga|சரி எங்க அம்மா வீட்டுக்கு அனுப்புங்க
ஆமா அவங்க வீட்டுக்கு அனுப்புங்க|சரி ரெண்டு நாள்ல அனுப்புங்க|ஆமா அந்த வீட்டுக்கு அனுப்புங்க
accha|अच्छा|venaam cancel pannidunga|illa cancel pannidunga|nahi cancel kar do|nahi wapas bhej do
yes send the number|ok send me the delivery boy number|haan number bhejo|haan address bhejo
haan time dijiye|haan time do|seri delivery boy number anuppunga|சரி, நம்பர் அனுப்புங்க
சரி, டெலிவரி பாய் நம்பர் குடுங்க|சரி நேரம் குடுங்க|ஆமா அட்ரஸ் அனுப்புங்க|yes send details
yes send it to the correct address|haan sahi address pe bhejo|हाँ सही पते पर भेज दो
சரி, சரியான அட்ரஸ்க்கு அனுப்புங்க|seri, sariyaana address ku anuppunga
சரி அவங்க வீட்டு அட்ரஸுக்கு அனுப்புங்க|ok i understand|yes i saw that
சரி புரிஞ்சுது|theek hai samajh gaya|ok understood
சரி நான் ஆபீஸ்ல தான், அனுப்புங்க|ஆமா நான் ஊர்ல தான், அனுப்புங்க|haan main hi bahar hu, bhej do
seri naan veliya dhaan, anuppunga|சரி ஒரு மணிக்கு வாங்க
nahi dikkat hai|வேணாம் கேன்சல் பண்ணிடுங்க|नहीं कैंसिल कर दो|नहीं वापस भेज दो
yes i will try to be home
seri avarukku kudunga|haan cancel nahi chahiye
haan papa ko de jana|haan chacha ji ke ghar bhej do|haan bhabhi wale ghar pe bhej do
haan bhaiya ke paas bhej do|haan aap hi rakh lo|haan main khud le lunga|haan wahan bhej do
haan koi aur din|haan kal shaam se pehle|haan kal shaam tak|jaisa aap chahe|haan jab time mile
haan bol raha hai|haan mummy ne kaha|haan wait karo|haan cash nahi hai|haan landmark bhi likho
हाँ हो सकता है|हाँ चाचा जी के घर भेज दो|हाँ रख दो|हाँ कैश नहीं है|हाँ वहाँ भेज दो
हाँ बुआ को दे जाना|हाँ किसी और दिन|हाँ कल शाम से पहले|हाँ नहीं हो सकता
seri enga akka veetla kudunga|aama enga amma veettukku anuppunga|amma veetu address ku anuppunga
seri neenga vachukonga|seri vachukonga|aama oru naal anuppunga|seri vera naal anuppunga
aama naan vandhu vaangikkaren|seri naan akka veetla irukken, anuppunga|aama athai veetukku anupunga
seri irukkattum|aama office la irupen|aama night anuppunga|seri appuram anuppunga|aama anga kudunga
seri maama veetla dhaan irukkom, anuppunga|aama kaasu illa|seri address maathi anuppunga
சரி எங்க அக்கா வீட்டுல குடுங்க|ஆமா அத்தை வீட்டுக்கு அனுப்புங்க|சரி நீங்க வச்சுக்கோங்க
சரி வச்சுக்கோங்க|ஆமா அங்க குடுங்க|சரி ஒரு நாள் அனுப்புங்க|அம்மா வீட்டு அட்ரஸ்க்கு அனுப்புங்க
சரி நான் அக்கா வீட்ல இருக்கேன், அனுப்புங்க|சரி வேற நேரம் அனுப்புங்க|சரி இருக்கட்டும்
ஆமா நான் வந்து வாங்கிக்கிறேன்|ஆமா மெதுவா அனுப்புங்க|சரி நேரம் மாத்தி அனுப்புங்க|ஆமா காசு இல்ல
"""


@pytest.mark.parametrize("text", lines(YES_TO_ONE))
def test_a_yes_in_everyday_words(text: str) -> None:
    assert yes(text)


@pytest.mark.parametrize(
    "text", lines(YES_WITH_A_PART, YES_WITH_SMALL_TALK, YES_IN_MORE_WAYS, YES_IN_A_HURRY)
)
def test_a_yes_with_small_talk(text: str) -> None:
    assert yes(text)


@pytest.mark.parametrize("text", lines(NOT_TO_ONE, FRIENDLY_WORDS, NOT_IN_A_HURRY))
def test_what_only_sounds_like_a_yes(text: str) -> None:
    assert not yes(text)


YES_TO_TWO = """
oh right, tomorrow is sunday. monday evening is fine|ok monday evening then
oh kal sunday hai, theek hai somvar shaam kar do|haan somvar shaam bhej do
अरे कल रविवार है, ठीक है सोमवार शाम भेज दीजिए|oh naalaiku sunday ah, seri thingal evening ok
அட நாளைக்கு ஞாயிறு, சரி திங்கட்கிழமை சாயங்காலம் வாங்க
"""
NOT_TO_TWO = """
ok sunday|sunday is better|yes sunday evening|kal hi bhejo, sunday ko|haan sunday ko hi bhejo
monday nahi sunday ko|seri nyayiru vaanga|ok tuesday evening|sunday or monday evening|monday
हाँ रविवार को ही भेजो|ஞாயிறு வாங்க
"""


@pytest.mark.parametrize("text", lines(YES_TO_TWO))
def test_noticing_the_sunday_takes_nothing_from_a_yes(text: str) -> None:
    assert yes(text, TWO, TWO_DAY)


@pytest.mark.parametrize("text", lines(NOT_TO_TWO))
def test_a_wish_for_the_sunday_is_no_yes(text: str) -> None:
    assert not yes(text, TWO, TWO_DAY)


YES_TO_ADDRESS = """
yes 46-A is correct|yes save it|that is my new address|yes thats the right address|yes update it
haan yahi mera address hai|haan pata sahi hai, save kar lo
haan naya wala sahi hai|ab address theek hai
हाँ यही मेरा नया पता है|जी पता बिल्कुल सही है|हाँ बदल दीजिए
aama idhu dhan en address|address correct dhan, save pannunga|ஆமா இதுதான் புது அட்ரஸ்
அட்ரஸ் சரியா இருக்கு
yes 46-A|yes the pincode is right too|haan 46 sahi hai|haan 46-A hi hai|haan isi pate par bhejo
haan pincode bhi sahi hai|address ok|हाँ 46 सही है|हाँ इसी पते पर भेजो|पता एकदम सही लिखा है
yes send it to the correct address|yes that is where i live now
yes i live there|haan yahan bhejo|हाँ अपडेट कर दीजिए
हाँ मैं यहीं रहता हूँ|ஆமா இந்த அட்ரஸ்க்கு அனுப்புங்க|ஆமா அப்டேட் பண்ணுங்க
aama adhe address dhan|ஆமா இந்த அட்ரஸ் தான்|சரியான அட்ரஸ் தான்|yes rose street is right
"""
NOT_TO_ADDRESS = """
yes 48-A is correct|yes but the street is wrong|yes and bring it tomorrow|address galat hai
haan pata galat hai|no thats the old address|yes 560039|अरे पता गलत है|அட்ரஸ் தப்பு
yes 46-B|yes its 47-A rose street|haan par pincode galat hai|haan landmark bhi likho|yes old address
haan gali number 4 bhi|yes add the landmark also|हाँ पर मकान नंबर 47 है|yes no changes|address illa
haan purana address|aama adhu pazhaya address|yes change the time
haan time badal do|aama neram maathunga
yes correct the pincode
"""


@pytest.mark.parametrize("text", lines(YES_TO_ADDRESS))
def test_a_yes_to_an_address(text: str) -> None:
    assert yes(text, ADDRESS)


@pytest.mark.parametrize("text", lines(NOT_TO_ADDRESS))
def test_not_a_yes_to_an_address(text: str) -> None:
    assert not yes(text, ADDRESS)


@pytest.mark.parametrize(
    "text",
    lines("""
    yes both|both are correct|haan dono sahi hai|dono theek hai, kar do|rendum seri|ரெண்டும் சரி
    हाँ पता और दिन दोनों सही हैं|yes the address and the time are right
    yes update the address and bring it tomorrow evening|address um time um seri
    """),
)
def test_one_yes_to_two_things(text: str) -> None:
    assert yes(text, BOTH)


def test_change_it_may_mean_the_day() -> None:
    assert not yes("yes change it", BOTH)


@pytest.mark.parametrize(
    "text",
    lines("""
    yes switch it|yes change to online|ok i will pay online|haan online kar do|haan badal do
    haan upi se kar dunga|जी ऑनलाइन कर दीजिए|aama maathidunga|seri gpay la pannidren|ஆமா மாத்துங்க
    yes please change it|yes online is better|ok will pay through gpay|haan cash nahi hai mere paas
    haan online hi karunga|haan phonepe se kar dunga|haan link bhej do|theek hai card se de dunga
    हाँ ऑनलाइन ही करूंगा|हाँ यूपीआई से दे दूंगी|जी लिंक भेज दीजिए|aama cash illa
    sure, i can pay now|yes, gpay works|haan paytm kar dunga abhi|हाँ प्रीपेड कर दीजिए
    हाँ गूगल पे से कर दूंगी|ஆமா ஆன்லைன்ல பே பண்றேன்|ஆமா ஆன்லைன்ல கட்டிடறேன்|ஆமா பிரீபெய்டா மாத்துங்க
    then switch it to online|please switch to online payment
    seri online la pannidren|aama link anuppunga|ஆமா ஆன்லைன்ல பண்ணிடறேன்|சரி லிங்க் அனுப்புங்க
    haan please online payment option par switch kar dein|yes please use the online option
    haan online wala option theek hai|yes switch to online mode|ஆமா ஆன்லைன் ஆப்ஷன் ஓகே
    हाँ, ऑनलाइन पेमेंट का ऑप्शन कर दीजिए
    """),
)
def test_a_yes_to_online_payment(text: str) -> None:
    assert yes(text, PREPAID)


@pytest.mark.parametrize(
    "text",
    lines("""
    yes i will pay cash|haan cash hi dunga|no online|online nahi|seri cash dhan kudupen
    haan online nahi cash dunga|no cash is fine|yes but cash|haan cash hi theek hai|ok cash ready
    yes change the address|haan pata badal do|aama address maathunga|yes change the day
    haan online nahi|yes i have cash|ஆமா காசு தான் குடுப்பேன்|yes no changes
    yes the other option|haan cash wala option|yes but which option|haan option batao|use cash
    """),
)
def test_not_a_yes_to_online_payment(text: str) -> None:
    assert not yes(text, PREPAID)


@pytest.mark.parametrize(
    "text",
    lines("""
    yes send it back|yes return it please|yes i dont want it|ok cancel it|haan wapas le jao
    haan cancel kar do|haan nahi chahiye|हाँ वापस भेज दो|जी रद्द कर दीजिए|aama return pannidunga
    aama venaam|s return dhan venum|ஆமா வேண்டாம்|சரி ரிட்டர்ன் பண்ணுங்க|yes please|haan pakka return
    yes take it away|yes i dont need it anymore|ok no need, return it|yes reject it
    yes dont bring it|haan bhej do seller ko|haan seller ko bhej do|हाँ सेलर को वापस भेज दो
    seri seller ku anuppunga|yes please, do it fast
    i am sure, cancel it|haan wapas le lo|haan ab nahi chahiye|haan cancel hi karna hai|हाँ कैंसिल
    haan papa ne bhi bola cancel hi kar do|haan mat bhejo|ji haan return karwa do|हाँ वापस ले लो
    जी कैंसिल कर दीजिए, धन्यवाद|हाँ मत भेजो|aama cancel dhan|aama thevai illa|ஆமா தேவையில்ல
    ஆமா கேன்சல் பண்ணிடுங்க|aama thiruppi anuppidunga|cancel sari|venaam cancel pannidunga
    yes return it, i already bought another one|yes i have changed my mind|yes, no longer needed
    yes send it back to the seller|yes please, sorry for the trouble|haan nahi lena mujhe
    haan maine dusra le liya hai, cancel kar do|haan rehne do cancel kar do|जी हाँ, वापसी कर दीजिए
    aama vera vaangitten, cancel pannunga|aama anuppa venaam|ஆமா திரும்ப எடுத்துக்கோங்க
    ஆமா அனுப்ப வேணாம்|हाँ नहीं लेना है
    yes start the return|yes please start the return process|yes please arrange the return pickup
    haan return ka process shuru kar dijiye|हाँ रिटर्न की प्रक्रिया शुरू कर दीजिए
    """),
)
def test_a_yes_to_a_return(text: str) -> None:
    assert yes(text, RETURN)


@pytest.mark.parametrize(
    "text",
    lines("""
    yes send it|ok bring it tomorrow|haan bhej do|haan chahiye|mat cancel karo|dont return it
    हाँ भेज दो|हाँ चाहिए|aama anuppunga|aama venum|cancel pannaadhinga|ஆமா அனுப்புங்க|ஆமா வேணும்
    yes i want it|ok wednesday evening|haan par ek baar bhej do|no keep it|haan rakho|mat lautao
    haan cancel mat karo|aama cancel venaam|ஆமா கேன்சல் வேண்டாம்|yes i still want it|yes no changes
    haan wapas mat bhejo|haan lekar aao|aama thiruppi anuppaadhinga|nahi bhej do
    seller ko mat bhejo|haan seller ko mat bhejo|dont send it to the seller|सेलर को मत भेजो
    haan seller ko nahi bhejna|seller ku anuppaadhinga|seller ku anuppa venaam
    seller ko wapas mat bhejo
    சரி செல்லருக்கு அனுப்பாதீங்க|हाँ सेलर को वापस मत भेजो|do not return it to the seller
    yes dont send it back|nahi mujhe chahiye|हाँ रख लूंगा|ille venum anuppunga|haan le lunga
    नहीं मुझे चाहिए|yes i will take it|haan mummy le lengi|இல்ல வேணும்
    हाँ वापस मत भेजो|nahi le aao|no bring it|yes dont take it back
    yes start|yes start the delivery|haan shuru kar do|return process mat karo
    haan return process batao|yes what is the return process|haan delivery kar dijiye
    """),
)
def test_not_a_yes_to_a_return(text: str) -> None:
    assert not yes(text, RETURN)


@pytest.mark.parametrize(
    "text",
    lines("""
    yes book it and after that dont message me again|haan bhej do aur uske baad message mat karna
    ok confirm, stop messaging me, my phone never rests|हाँ भेज दो, फिर मैसेज मत करना
    seri anuppunga, adhukku apram message pannaadhinga|சரி அனுப்புங்க, இனிமே மெசேஜ் பண்ணாதீங்க
    haan kar do, bas ab whatsapp pe aur message mat karna|thik hai book karo, or mujhe list se hatao
    हाँ भेजिए, और मुझे अपनी लिस्ट से हटा दीजिए|சரிங்க அனுப்புங்க, இதோட மெசேஜ் நிறுத்திடுங்க
    पक्का कर दो और अपनी लिस्ट से मेरा नंबर निकाल दो|हाँ बुक कर दो, पर इसके बाद संदेश मत भेजना
    हाँ कर दो, बस अब व्हाट्सएप पर और मैसेज मत करना|yes book it and then no more texts
    seri book pannunga, apram en number ah list la irundhu eduthudunga|yes fine, unsubscribe me
    yes please book, but i dont want any further messages|haan theek hai, par ye msg ab band karo
    ஆமா அனுப்புங்க, அப்புறம் இந்த மாதிரி மெசேஜ் வேண்டாம்|ok confirm, then take me off your list
    """),
)
def test_a_stop_after_the_yes_leaves_it_a_yes(text: str) -> None:
    assert yes(text)


@pytest.mark.parametrize(
    "text", lines("stop messaging me|ok stop|haan message band karo|no, and stop messaging me")
)
def test_a_stop_alone_is_no_yes(text: str) -> None:
    assert not yes(text)


def test_without_a_question_nothing_was_shown() -> None:
    assert what_we_showed(()) is None
    assert what_we_showed((TemplateRef("ask_day_slot"),)) is None
