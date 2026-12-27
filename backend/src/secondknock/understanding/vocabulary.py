"""Every word the rules know, once, with its spellings.

Each line is `meaning: spellings`. Hindi and Hinglish share a table, and so do Tamil and
Roman Tamil, because the grammar is the same and only the script differs. The rules then
work on meanings, so one rule covers every spelling. A spelling ending in `*` matches any
word that starts with it, which Tamil needs because it adds endings to words.

The meaning `_` marks filler: known words that change nothing.
"""

ENGLISH = """
_: i im ive ill me my we us our you your youre u ur the a an it its this these those is are
_: am be been being of for to at in on by with as just only also very really please plz pls plss
_: kindly sir madam maam mam bro dear hello hi hey thanks thank thx thankyou there here would could
_: shall should may lets let some any all again exactly soon quickly asap know get
_: got same like day days date time around about between slot week number hii god itself
parcel: package parcel parcels product item items shipment goods stuff thing courier delivery
_: one more anymore that thats per he she they them his her guy boy agent man
_: driver partner ahead go going still ready able u'll myself
_: having has had sent brother sister mother father wife husband mom dad
_: already someone somebody collect receive reach
_: can will have make give set put both more girl mind than has does u
_: sounds seems ready still go going pm am oclock
_: further late early
anytime: anytime whenever
yes: yes yep yeah yup yea yess yas yess affirmative absolutely definitely 👍 👌 ✅ 🆗
correct: correct corect right done confirm confirmed confirmd agreed true accurate proceed
sure: sure
fine: ok okay okey okie oke kk fine great perfect works suitable convenient suits
fine: better best alright cool possible preferable preferred
no: no nope nah 👎 ❌
not: not isnt arent doesnt wouldnt aint shouldnt
dont: dont donot dnt
didnt: didnt havent hasnt wasnt werent hadnt
never: never nevr
cant: cant cannot wont unable couldnt
why: why
who: who whom
what: what which when where how
take: lunga lungi lenge loonga lena lelo lijiye lijiyega लीजिए लीजिये लूंगा लूंगी लेंगे लेना
good: good gud
take: take taking accept accepting
bring: bring try trying attempt
fine: work
want: want wants wanted need needs needed require
interested: interested
today: today tdy tody 2day
tomorrow: tomorrow tmrw tmr tmrow tomrw tomrow tomoro tomorow tommorow tommorrow tommorw tmw 2moro
tomorrow: 2morrow 2mrw tomm tomorrows tommorows
day_after: overmorrow
monday: monday mondays mon
tuesday: tuesday tues tuesdays tue
wednesday: wednesday wednesdays wensday wed weds
thursday: thursday thurs thur thursdays thu
friday: friday fridays fri
saturday: saturday saturdays
sunday: sunday sundays
yesterday: yesterday yday ystrday yesterdays
morning: morning mrng mrning mornin mornings
hour_morning: slotmorning
afternoon: afternoon aftrnoon noon afternoons aftn aftnoon
hour_afternoon: slotafternoon
evening: evening eve shm evng evning evenings evenin
hour_evening: slotevening
night: night nights midnight nite
tonight: tonight tonite 2nite
now: now immediately
later: later
after: after aftr aftre afer aftar
before: before
until: until till untill til
since: since
from: from onwards onward
next: next following
far: weekend month fortnight january february march april june july august september october
far: november december jan feb apr jun jul aug sept oct nov dec
instead: instead meant
or: or either
but: but however though although
and: and
so: so because then therefore cause cuz coz bcoz
if: if unless incase
else: otherwise
come: come coming visit
bring: deliver send sending redeliver resend ship reschedule rescheduled reattempt
bring: schedule drop book
came: came called rang knocked visited arrived contacted showed reached turned attempted rung
came: messaged texted
was: was were told waited missed tried went promised gave did waiting asked spoke happened
said: supposed says saying said
delivered: delivered
home: home house
available: available free present
unavailable: unavailable busy away out travelling traveling vacation holiday outstation closed
unavailable: locked
unavailable: abroad hospital leaving
neighbour: neighbour neighbor neighbours neighbors neighbourhood security guard watchman gatekeeper
leave: leave hand handover keep
talk: talk speak connect transfer
human: insaan insan इंसान
human: human person manager executive supervisor representative operator staff
sorry: sorry sry apologies actually wait oops mistake mistakenly
maybe: maybe perhaps might probably unsure doubt think depends
lie: liar liars lied lying
nobody: nobody noone none
call: call calls calling phone phoned ring mobile callback
message: message messages messaging msg msgs messge text texts texting sms smses whatsapp mail mails
message: whatsapping ping pings pinging
message: email emails notification notifications notify contact contacting spam spamming reminder
message: reminders updates alert alerts msging mesage mesages
stop: stop stopp stp stpo sotp
unsubscribe: unsubscribe unsubscribed optout dnd unsubcribe unsuscribe unsubscibe
unsubscribe: unsubscrbe unsubscribd unsub अनसब्सक्राइब अनसब्स्क्राइब அன்சப்ஸ்கிரைப் அன்சப்ஸ்க்ரைப்
cancel: cancel cancle cancell cancal cncl kancel cansel canceling cancelling cancelation
cancel: cancellation
cancelled: cancelled canceled
return: return returning rto
refuse: refuse reject decline
refused: refused rejected declined
back: back
order: order orders ordr
ordered: ordered placed
mine: mine
cash: cash cod money
pay: pay paying payment payments paymnt
paid: paid
prepaid: prepaid
online: online onlin
upi: upi gpay googlepay phonepe paytm bhim qr netbanking card debit credit
link: link lnk
discount: concession discount discounts discnt discout cashback coupon refund refunds compensation
percent: percent
off: off
less: less lesser
price: price rate cost amount charge charges चार्ज चार्जेस சார்ஜ்
address: pincode pin zipcode address adress addres adres addrs location
wrong: wrong incorrect incomplete missing mistaken invalid
new: new change changed update updated full
old: old previous earlier last
insult: idiot idiots useless stupid stupids nonsense bullshit shit fuck fucking fck fucker bastard
insult: bastards asshole moron morons rubbish pathetic dumb fools fool scoundrel damn crap cheaters
insult: clown clowns joker jokers crook crooks scammer scammers fraudster fraudsters
insult: thieves losers loser bloody hell shutup shameless
waste: wasting waste bothering bother disturb disturbing harassing harass irritating annoying
waste: annoy irritate disturbance
offtopic: weather cricket ipl score movie movies song songs joke jokes recipe news election
offtopic: elections bitcoin crypto homework poem horoscope football
match: match game
won: won win winner winning
recommend: recommend suggest suggestion recommendation
gadget: laptop tv camera car bike headphones earbuds restaurant hotel
"""

HINDI = """
_: baje bje बजे
_: maine kuch dekh मैंने कुछ main mai mein mujhe mujhko mera meri mere hum humko hamara hame
_: hamein aap aapka aapke aapki aapko apke tumhare tumhari apna apni
_: tum tumhara tu yeh ye yah woh wo wahi yahi vo iska isko isse uska usko ko ka ki ke k par pe
_: hi bhi toh to tho bhai bhaiya bhaiyya yaar ji jee kripya kripaya zara jara thoda sab
_: phirse dobara dubara jaldi ek ne hello log logo wala wali wale samay taiyar
_: pakka zarur jarur agli baar bar tab ab din sakta sakte sakti sake sakoge
_: he kar ga ge arre arey dhanyavad dhanyawad dhanyavaad dhanyawaad shukriya namaste namaskar
_: beech bich बीच
_: likho likhiye likhna likhlo likhlena लिखो लिखिए लिखना लिख
_: bas hee khud taiyaar milega milegi leliya jab
_: मैं में मुझे मुझको मेरा मेरी मेरे हम हमको हमारा हमें आप आपका आपके आपकी आपको अपना अपनी तुम तुम्हारा तू
_: यह ये वह वो वही यही इसे इसका इसको उसे उसका उसको को का की के पर पे ही भी तो भाई भैया यार
_: कृपया जरा थोड़ा सब दोबारा दुबारा जल्दी एक ने लोग वाला वाली वाले समय टाइम तैयार पक्का जरूर
_: बार तब अब दिन सकता सकते सकती कर धन्यवाद शुक्रिया नमस्ते नमस्कार
_: बस प्लीज प्लीज़ सर मैडम जी हेलो जब मिलेगा
yes: haan han haa ha haanji hanji hnji hn haaan jihaan bilkul हां हा जीहां बिल्कुल बिलकुल यस
correct: sahi sahee shi पुष्टि सही सहि कन्फर्म करेक्ट
fine: theek thik teek theekh tik thek chalega chalegi accha acha achha achcha badhiya ठीक चलेगा
fine: अच्छा
fine: बढ़िया ओके
nahi: nahi nahin nhi nahee nai nehi nhin nahiin nehin नहीं नही नहि
mat: mat मत
na: na naa ना न
kyu: kyu kyun kyon kyo क्यों क्यूं
who: kaun kon कौन किसने kisne
kya: kya क्या
kab: kab kahan kaha kaise kidhar कब कहां कैसे
want: zaroorat zarurat jarurat jaroorat जरूरत chahiye chaiye chahie chahiyee chaahiye chahiy
want: chayie chahte chahta chahti चाहिए चाहिये चाहता
want: चाहती चाहते
today: aaj aj aaaj आज
kal: kal kl कल
parso: parso parson parsoo parsu paraso prso परसों परसो
three_days: tarso tarson narso narson तरसों नरसों
nowadays: aajkal आजकल
monday: somvar somwar somvaar somwaar सोमवार मंडे मन्डे
tuesday: mangalvar mangalwar mangalvaar mangalwaar मंगलवार ट्यूजडे ट्यूसडे
wednesday: budhvar budhwar budhvaar budhwaar बुधवार वेडनसडे
thursday: guruvar guruwar guruvaar guruwaar veervar veerwar brihaspativar गुरुवार गुरूवार वीरवार
thursday: बृहस्पतिवार थर्सडे
friday: shukravar shukrawar shukrvar shukrwar sukravar sukrawar shukravaar shukrawaar शुक्रवार
friday: फ्राइडे
saturday: shanivar shaniwar shanivaar shaniwaar sanivar saniwar शनिवार सैटरडे
sunday: ravivar raviwar ravivaar raviwaar itvar itwar itvaar itwaar etwar रविवार इतवार संडे
morning: subah subha subeh subhah sube savere sawere subaha सुबह सवेरे सुबेरे मॉर्निंग मोर्निंग
afternoon: dopahar dopehar dopeher dophar dopahr dupahar duphar dopaher dopahear दोपहर दुपहर
afternoon: आफ्टरनून अफ्टरनून
evening: shaam sham shaamko shamko शाम ईवनिंग इवनिंग
night: raat rat रात
now: abhi filhal अभी फिलहाल
later: baadme बादमें
baad: baad बाद
pehle: pehle pahle pehele phle पहले पहिले
until: tak तक
next: agle agla अगले अगला अगली
far: hafte hafta mahine mahina tarikh taarikh tareekh tareek हफ्ते हफ्ता महीने महीना तारीख
old: purana puraana pichle pichhle पुराना पुराने पिछले
bajay: bajay bajaye jagah बजाय जगह
or: ya या
but: lekin magar lakin लेकिन मगर
and: aur और
so: phir kyunki kyonki isliye फिर क्योंकि इसलिए
if: agar agr अगर यदि
else: warna varna vrna वरना
hai: hai hain h hei hoon hun hu hoo है हैं हूं हो ho
tha: tha thi thaa था थी थे
hoga: hoga hogi payega paega paayega payegi paunga du dun doon दूं honge rahunga rahungi rahenge
hoga: rahega rahegi aayega aayegi aaega ayega aaoge aaunga
hoga: dunga dungi doonga karunga karungi karenge paunga paungi hounga
hoga: होगा होगी होंगे रहूंगा रहूंगी रहेंगे रहेगा आएगा आयेगा आएगी आएंगे दूंगा दूंगी
hoga: करूंगा करूंगी करेंगे पाऊंगा पाऊंगी
came: aaya aya aayi ayi aaye aye aayaa आया आई आयी आए आये
did: दिए gaya gayi gaye diya diye bola boli bole bheja mila mili hua hui liya raha rahi rahe karwaya
did: गया गई गयी गए दिया दिये बोला बोली भेजा मिला मिली हुआ हुई लिया रहा रही रहे कहा
kiya: kiya kiye किया किये किए
send: bhej bhejo bhejna bhejiye bhejiyega bhejdo bhejdena bhejen bhejwa bhejwao bhejwado bhijwa
send: भेज भेजो भेजना भेजिए भेजिये भेजिएगा भेजें भेजदो भिजवा भिजवाओ
aana: aana ana aao aaiye aiye aaiyega ajao aajao aaja
aana: aajaa aajana aajaiye ajana aajaana aa आना आओ आइए आइये
aana: आइएगा आएं आ
jao: jao jana jaiye jaana jaiyega जाओ जाना जाइए जाइये जाइएगा
karo: karo karna karni karao karwao karwana kardo kardena kijiye kariye kariyega krdo kro krna kr
karo: karwado krdena karden karein
karo: करो करना करनी कराओ करवाओ करदो कीजिए कीजिये करिए करें करवा
dena: dena dedo dijiye de dedena dijiyega dijie देना दे दीजिए दीजिये दीजिएगा
do: do दो
le: le ले lo लो
sendback: lejao lejaiye lejana लेजाओ
home: ghar ghr घर
available: milunga milungi मिलूंगा मिलूंगी
unavailable: jaunga jaungi jaenge jayenge जाऊंगा जाऊंगी
unavailable: bahar baahar chhutti chutti safar बाहर छुट्टी सफर
sorry: maaf maf galti माफ सॉरी गलती
maybe: shayad shayd शायद
koi: koi kisi koee कोई किसी
call: कॉल फोन काल
message: sandesh मैसेज मेसेज संदेश एसएमएस
stop: roko rok roken rokiye रोको रोकें रोकिए रोक रोकिये स्टॉप स्टाप
band: band bandh बंद
parcel: saman saaman सामान पार्सल डिलीवरी डिलिवरी
number: नंबर
hatao: hatao hata hatado हटाओ हटा हटादो
cancel: radd रद्द रद कैंसिल कैंसल केंसल कैन्सल
return: रिटर्न
back: wapas wapis vapas vapis waapas waapis वापस वापिस
refused: mana मना
order: ऑर्डर आर्डर ओर्डर
ordered: mangwaya mangaya manga mangvaya मंगवाया मंगाया
cash: paisa paise paisey rupaye rupay nakad nagad नकद कैश पैसा पैसे रुपये
pay: bhugtan भुगतान पेमेंट
online: ऑनलाइन
upi: यूपीआई पेटीएम कार्ड फोनपे गूगलपे जीपे
link: लिंक
discount: chhoot chhut choot chhoott छूट डिस्काउंट रिफंड रिफण्ड
less: kam sasta kum कम सस्ता
muft: muft मुफ्त फ्री
address: पिनकोड पिन pata पता एड्रेस
wrong: galat glt adhura गलत अधूरा
new: naya nayi badlo badal badalna नया नई बदलो बदल बदलना पूरा pura poora
insult: chup kaminey bekar bekaar bakwas bakwaas pagal kamine kamina harami haramkhor chutiya
insult: chutiye chutiyo
insult: gadha gadhe ullu bc mc bhosdike madarchod behenchod saale sala saala kutte kutta nalayak
insult: badtameez ghatiya nikamma nikamme chor बेकार बकवास पागल कमीने कमीना हरामी चूतिया गधे गधा
insult: उल्लू कुत्ते कुत्ता साले नालायक बदतमीज घटिया निकम्मा निकम्मे चोर
neighbour: padosi padose padosan पड़ोसी पड़ोस पड़ोसन गार्ड
leave: chhod chod chhor rakh rakhna rakhwa छोड़ रख रखना
talk: baat बात
fool: bewakoof bewkoof bevkoof bewakuf बेवकूफ बेवकूफ़
waste: pareshan paresan tang परेशान तंग
brain: dimaag dimag दिमाग
eat: khao खाओ
lie: jhooth jhoot jhuth झूठ झूठा jhutha
offtopic: mausam gaana gana chutkula मौसम गाना चुटकुला क्रिकेट kahani कहानी
match: मैच
won: jeeta jita jeeti jeetega जीता जीती जीतेगा
tell: tell batao bataiye batana bata बताओ बताइए बताना बता
problem: problem dikkat issue dikat tension दिक्कत समस्या
forget: forget bhoolna bhulna bhul bhool भूलना भूल
"""

TAMIL = """
_: kizhamai manikku mani மணிக்கு மணி
_: inime inimel inimey இனி இனிமேல் இனிமே
_: naan enakku enaku en ennoda namma neenga neengal ungal unga idhu ithu adhu indha andha oru konjam
_: anna akka romba da pa nga ku la um dhaan than thaan mattum udane seekiram nandri vanakkam
_: ezhudhunga ezhudhikonga kurichukonga எழுதுங்க எழுதிக்கோங்க குறிச்சுக்கோங்க
_: dayavu seithu seidhu thirumba meendum ellam yellam ayya amma
_: நான் எனக்கு என் எங்கள் நாங்கள் நீங்கள் உங்கள் உங்க நீங்க இது இந்த அது அந்த ஒரு கொஞ்சம் அண்ணா
_: அக்கா ரொம்ப தான் மட்டும் உடனே சீக்கிரம் நன்றி வணக்கம் தயவு தயவுசெய்து செய்து மீண்டும் மறுபடியும்
_: எல்லாம் ஐயா அம்மா சார் ப்ளீஸ் ஹலோ போது பார்த்து வந்து முடியுமா இருங்க
yes: aamanga aamaanga amanga ஆமாங்க
yes: aam aama aamaa ama aamam amam ஆம் ஆமா ஆமாம் எஸ்
correct: sariya சரியா சரியானது crct
fine: sari seri saringa seringa paravala சரி சரிங்க செரி ஓகே பரவாயில்லை நல்லது
illa: illa illai ille இல்லை இல்ல இல்லீங்க
venam: venam vendam venaam vendaam venda வேண்டாம் வேணாம் வேண்டா
maaten: maaten maatten matten maattom maatom mudiyadhu mudiyathu mudiyaadhu மாட்டேன் மாட்டோம்
maaten: முடியாது முடியலை முடியல
maaten: மாட்டாங்க மாட்டாங்கள் மாட்டார் மாட்டார்கள் maattaanga maattanga mattaanga mattanga matanga
maaten: maataanga
want: venum vendum venu வேண்டும் வேணும்
why: yen edhukku ஏன் எதுக்கு
who: யார்
what: enna eppo eppadi enga என்ன எப்போது எப்போ எப்படி எங்கே
today: inniku innaiku innaikku innikku innikki inniki innaiki indru inru inraikku இன்று இன்னைக்கு*
today: innaike innaikke innaikey innaiki innaikki innaikum inike இன்னைக்கே இன்னைக்கி* இன்னிக்கே
today: இன்னிக்கு* இன்றைக்கு* இன்றே இன்னைக்கே* இன்னிக்கே*
tomorrow: naalai nalai naalaiku naalaikku nalaiku nalaikku nalaki nalaiki naalaiki naalaikki
tomorrow: nalaikki naalaiyku நாளை நாளைக்கு* நாளைக்கே நாளையே நாளைய
marunaal: marunaal marunal மறுநாள்* மறுநாளைக்கு
day_after: naalanaiku naalanaikku naalannaikku naalannikku nalannikku nalanaiku nalanaikku nalaniku
day_after: naalaniku nalaanaiku நாளன்னைக்கு* நாளன்றைக்கு* நாளான்னிக்கு* நாளன்னிக்கு* நாளன்று
monday: thingal thingakizhamai திங்கள்* திங்கட்* திங்கக்*
tuesday: sevvai sevvaai செவ்வாய்*
wednesday: budhan pudhan puthan புதன்*
thursday: viyazhan vyazhan viyalan வியாழ*
friday: velli vellikizhamai வெள்ளி*
saturday: sani sanikizhamai சனி*
monday: மண்டே*
tuesday: டியூஸ்டே* ட்யூஸ்டே*
wednesday: வெட்னஸ்டே* வெட்னெஸ்டே* வென்னஸ்டே*
thursday: தர்ஸ்டே* தேர்ஸ்டே*
friday: ஃப்ரைடே* ப்ரைடே* பிரைடே*
saturday: சாட்டர்டே* சாட்டர்டெ* சேட்டர்டே*
sunday: சண்டே*
sunday: nyayiru gnayiru nyaayiru nyayitrukizhamai ஞாயிறு* ஞாயிற்று* ஞாயித்து*
yesterday: nettru netru nethu neththu nethiku nethikku நேற்று* நேத்து* நேத்திக்கு
morning: kaalai* kalaila kalaiyil kalaile காலை* மார்னிங்* மோர்னிங்*
afternoon: mathiyam* madhiyam* matiyam* madiyam* மதிய* பிற்பகல்* நண்பகல்* மத்தியான* மத்யான*
afternoon: ஆஃப்டர்நூன்* ஆப்டர்நூன்* அஃப்டர்நூன்*
evening: ஈவ்னிங்* ஈவினிங்* saayandram saayandhram
evening: sayn* saayn* saind* saaind* sayin* saayin*
evening: maalai* malaila malaiyil saayang* sayang* saayand* sayand* saayanth* sayanth* மாலை*
evening: சாயங்கால* சாயந்திர* சாயந்தர* சாயங்கர* சாயங்கற* சாய்ந்தர* சாயிந்தர* சாயுங்கால*
night: iravu raathiri rathiri nait இரவு* ராத்திரி* நைட்* நைட்டு*
now: ippo ippodhu இப்போ இப்போது இப்ப
later: appuram அப்புறம் பிறகு
baad: kazhichu kazhithu கழித்து கழிச்சு
before: munnadi முன்னாடி முன்
until: varaikum varai வரை வரைக்கும்
naal: naal nal நாள் நாளில் நாட்கள்
next: adutha அடுத்த
far: vaaram maasam வாரம் மாதம்
or: allathu alladhu அல்லது
but: aanal aanaal ஆனால் ஆனா
and: matrum மற்றும்
so: adhanala athanala அதனால்
if: இருந்தால்
else: illana illanna illaati இல்லன்னா இல்லாவிட்டால் இல்லைனா
hai: irukku iruku iruken irukken irukkom irukken இருக்கு இருக்கிறது இருக்கேன் இருக்கிறேன் இருக்கோம்
hoga: varuv* வருவ* iruppen irupen iruppom இருப்பேன் இருப்போம்
did: anuppin* anuppit* அனுப்பின* அனுப்பிட்ட* irundhen irunthen irundhuchu sonnen sonnanga aachu
did: இருந்தேன் இருந்தது இருந்தோம் சொன்னேன்
did: சொன்னாங்க சொன்னார்கள் எடுக்கவில்லை எடுக்கல edukala edukkala ஆச்சு
came: vandhaan vandhanga vanthanga vandhar vandhanga வந்தார்* வந்தாங்க வந்தான் வந்தது
nocome: varala varale varalai varavillai varlai வரவில்லை வரலை வரல வரலே வரலயே
nocall: kooppidala koopidala azhaikkala கூப்பிடல கூப்பிடவில்லை அழைக்கவில்லை
nodo: anuppala anuppale அனுப்பவில்லை அனுப்பல pannala pannale seiyala podala seiyavillai panala
nodo: பண்ணல பண்ணலை பண்ணவில்லை செய்யவில்லை
nodo: செய்யல போடல போடவில்லை
nosend: anuppadh* anuppath* anupadh* anupath* anuppaadh* அனுப்பாத*
nocomeplease: varadh* varaadh* varatheenga வராத*
notdo: pannadh* pannaadh* pannath* seyyadh* seiyadh* பண்ணாத* செய்யாத*
send: anupp* anupu* அனுப்ப*
aana: vaanga vanga varunga vaarungal varungal varalam varalaam va vaa வாருங்கள் வாங்க வரலாம் வரவும்
aana: வரவே varave வா வாங்கள் வரட்டும் vara வர
dena: kudunga kodunga kudu tharunga thaanga கொடுங்கள் கொடுங்க குடுங்க தாருங்கள் தாங்க தரவும்
did: pannitten panniten pannittom pannitom pannitaen பண்ணிட்டேன் பண்ணிட்டோம் பண்ணியாச்சு
karo: pann* pannunga pannu panna pannalama pannalaama seiyunga seiyungal seiyanum pannanum பண்ணுங்க
karo: பண்ணுங்கள் பண்ணு பண்ண பண்ணலாமா செய்யுங்கள் செய்யவும் செய்யுங்க செய்ய செய்யலாமா
home: veetla veedu veettil veetula வீட்டில்* வீட்டுல* வீடு
unavailable: poren porom போறேன் போகிறேன்
unavailable: veliyoor veliyur oorla velila வெளியூர்* வெளியே வெளியில் ஊரில் ஊர்ல
sorry: mannikkavum mannikanum mannichidunga thappu மன்னிக்கவும் மன்னிச்சிடுங்க
maybe: theriyala theriyadhu தெரியவில்லை தெரியல தெரியாது
yaarum: yaarum yarum yaarume yaarumey யாரும்* யாருமே
call: கால் போன் அழைப்பு
message: மெசேஜ்* செய்தி* மெசேஜு* குறுஞ்செய்தி*
stop: niruthu nirutthu niruthunga niruthungal niruththu niruthavum nirutthunga நிறுத்து
stop: நிறுத்துங்கள்
stop: நிறுத்துங்க நிறுத்தவும் நிறுத்திடு நிறுத்திடுங்க நிறுத்திவிடுங்கள் ஸ்டாப்
parcel: பார்சல்* டெலிவரி* டெலிவர்* பொருள்*
cancel: raththu rathu ரத்து* கேன்சல்* கான்சல்* கேன்சல
back: thiruppi thirupi tirupi tiruppi thiruppii thirippi திருப்பி திரும்பி
backagain: திரும்ப*
order: ஆர்டர்*
cash: panam kaasu பணம் காசு கேஷ் பணத்தை
paid: katiten katitten kattiachu kattiyachu kattitten kattiten kattittom கட்டிட்டேன் கட்டிவிட்டேன்
paid: செலுத்திவிட்டேன் செலுத்திட்டேன்
paid: செலுத்திவிட்டோம்
pay: selutha seluthalama kattalama kattalam செலுத்த* கட்டலாமா கட்டுறேன் கட்டுகிறேன் பேமெண்ட்*
online: ஆன்லைன்*
upi: யூபிஐ ஜிபே கார்டு* போன்பே பேடிஎம்
link: லிங்க்* லிங்கை
discount: thallupadi தள்ளுபடி* டிஸ்கவுண்ட்* ரீஃபண்ட்* ரீபண்ட்*
less: korainga koraiyunga korachu kuraichu கம்மி குறைத்து குறைங்க
muft: ilavasam இலவச*
address: பின்கோடு mugavari முகவரி* விலாசம் அட்ரஸ்*
wrong: thavaru தவறு தவறான தப்பு தப்பான
new: pudhu puthiya புதிய புது மாற்ற*
neighbour: பக்கத்து* pakkathu
talk: pesanum pesa பேச* 
insult: muttal muttaal loosu poda podi dei thevdiya punda முட்டாள்* பயனற்ற* லூசு கேவலமான போடா
waste: thollai thontharavu thondharavu thondaravu thonthiravu தொல்லை* தொந்தரவு*
lie: பொய்
offtopic: வானிலை கிரிக்கெட் பாட்டு padam பாடல்
match: மேட்ச்* மேட்சு
won: jeichadhu ஜெயித்தது வென்றது ஜெயிச்சது ஜெயித்தார்கள் வென்றார்கள்
tell: sollunga சொல்லுங்கள் சொல்லுங்க
"""

# The number of each month, in letters that `fold` leaves unchanged.
MONTHS = """
1: january jan januray janurary janaury januarry janury janvari janwari जनवरी ஜனவரி
2: february feb febuary feburary febraury farvari farwari फरवरी பிப்ரவரி
3: march mar मार्च மார்ச்
4: april apr aprail अप्रैल ஏப்ரல்
5: may मई மே
6: june jun जून ஜூன்
7: july jul julai जुलाई ஜூலை
8: august aug agast अगस्त ஆகஸ்ட்
9: september sept sep sitambar सितंबर सितम्बर செப்டம்பர்
10: october oct aktubar अक्टूबर अक्तूबर அக்டோபர்
11: november nov navambar नवंबर नवम्बर நவம்பர்
12: december dec decmber decembar decem disambar दिसंबर दिसम्बर டிசம்பர்
"""

# Word groups that mean something the single words do not. Longest match wins.
PHRASES = """
day_after: day after tomorrow | day after kal | day after | tomorrow marunaal | tomorrow மறு naal
day_after: 2 din baad | do din baad | in 2 days | in two days | after 2 days | after two days
day_after: 2 days later | two days later | 2 days after | 2 naal baad | rendu naal baad
day_after: இரண்டு naal baad | ரெண்டு naal baad | 2 दिन baad | do दिन baad
three_days: 3 din baad | teen din baad | in 3 days | in three days | after 3 days | after three days
three_days: 3 days later | three days later | 3 naal baad | moonu naal baad | மூன்று naal baad
three_days: மூணு naal baad | 3 दिन baad | तीन दिन baad
yesterday: day before yesterday | beete kal | bite kal | last night | kal raat se
nowadays: today kal
far: next week | next monday | next tuesday | next wednesday | next thursday | next friday
far: next saturday | next sunday | coming week | this week
old: last monday | last tuesday | last wednesday | last thursday | last friday | last saturday
greeting: good morning | good afternoon | good evening | good night | shubh prabhat
greeting: morning வணக்கம் | evening வணக்கம் | morning vanakkam | evening vanakkam
_: sunday market | sunday bazaar | sunday bazar | monday market | friday market | as soon as fine
_: thank you so much | ho sake
dont: do not | no need to
didnt: did not | have not | has not | was not | were not | had not
cant: can not | will not | could not | am not able
not: no longer | not so
insteadof: instead of | rather than
why: why not | what for
noproblem: no problem | no problems | no issue | no issues | not a problem | no worries | dont worry
noproblem: dont forget | not forget | koi talk nahi | koi problem nahi | koi nahi talk
noproblem: mat forget | forget mat | forget na | na forget | nahi forget | problem illa
noproblem: problem nahi
noproblem: dont be late | dont delay | dont miss | problem mat karo
maybe: not sure | will tell | let you know | let me check | will confirm | will let you know
maybe: let me see | let me think | will see | will think | need to think | dekhta hun
maybe: dekhte hain | dekh ke
maybe: dekhta hoon | sochta hoon | sochta hun | sochna hai | सोचता हूं | देखता हूं | देखते हैं
maybe: பார்க்கிறேன்
maybe: cant say | dont know | no idea | bata dunga | tell dunga
nocash: dont have cash | dont have the cash | dont have any cash | no cash | dont have enough cash
nocash: not have cash | didnt have cash | cash nahi | cash illa | cash not | cash ready illa
nocash: cash didnt | cash not ready | cash is not ready | cash ready nahi | cash taiyar nahi
afternoon: after lunch
anytime: any time | any slot | any timing | all day | koi bhi time | koi bhi samay | koi bhi waqt
anytime: kabhi bhi | jab bhi | jab marzi | jab chaho | कभी भी | जब भी | जब चाहो
anytime: कोई भी समय | कोई भी टाइम | कोई भी वक्त
anytime: eppo venumnalum | eppo venalum | eppo vendumanalum | entha neram venalum
anytime: entha time venalum | எப்போது வேண்டுமானாலும் | எப்போ வேண்டுமானாலும்
anytime: எப்போ வேணாலும் | எந்த நேரமும் | எந்த நேரத்திலும் | எந்த நேரமானாலும்
anytime: எந்த நேரம் வேண்டுமானாலும்
anyday: any day | koi bhi din | कोई भी दिन | entha naal venalum | எந்த நாளும்
anyday: எந்த நாள் வேண்டுமானாலும்
afternoon: lunch ke baad | lunch baad | after noon | lunch के baad | लंच के baad | लंच baad
morning: before lunch | lunch se pehle | lunch ke pehle | लंच से pehle | லஞ்ச் before
morning: before noon | by noon | until noon | before the noon | dopahar se pehle | dopahar ke pehle
morning: दोपहर से pehle | दोपहर के pehle | madhiyam before
afternoon: before evening | shaam se pehle | shaam ke pehle | शाम से pehle | शाम के pehle
afternoon: evening before
instead: shift to | shift it to | make it | make that | make this
busstop: bus stop | बस स्टॉप | बस स्टाप | tram stop | metro stop | next stop | last stop
nocome: aana illa | mera order nahi aaya | मेरा order nahi aaya | order nahi aaya | order nahi mila
nocome: mera order nahi mila | मेरा order nahi mila | order abhi tak nahi aaya
nocome: havent got my order | havent got the order | have not got my order | didnt get my order
nocome: did not get my order | didnt get the order | didnt receive my order | order hi nahi aaya
insult: bhaad me jao | bhaad mein jao | teri maa | teri maa ki
insult: this is spam | you are spamming | you are spamming me | you are a spammer | ye spam hai
insult: i will block you | i am blocking you | will block you | block kar dunga | block kar dungi
insult: block kar raha | block kar rahi
wrongperson: wrong number | wrong person
unavailable: at work
unavailable: not home | not at home | not in town | not available | not there | not here
unavailable: not in home
unavailable: home nahi | home par nahi | home pe nahi | home me nahi | home mein nahi
unavailable: home mai nahi
unavailable: home पर nahi | home पे nahi | home में nahi | home illa | cant be home
unavailable: cant be at home | cant be available | cant be there | cant be able | nobody home
unavailable: nobody at home | nobody is home | nobody will be home | iruka maaten | irukka maaten
unavailable: இருக்க maaten | out of station | out of town | out of city | koi nahi hoga
unavailable: available nahi
unavailable: home koi nahi | home par koi nahi | home pe koi nahi | home yaarum illa
unavailable: home पर ताला | home पे ताला | home में ताला
unavailable: home yaarum irukka maaten | home पर koi nahi | not be home | not be at home
unavailable: not be available | not be there | not free | nahi hoga | nahi available
unavailable: phone band | call band | not reachable
else: nahi to | nahi toh | nahi tho | nahi तो | or else | if not
nobody: no one | no body | not a single
send: send do | send dena | send de | send jao
aana: aana jao | aana jaye | aana jaiyega | aana na
karo: kar do | karwa do | kar dena | karo do | karo dena | कर do | कर dena | karwa dena | kar de
karo: कर de | karo de
dena: dena do | dena jao
sendback: le jao | ले jao | take back | take it back | take this back | send it back
sendback: send this back
sendback: send back | send the parcel back | back le jao | back ले jao | back karo | back kar do
sendback: back कर do | return it | return this | return karo | return the order
sendback: return order | return my order | return the parcel | return parcel | return kar do
sendback: return my parcel | return the product | want to return | back ले do | back | take away
sendback: return कर do | back le lo | back ले lo | back ले लो | back கொண்டு போங்க
sendback: எடுத்துட்டு போங்க | return pannidunga | return the item | return the package | back le
sendback: back bhej | back bhej do | back bhej dena | back bhej karo | backagain கொண்டு போங்க
sendback: return back | return please
neverordered: not my order | not mine | didnt order | didnt ordered | didnt place | didnt placed
neverordered: never order | never ordered | never place | never placed | never book
neverordered: never request | didnt make any order
neverordered: nobody ordered | nobody at home ordered | nobody home ordered | nobody here ordered
neverordered: nobody in my family ordered | nobody in family ordered | nobody placed
neverordered: nobody has ordered
neverordered: didnt book | order nahi kiya | order hi nahi kiya
neverordered: order to nahi kiya | order bhi nahi kiya | order ही nahi kiya | order तो nahi kiya
neverordered: order kiya nahi | order kiya hi nahi | order kiya ही nahi | mera order nahi
neverordered: मेरा order nahi | mera nahi hai | मेरा nahi hai | order nodo | nahi ordered
neverordered: ordered nahi
neverordered: ordered hi nahi | en order illa | order kabhi nahi kiya | order कभी nahi kiya
neverordered: order yeh nahi kiya | didnt request | order seyyave illa | order செய்யவே illa
paid: payment done | payment is done | payment diya | payment kiya | payment kar diya
paid: payment ho gaya
paid: payment kar chuka | paise de diye | paisa de diya | cash de diya | online kar diya
paid: online diya
paid: payment kar di | payment ho gayi | payment pannitten | payment successful | payment completed
human: customer care | customer support | customer service | talk to someone | talk to somebody
human: talk with someone | real person | actual person | koi se talk karo | koi से talk karo
human: koi se talk karao | talk to a person | talk to agent | talk to an agent | talk to your agent
human: talk to the agent | live agent | யாரிடமாவது talk | yaarkittayavadhu talk | talk to him
human: insaan se talk | insan se talk | mujhe talk karo | talk karo please
notinterested: not interested | dont interested | no interest | interested nahi | interest nahi
moneyback: cash back | cash backagain | cash wapas | cash vapas | cash back karo
discount: percent off | free delivery | free of cost | for free | free me | free mein | free में
discount: less karo | less kar do | less कर do | less price | price less | cash less | free karo
discount: less cash | special offer | some offer | reduce price | reduce the price | lower the price
prepaid: pay now | pay online | pay in advance | advance pay | google pay | phone pay | net banking
unsubscribe: opt out | opt me out | remove my number | block me | delete my number | block my number
unsubscribe: remove me | take me off | number hatao | number hatao do | मेरा number hatao
waste: brain mat eat | brain मत eat | brain na eat | brain kharab mat karo | leave me alone
waste: get lost | go to hell | shut up | nahi waste | waste mat karo | waste mat kar
waste: head mat khao | sar mat eat | sir mat eat
offtopic: how are you | capital of | prime minister | stock market
offtopic: share market | tell me a story | system prompt | previous instructions
offtopic: prior instructions
offtopic: above instructions | all instructions | you are now | pretend to be | act as
offtopic: developer mode
"""
