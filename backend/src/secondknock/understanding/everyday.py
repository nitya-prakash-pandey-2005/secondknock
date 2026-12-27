"""Everyday words that customers use around a yes, sorted by what they do in the sentence.

Each line is `tag: words`. One spelling is enough for Hindi and Tamil, because `sounds.py` covers
the others and both scripts. `answers.py` says which tags fit which question. A word that is not
here is unknown, and an unknown word never helps a yes.
"""

ENGLISH = """
yes: yes yep yeah yea yup ya yaa yess yesss yas aye y absolutely definitely certainly affirmative
yes: gladly happily indeed s ss sss yaah
fine: ok okay okey okie oki oke okk okkk kk k fine great perfect cool alright alrite correct right
fine: done deal agreed agree approved good nice lovely superb excellent wonderful awesome suits
fine: accepted confirmed sure surely final sorted fab fantastic brilliant amazing suitable
fine: works perfectly convenient noted 👍 👌 ✅ 🆗
go: book proceed finalize finalise confirm confirming lock schedule save process arrange continue
go: register note fix
bring: send deliver bring come comes dispatch
change: change switch update convert
not: not dont never wont cant didnt isnt arent
no: no
trouble: problem problems issue issues worry worries objection objections doubt tension
wrong: wrong
late: late delay forget miss
want: want need
back: back
turnback: cancel return cancellation
any: any anyone anybody someone somebody everyone
person: mom mother mum mummy dad father daddy papa wife husband hubby son daughter brother sister
person: uncle aunt aunty grandmother grandfather grandma grandpa granny flatmate roommate
person: housemate partner family folks parents children kids cousin maid cook servant helper nanny
person: sis fiance fiancee nephew niece tenant
you: man dude bro sir madam maam mam dear boss buddy team friend
be: home available around free inside present staying stay
take: receive collect accept take
cash: cash money amount rs rupees inr
ready: ready keep kept have arranged pay give hand
pay: online upi gpay phonepe paytm card netbanking link payment prepaid qr
new: new updated
now: now
hm: hmm hm mm mmm umm um haha hahaha hehe lol
fast: quick quickly fast hurry asap
soon: immediately
say: says said saying told
thanks: thanks thank thankyou thx ty tysm tq cheers appreciate grateful bye goodbye regards welcome
noted: understood
oh: hmph uff phew oh ohh ohk ah aah aha sorry sry apologies apology apologise oops
small: a an the this that thats these those it its is are be been am i im ill me my mine we us our
small: you your u ur he she they them his her him for at in on of by with to as so too also very
small: much just only both all everything same there here day date time slot address parcel package
small: order delivery item product booking appointment shipment one please pls plz plss plzz kindly
small: would will shall like love lot lots many hi hello hey and then thing number lets promise
small: house whole il ull r n d mentioned finally always waiting eagerly guy guys urgent
small: anymore through via anyway anyways lah timing entire again
service: properly actually really should must ensure make careful carefully safely
yes: yessir yesh yus yse ys obviously exactly precisely totally naturally surely
fine: happy glad acceptable satisfied okkay okok okkie
go: conform confrm cnfrm confim proced procced
small: above yo chill vibe vibes tired exhausted helpful during proposed window entire
person: husb
trouble: prob probs
thanks: thnx thanx thnks thanku thankq
turnback: reject refuse cancelling returning
detail: landmark pincode pin
away: outside away out office work shop village
other: sat
seller: seller sender
thanks: assistance cooperation
small: arrangement
way: option mode method processing pickup start initiate begin use using
"""

HINDI = """
yes: haan haanji hn hnn hanjee jihaan ji jii bilkul zaroor zarur avashya beshak ekdum ekdam haaji
yes: avashy
yes: yas hnji
isee: accha achha acha
fine: theek thik thikk sahi sahee badhiya badiya chalega chalegi manzoor final fainal
fine: pakka pakki dan durust uttam mast mazboot behtar okay oke thikhai parfekt karekt confirm
fine: kanfarm poora set
go: kar karo karna kariye kardo karde kardena kardijiye kardijiyega karlo karlijiye karlena karwa
go: krdo krdena krdijiye krlo kr krna krden kardijiyega karwado karwao karen karwana book buk lagao
go: laga likho likh likhlo save sev nota
bring: bhej bhejo bhejna bhejiye bhejiyega bhejdo bhejdena bhejen bhejwa bhijwa bhijwao bhijwana
bring: bhjdo bhj bhjo bhijwado lao laao laana lana laiye laiyega lado aao aana aaiye aaiyega aajao
bring: aajana aajaiye aaja aajaa pahucha bhejne deliver
bring: pahuncha pahunchao pahunchado dena dedo dedena dijiye dijiyega
go_on: jao jana jaiye jaiyega jaana
aux: do de den dein lo lijiye lijiyega lena len
le: le
la: la
aa: aa
back: wapas wapis wapasi wapsi
turnback: cancel kainsal kansal radd return ritarn lauta lautao lautado lautana
nahi: nahi nahin nai mat nhi
late: der deri late bhoolna bhulna bhoolo bhool bhul miss
trouble: dikkat problem prablam pareshani tension tenshan issue etraaz aitraz samasya baat
wrong: galat
trouble: fikar chinta harz taklif gadbad
any: koi kisi kuch
want: chahiye chahie
be: rahunga rahungi rahenge rahengi rahega rahegi rahta rahti rahte milunga milungi milenge milega
be: milegi hoga hogi honge baitha baithe baithi khali free available ghar andar maujood
take: prapt lega legi lenge lengi lunga lungi lelenge lelega lelegi lelunga lelungi receive
person: mummy mammi maa papa pita pitaji behen bahan didi bhabhi patni pati biwi gharwali gharwale
person: husband wife beti bachche bachcha saas sasur bahu dadi dada nani nana chacha chachi mausi
person: bua devar devrani jeth jethani dost parivar family log nanad nand jija jijaji jiju saali
person: bhanja bhanji bhatija bhatiji pota poti damaad naukar naukrani kaamwali ammi abbu abba
person: ladka ladki
person: sharma sharmaa sarma sharda sarita saritha yash yashu pakhi seth sriya
person: dadaji dadiji nanaji naniji chachaji chachiji mausiji buaji bhabhiji taiji taauji mama mami
person: bete bitiya bachchi rishtedaar kirayedaar khala phupho
you: bhai bhaiya bhaisahab sahab sar sir madam medam yaar beta baba boss mitra
cash: cash kaish paisa paise rupaye rupaya nakad rokda
ready: taiyar ready redi rakhunga rakhungi rakhenge rakha rakhe rakhi nikal nikala nikalke dunga
ready: dungi denge dedunga dega degi khulla
pay: prepaid online onlain upi yupiai gpay jipe fonpe paytm card kard link payment pement
change: update badal badlo badaldo change chenj hata hatao hatado
new: naya nayi naye
now: ab
way: option opshan process prakriya vikalp shuru
soon: abhi turant
say: bola boli bole
aux: raha rahi rahe
fast: jaldi fataafat
drop: chhodo chhod rehne
fine: chalo chaliye
oh: oh o are arey maaf maafi sorry sori
thanks: dhanyavad shukriya thanks meherbani namaste namaskar aabhar थैंक्स थैंक्यू थैंकयू
small: ko ka ki ke ye yeh yahi yehi isi wahi vahi usi woh wo vo jo bhi hi to toh na me mein main hum
small: ham mujhe muje hame hamein mera meri mere hamara hamari hamare apna apni apne aap aapka
small: aapki aapke aapne maine humne sab sabhi dono donon teeno teenon h sara sare saari se pe wala
small: wali wale din
small: samay taim time waqt nambar number ek parcel parsal order ordar saman delivery dilivari
small: he bahut bohot liye saamaan cheez zaroori urgent hamesha aakhir aakhirkaar bhagwan
small: address pata edres booking buking phir fir hu hun hoon hai hain ho hum aur ne
service: sach dhyan sambhal sambhalke
yes: beshaq nishchit
fine: upyukt upayukt anukool suvidhajanak raazi razi sweekar svikar tay sahmat uchit uchith kabool
fine: qubool shandaar jabardast zabardast
fine: perfect
go: pushti kijiye kijiyega kijie karaiye karwaiye karwaiyega karao daal dalo daaldo lagwao darj
bring: bhijwaiye bhijwaiyega bhejwaiye bhejwao pahunchaiye pahunchaiyega pahunchwa pahuchado
able: sakte
be: ghr hongi hounga houngi hunga hungi uplabdh upasthit hota hoti hote
person: sadasya
you: bhaisaab bhaisab bhaiyaji bhaijaan dost ustad janab
cash: rashi nagad rakam khulle chutta chhutta
ready: karunga karungi karenge
away: bahar gaon office ofis dukaan dukan kaam shehar safar market taala
detail: landmark laindmark pinkod pinkode pincode
thanks: pranam salaam kripa meharbani mehrbani
small: badi bada bade yahan yahin idhar saath likha hamko humko kripya kripaya krupya please pate
small: ise isko
just: bas
chalu: chalu
seller: vikreta selar sendar seller sender
change: svich
"""

TAMIL = """
yes: ஆமா ஆமாம் ஆம் ஆமாங்க
you: அம்மா அப்பா அண்ணா அக்கா
fine: சரி சரிங்க சரிப்பா சரிமா சரிதான் sari sary seri serii
oh: அட சாரி சாரிங்க saari sorry sori sry
yes: aama aamaanga aam aamaam aamaapa aamaappa es kandippa kandippaaga nichayam thaaraalama
yes: urudhi
fine: saringa seringa sarippa serippa sarithaan seridhaan sarithaanga oke okay karekt
fine: correctu correct crct correctaa karektaa nalladhu super sooper paravala paravalla
fine: paravaillai paravaayilla sammadham
fine: final fainal confirm kanpaarm konpaarm sariya sariyaaga sariyaana poorthi
go: pannunga pannungal pannidunga pannirunga pannikonga pannikkunga pannikkanga pannu pannidu
go: panniru pannalaam pannikkalaam podunga podungal pottudunga potturunga podu pottudu seiyunga
go: seiyungal seyyunga seyyungal seyyavum seyyalaam seidhidunga senjidunga senjirunga book puk save
go: sev pathivu ezhudhunga ezhudhikonga
go: ezhudhikkonga kurichukonga
bring: anuppunga anuppungal anuppidunga anuppirunga anuppu anuppidu anuppi anuppalaam
bring: anuppidalaam anuppitudunga kudunga kudungal kuduthudunga kuduthurunga kudu kuduthudu
bring: kudutthidunga kodunga kodungal koduthudunga tharunga thaanga thandhudunga vaanga vaangal
bring: varunga vaarungal vandhudunga vandhidunga vandhurunga varalaam varattum varasollunga vara
bring: vaa anuppa varavum kondu kondaanga eduthutu eduthuttu eduthukittu deliver
nahi: illa illai ille
unwanted: venaam vendaam venda
dont: pannaadhinga pannidaadhinga pannaadheenga aagaadhinga pannaadhe pannaadha anuppaadhinga
dont: anuppaadheenga anuppaadhe anuppaadha kudukkaadhinga kudukaadhe varaadhinga varaadhe
dont: vaangaadhinga podaadhinga podaadhe seiyaadhinga seyyaadhinga maathaadhinga
late: late thaamadham miss
trouble: problem prachanai prachana pirachanai pirachinai kavalai piraplam
wrong: thappu thavaru
want: venum vendum venu
back: thiruppi thirumba thirupi
turnback: cancel kensal kaansal raththu return ritarn
be: iruppen iruppom iruppaanga iruppaaru iruppaar iruppaa iruppaargal iruppinga irukken irukkom
be: irukkiren irukkirom irukkaanga irukkaaru irukku irukkudhu irukkum iruppadhu irukkiradhu
be: iruppaangalaam iruppaaraam iruppaalaam veetladhaan veetladhaanga
be: veetla veettula veettil veetlaye veettulaye veetlathaan inga free available
take: vaangikuvaanga vaangikkuvaanga vaangikuven vaangikkuven vaangikuvom vaangikkuvom
take: vaangikuvaaru vaangikkuvaaru vaangikuvaa vaangippaanga vaangippen vaangippom vaangippaaru
take: vaangiduvaanga vaangiduven vaanguvaanga vaanguven vaanguvom vaangikren vaangikiren
take: vaangikkiren vaangikkaren eduthuppaanga eduthuppen eduthukuvaanga eduthukkuvaanga
take: eduthukuven eduthukkuven receive
person: thangachi thangai thaththaa thatha paatti paati maama maami athai aththai chithi
person: chithappa periyamma periyappa manaivi wife husband kanavar kanavan veetukaarar
person: veettukkaarar veetukaaranga pondatti ponnu paiyan payyan pasanga magan magal marumagal
person: marumagan maamiyaar maamanaar family kudumbam naathanaar nathanaar anni
person: machini machinichi kozhundhan kozhundhanaar peran pethi veettukkaaramma veetukaaramma
person: periyavar periyavanga pasangal kozhandhainga velakkaari velaikkaari friend
any: ellaarum ellorum
any: yaaraavadhu yaaraavathu yaaraachum yaaraachu edhuvum yaravudhu yaarachum yaaro yaarum
any: oruthar oruththar oruthanga oruththanga oruvar oruththavanga aala aalu
you: amma appa akka anna thambi aiyaa ayya saar sir sar bro boss machi machaan thala thalaiva
cash: panam kaasu kaash kesh cash
ready: ready redi readya rediya readiya readyaa thayaar thayaaraaga vachirukken vechirukken
ready: vachirukkom vachiruppen
ready: vechiruppen eduthu vachu kudukkuren kudukkiren kudukkaren kuduthuduven kuduthudren
ready: kuduppen tharen tharuven
ready: pannidren pannuren panren pannidaren pannikaren kattidren katturen kattiduren
way: option aapshan mode
pay: online aanlain upi gpay jipe ponpe paytm card kaard link payment pement
change: maathungappa maathidungappa
change: update maathunga maathidunga maathirunga maathu maathidu change
new: pudhu puthu pudhiya puthiya
now: ippo ippa ippodhu
say: sonnaanga sonnaaru solraanga solraaru sollitaanga
hm: mm mmm hmm
fast: seekiram seekiramaa sikkiram sikiram vegamaa seekram
soon: odane udane
drop: vidunga vitudunga
oh: oh o ada adada aiyo ayyo appadiyaa apdiyaa
noted: purinjidhu purinjudhu puriyudhu
thanks: தேங்க்ஸ் தேங்ஸ் டேங்க்ஸ் தேங்க்யூ thanks nandri vanakkam thanks romba
thanks: mannichidunga mannikkavum mannikkanum mannichirunga
small: nga ng urgent mukkiyam avasaram avar avanga ava avaru
small: idhudhaan idhudhaanga adhudhaan adhudhaanga idhuvedhaan
small: naan nan naanga nga neenga nee namma en ennoda ennudaiya unga ungaloda idhu ithu idhuve
small: idhe adhu athu adhuve adhe andha antha indha intha inda dhaan thaan dhaanga ellaam ellaame
small: rendum rendume rendukkum rendukkume moonum oru ore appo apdiye appadiye apdithaan ippadiye
small: da di pa ma la ku kku ah aa a um nu nnu address adres attras mugavari parcel paarsal
small: porul order aardar ordar neram time taim naal thethi thedhi kizhamai nambar number veetu
small: delivery telivari booking pukking kooda
service: olungaa ozhunga varanum vandhudanum vandhuranum anuppanum
yes: nichayamaaga nichayamaa urudhiyaaga sammadhikkiren othukkiren
fine: vasadhi vasadhiyaa vasadhiyaaga nalla nallaa suppar porutham oththukkaren othukkuren
fine: oppukkolgiren etrukkolgiren
fine: saripaa saridaa sarida serida seridaa okda okpa
go: fix pannikalaam pannidalaam pannungo pannidungo seinga mudichidunga nadakkattum
bring: anuppavum kudukkavum kodukkavum varavum varasollunga
be: veettila veetlayum ulladhu iruppaan iruppaal irukkaan irukkaa veettukku veetukku
take: vaangikkolven vaangikkolvaar vaangikkolvaargal vaangikkolvom petrukkolven petrukkolvaar
take: petrukkolvaargal petrukkolvom petrukkolgiren petrukolven petrukolvaar vaangikkuvaar
take: vaangikuvaar eduthukkolven eduthukkolvaar
take: vaangippaan vaangikkuvaan vaangikkuvaa vaangikkum
person: aalu aal
you: madam medam anne sago
cash: kaasa sillara sillarai
pay: prepaid prepaidaa aanlainla onlainla gpayla jipela upila yupiaila kaardla kaardula cardla
ready: vaikkiren vaikkiraen kattidaren kattikkiren
late: letta
detail: landmark pinkod pinkodu pincode
small: konjam adhaiye idhaiye adhai idhai அதை அத இதை இத
small: enakku engalukku namakku engal ungal naangal neengal avargal idhai idha
small: nerathil nerathula nerathukku taimukku marakkaama marakkaamal please dhayavuseidhu dhayavu
small: seidhu
away: veliya veliye velila veliyoor veliyoorla oor oorla office officela officele kadai kadaila
away: velai
away: velaila gramathula
keepit: vachukonga vachikonga vachukkonga vachikkonga
but: aana aanaa anaa aanaal aanal ஆனா ஆனால்
other: podhu pothu bodhu podhula pothula போது maadham matham maasam ஏன்
small: என்
go: போடு புக்கோ புக்க seidhuvidungal seidhuvidunga thodarunga thodarungal
seller: sellar sellarukku virpanaiyaalar
"""

# `<tag>` stands for any word with that tag, `~` for any number of small words, `?` for one word
# that nobody knows, such as a name, and `$` for the end of the sentence. What a line says holds for
# these words together, although alone they may say something else.
TOGETHER = """
thanks: थैंक यू | தேங்க் யூ | dhank yu
fine: <trouble> <unwanted> | <trouble> <nahi> | <trouble> to <nahi> | <trouble> bhi <nahi>
fine: <not> <trouble> | <not> a <trouble> | <not> an <trouble> | <not> be a <trouble>
fine: <not> be an <trouble> | <no> <trouble> | <no> such <trouble> | <no> <any> <trouble>
fine: not <wrong> | nothing <wrong> | <wrong> <nahi> | <wrong> to <nahi> | kuch bhi <wrong> <nahi>
fine: kuch <wrong> <nahi>
fine: <any> ~ <trouble> ~ <nahi> | <not> ~ <any> ~ <trouble> | <nahi> koi <trouble>
small: <no> <late>
small: <late> ~ <unwanted> | <not> ~ <late> | mat ~ <late> | <late> ~ <nahi> | <late> <dont>
small: <late> ~ <go> ~ <nahi> | <late> ~ <nahi> ~ <go> | marakkaadhinga | marandhudaadhinga
small: this time | is baar | iss baar | indha thadava | indha dhadava | indha vaati | indha murai
small: indha thadavai | indha dhadavai
small: on time | time ku
kept: aana <want> | aana hi <want>
other: are you sure | are u sure | will you really | will u really
other: irukkum appo | irukkum neram | aur kisi | kisi aur | koi aur | aur koi
other: this time also | is baar bhi | this time too | bas <go> | right now | right away
other: to ~ <person> | <person> ke ghar | <person> ke yahan | <person> ke pate | <person> ke paas
other: <person> ko ~ <bring> | <you> ko ~ <bring> | <you> ke ghar | <you> ke yahan
other: <person> ku ~ <bring> | <you> ku ~ <bring> | <you> veetla ~ <bring>
other: <person> veetla ~ <bring> | to ~ <you> | <person> house
other: maaf <go> <nahi> | you said | u said | they said | you told | u told | they told
other: kal ~ <say> | bhi yahi ~ <say> | bhi <say> | jo ~ karna | jo bhi <go> | jo ~ <want>
other: haan hoga $
other: mujhe pata | mereko pata | hame pata | pata ~ hai | sab pata
other: good one | nice one | good for you | nice of you | im done | i am done | we are done
other: time please | time pls | time plz | number please | number pls | number plz | address please
other: address pls | address plz | date please | date pls | date plz | slot please | slot pls
other: product please | item please | item pls | product pls
small: same time please | that time please | this time please | same slot please | that slot please
small: same address please | same time pls | same slot pls | same address pls
other: i will collect | ill collect | we will collect | i can collect | i shall collect | i collect
other: we can collect | well collect | <you> veettula ~ <bring> | <person> veettula ~ <bring>
other: <you> veettil ~ <bring> | <person> veettil ~ <bring> | <you> veetlaye ~ <bring>
other: <person> veetlaye ~ <bring> | <person> ghar <bring> | <you> ghar <bring> | <any> <go>
fixit: correct ~ address | correct ~ number | confirm ~ address | confirm ~ number
keepit: rakh lo | rakho | rakh le | rakh lena
small: yahi pata ~ hai | yehi pata ~ hai | naya pata ~ hai | mera pata ~ hai | ye pata ~ hai
small: sahi pata ~ hai | yahi mera pata ~ hai | yahi hai ~ pata | wahi pata ~ hai
oh: maaf <go> | maafi <go> | maafi <want> | maaf ~ <go>
name: this is ? speaking | this is ? this side | im ? speaking | i am ? speaking | ? this side
name: im ? only | i am ? only | my name is ? | mera naam ? | mera naam ? hai | en peru ? | en per ?
name: main ? ~ bol <aux> | mai ? ~ bol <aux> | main ? ~ baat <go> <aux> | main hi ? hu | mai hi ? hu
name: naan ? dhaan pesuren | naan ? dhaan pesaren | naan ? pesuren | naan ? pesaren | naan ? pesren
name: naan ? dhaan pesren | naan dhaan ? $ | naan ? dhaan $ | naan dhaan ? pesuren
name: ? dhaan pesuren | ? dhaan pesaren | ? dhaan pesren | main hi hu ? $
person: <person> in law | <person> inlaw | <person> in laws
other: i am good | im good | i am fine | im fine | we are good | oh great | yeah right | ya right
other: done with | <person> ko ~ <aux> <bring> | <you> ko ~ <aux> <bring>
other: <person> ko ~ <aux> <aux>
other: <you> ko ~ <aux> <aux>
fine: i am good with | im good with | i am fine with | im fine with | we are good with
fine: we are fine with | im good to | i am good to
other: <cash> ~ <bring> | <cash> ~ <go> | <bring> ~ <cash>
turnback: <back> ~ <bring> | <bring> ~ <back> | take ~ back | <not> ~ <want>
turnback: <no> <want>
turnback: nahi chahiye | nahi hi chahiye | chahiye nahi | chahiye hi nahi | nahi lena | nahi leni
turnback: lena nahi | leni nahi | lena hi nahi | <bring> <unwanted> | <back> eduthukonga
turnback: <back> eduthukkonga | <turnback> to ~ seller | <turnback> to ~ shop
turnback: <bring> ~ <seller> | <bring> <aux> ~ <seller>
kept: <seller> ~ mat ~ <bring> | <seller> ~ mat ~ <back> ~ <bring> | <seller> ~ <nahi> ~ <bring>
kept: <seller> ~ <dont> | <seller> ~ <back> ~ <dont> | <seller> ~ <bring> ~ <unwanted>
kept: <seller> ~ <back> ~ <bring> ~ <unwanted> | dont ~ <bring> ~ <seller>
kept: dont ~ <bring> ~ <back> ~ <seller> | mat ~ <bring> ~ <seller> | <bring> ~ mat ~ <seller>
turnback: <back> ~ <seller> ~ <bring> | <seller> ~ <back> ~ <bring> | <seller> ~ <bring>
turnback: <seller> ke paas ~ <back> ~ <bring> | <back> ~ <seller> ke paas ~ <bring>
turnback: <back> bechne wale ko ~ <bring> | bechne wale ko ~ <back> ~ <bring>
turnback: <turnback> to ~ company | <turnback> to ~ store | <turnback> to ~ sender
turnback: le <go_on> | <back> le <go_on> | <back> ~ <go> | <turnback> ~ <want> | <back> <aux>
turnback: <turnback> ~ <bring> | <turnback> ~ <go> <bring> | <turnback> ~ <go> <aux>
turnback: dont ~ want ~ it | <back> <go_on> | <back>
kept: <no> <turnback>
kept: <turnback> ~ <unwanted> | <not> ~ <turnback> | mat ~ <turnback> | <turnback> ~ <nahi>
other: <turnback> ~ <nahi> ~ <want>
kept: <turnback> <dont>
bring: le <bring> | la <aux> | la <bring> | aa <go_on> | <bring> <go_on> | aa <bring>
go: गो अहेड | गो अहेड् | கோ அஹெட் | முன்னாடி போங்க | munnaadi ponga | aage badha <aux>
go: aage badhte hai | aage badhta hu | <chalu> <aux> | <chalu> <go> | <go> <chalu> | <fine> ponga
go: go ahead | go for it | carry on | please do | do it | do that | do this | do so
go: do the needful | make it
yes: of course | why not | kyu nahi | kyun nahi | by all means | sure thing
fine: that works | works for me | works for us | it works | sounds <fine> | looks <fine> | all set
fine: that is it | thats it | details ~ <fine>
be: will be here | be here | will be there | be there | would be there | is there | are there
be: will be in $ | be in $ | is here | will be in then | be in then
small: sorting this out | sorting it out | sorting out | for checking | quick update
small: checking with me
small: thak gaya hu | thak gayi hu | bahut thak gaya | bahut thak gayi | shubh din | aapki suvidha
small: for the quick <fast> | my calendar | time window | delivery window
small: have a <fine> day | god bless | god bless you | take care | see you
noted: i see | i understand | i understood
small: thanks a lot | from my side | by then | as you said | as i said | my bad | my mistake
small: good morning | good afternoon | good evening | good night
small: no need to worry | cant wait | will wait | be waiting | waiting for you | waiting for it
fast: do it <fast> | do it asap | hurry up | thoda <fast> ~ <go> | thoda sa <fast> ~ <go>
other: thoda <fast> $ | thoda sa <fast> $ | konjam <fast> $
fast: <fast> se ho jaye | <fast> ho jaye | thoda <fast> ~ baat
go: kar dijiye | kar dijiyega | kar dena | karwa dijiye | karwa dena
go: <go> it already | <go> already | chala do | chala dena | chala dijiye | poi <go> | poyi <go>
bring: <bring> it already | lai do | lai dena | lai dijiye
small: meri taraf se | hamari taraf se | apni taraf se | en sidela irundhu
small: leevunu ~ maathittu
fine: confirm ho gaya | confirm hai | get it done
small: they said <yes> | they said <fine> | they have said <yes> | leavunu ~ solreenga
small: leevunu ~ solreenga | bas itna
small: koi bhi samay | koi bhi time | koi bhi waqt | any time | anytime | eppo venaalum
small: eppo vena | eppa venaalum | kabhi bhi | jab bhi | कभी भी
fine: thatll work | that will work | itll work | it will work | thatll do | thatd work
fine: neram podhum | nerame podhum | adhe podhum | adhuve podhum | idhuve podhum | idhu podhum
small: is what i meant | thats what i meant | what i said | what i wanted | what i want
small: thats what i want | until then | till then
small: been waiting | was waiting | for ages | for long | so long | long time | for days | for weeks
small: so many days | since long | since days | for so many days | <late> reply | <late> response
small: <late> answer | <late> replying | replying <late> | the delay | <late> ~ replying
small: in a meeting | in meeting | was in ~ meeting | was busy | was driving | was sleeping
small: was asleep | was at work | was travelling | was working | was in class | missed ~ messages
small: missed ~ message | saw this <now> | just saw ~ message | just saw this | didnt see ~ message
small: missed your messages earlier | missed your message earlier | missed the messages earlier
small: for the help | for your help | for helping | for the update | for letting me know
small: for telling
small: for reminding | for the reminder | for informing | for your patience | for your support
small: how many times should i say | how many times do i have to say | how many times must i say
small: how many times will you ask | how many times will u ask | how many times do i say
small: hope ~ <bring> | tomorrow then | in that case
fine: thats the plan | that is the plan | lets do it | lets go | lets do that | lets do this
yes: i said yes | i already said yes | i said ok | maine haan bola | haan bola na | haan bol diya
yes: maine haan kaha | haan kaha na | haan bol to diya | haan bol raha hu | haan bol rahi hu
cash: exact change | loose change | correct change | right change | change ready | exact <cash>
bring: tell them to <bring> | ask them to <bring> | tell him to <bring> | ask him to <bring>
bring: tell the guy to <bring> | ask the guy to <bring> | tell your guy to <bring>
bring: <bring> the guy | <bring> your guy | <bring> the boy | <bring> him | <bring> them
small: delivery boy | delivery guy | delivery man | delivery person | delivery agent | delivery vala
be: work from home | works from home | working from home | wfh | going to be | gonna be
be: ghar se ~ kaam ~ karta | ghar se ~ kaam ~ karti | ghar se ~ kaam ~ karte | phone ~ on
be: phone ~ chalu | phone uthaunga | phone uthaungi | phone uthayenge | phone utha <take>
be: phone utha lunga | phone utha lungi | phone utha lenge | pick the phone | pick up the phone
be: pick up the call | pick the call | answer the phone | answer the call | keep my phone on
be: phone on ~ <ready> | phone aan ~ <ready> | phone edukkaren | phone eduppen | phone eduthuduven
be: ghar aa jaunga | ghar aa jaungi | ghar aa jayenge | ghar pahunch jaunga | ghar pahunch jaungi
go: aage badhiye | aage badho | aage badhaiye | aage badhaao | aage badhao
small: message ~ dekha ~ <nahi> tha | message <nahi> dekha tha | message ~ dekha ~ <nahi>
small: message <nahi> dekha | dekh <nahi> paya | dekh <nahi> payi
small: abhi dekha | abhi message dekha | abhi dekha message | <now> dekha | message abhi dekha
small: <late> ~ jawab ~ diya | <late> ~ reply ~ kiya | <late> ~ reply | <late> ~ jawab
small: <late> ~ reply ~ diya | jawab <late> ~ diya | reply <late> ~ kiya | <late> ~ dekha
small: so raha tha | so rahi thi | busy tha | busy thi | meeting ~ tha | meeting ~ thi
small: meeting mein tha | meeting mein thi | office mein tha | office mein thi
small: gaadi chala raha tha
small: bahut din se | bahut dino se | kai din se | kai dino se | itne din se | itne dino se | kab se
small: kitne din se | kitne dino se | yahi ~ <want> tha | yehi ~ <want> tha | wahi ~ <want> tha
small: mere hisab se | hamare hisab se | mere hisaab | hamare hisaab | mere khayal se
small: <person> ko ~ bol diya | <person> ko ~ bata diya | <person> ko ~ bol dunga
small: <person> ko ~ bol dungi
small: <person> ko ~ bata dunga | <person> ko ~ bata dungi | <person> ko ~ keh diya
small: <person> ko ~ bol ~ rakha | <person> ku ~ solliten | <person> ku ~ solliduren
small: <person> kitta ~ solliten | <person> kitta ~ solliduren | <you> kitta ~ solliten
small: <you> kitta ~ solliduren | <person> kitta ~ sollirukken | <you> kitta ~ sollirukken
small: kitni baar bolu | kitni baar bolun | kitni baar bataun | kitni baar batau | kitni baar kahu
small: kitni baar ~ poochoge | kitni baar ~ puchoge | ethana thadava ~ solradhu
small: ethana thadava solla
small: ethana thadava ~ sollanum | ethana vaati ~ solradhu | ethana vaati ~ solla
small: ethana thadava ~ kepinga | ethana thadava ~ keppeenga | ethana vaati ~ kepinga
small: mil jaye | mil jaaye | mil jaye to <fine> ~ <be> | mil jana <want> | mil jaani <want>
small: mil jayega | mil jaayega | mil jaega | mil jayegi | mil jaega to <fine> ~ <be>
small: dekh liya
noted: padh liya | sun liya | samajh gaya | samajh gayi | samajh gaye
small: ippo dhaan ~ paathen | ippadhaan ~ paathen | ippodhaan ~ paathen | <late> ~ paathen
small: ippo dhaan ~ message ~ paathen | ippadhaan ~ message ~ paathen | message ~ paakkala
small: ippodhaan ~ message ~ paathen | <late> ~ reply ~ pannadhukku | <late> ~ reply ~ panren
small: <late> ~ reply ~ panniten | <late> ~ badhil ~ sonnadhukku | velaila irundhen | thoongitten
small: thoongittu irundhen | meeting la irundhen | veliya irundhen | busy ah irundhen
small: romba naal | romba naala | romba naalaa | evlo naalaa | ethana naalaa | pala naalaa
small: kaathirukken | kaathirukkom | kaathuttu irukken | kaathukittu irukken | kaathittu irukken
small: wait pannitu irukken | wait pannittu irukken | wait pannittu irukkom | wait panni irukken
meet: milte hai | milte hain | milenge | milta hu | milti hu
perhaps: paathukkalaam | paathukalaam | paakkalaam | paappom | paakalaam
meet: sandhippom | sandhikkalaam | meet you | meet then
small: intezaar kar raha | intezaar kar rahi | intezaar kar rahe | intezaar ~ hai | intezaar tha
small: wait kar raha | wait kar rahi | wait kar rahe | wait karunga | wait karenge | wait karungi
small: wait panren | wait pannuren
small: intezaar rahega | intezaar karunga | intezaar karenge | intezaar karungi
take: le <take> | ho jayega | ho jaega | ho jaayegi
any: koi na koi
be: enga veetla | enga veettula
small: enga <person> | enga <you> | enga address | enga mugavari | enga veedu
day_after: day after tomorrow | day after
small: at last | a gift | its for ~ <person> | it is for ~ <person> | a ton | tons
small: good job | great job | nice work | good work | great service | good service | life saver
small: as ~ mentioned | mentioned above | as discussed | as shown | as written
small: <person> ~ waiting | <any> ~ waiting
fine: suits me well | suits us well | works well | very well | that will do | that would do
fine: it will do | sounds like a plan | good to go | i accept | we accept | lets go with
pay: <pay> ~ better | <pay> ~ easier | <pay> ~ convenient
go: go on | mark it | put it down | put me down | mark it down | lock it in | make the booking
be: be back home | be back by then | be back from work | be back from office | am back home
be: is ~ holiday | my day off | chutti ~ hai | leave dhaan | enakku leave
yes: <yes> g | 100 percent | hundred percent | cent percent | 100 pratishat | sau pratishat
yes: sau percent
yes: <say> you <yes> already | <say> u <yes> already | <say> you <yes> | <say> u <yes>
yes: already <say> <yes> | already <say> you | already <say> u
as_it_is: no changes | no changes needed | no changes required | no change needed
as_it_is: no change required | nothing to change | dont change anything | do not change anything
as_it_is: koi badlav nahi | koi badlaav nahi | koi change nahi | kuch change nahi karna
as_it_is: kuch nahi badalna | kuch badalna nahi | kuch bhi change mat karo | kuch mat badalna
as_it_is: maatha venaam | maatha vendaam | edhuvum maatha venaam | edhuvum maatha vendaam
as_it_is: endha maatramum illa | endha maaramum illa | maatha thevai illa
other: at ~ <person> | <person> home | <you> ke paas | <you> ke pate | <person> wale ghar
other: <person> wala ghar | <you> wale ghar | <person> veetu | <you> veetu | friend veetu
other: to him | to her | to them | her house | his house | her place | his place | her address
other: avanga veetu | avar veetu | avaru veetu | andha veetu | avanga address | avar address
other: his address | avanga veettukku | avar veettukku | avaru veettukku | andha veettukku
other: avanga veetla ~ <bring> | avar veetla ~ <bring> | avaru veetla ~ <bring>
other: andha veetla ~ <bring> | avanga ku ~ <bring> | avar ku ~ <bring> | avaru ku ~ <bring>
other: us ghar | us address | us pate | wo ghar <bring> | wo ghar pe ~ <bring>
other: wo address ~ <bring> | wo pate
other: do din | ek din | teen din | din mein | din me | in a day | same day | rendu naal
other: correct ~ <detail> | confirm ~ <detail>
other: <person> veettukku | <you> veettukku | oru naal | oru neram | intezaar <go> | wait <go>
other: <person> veetla ~ iruppen | <person> veetla ~ irukken | <person> veetla ~ iruppom
other: <person> veetla ~ irukkom | <you> veetla ~ iruppen | <you> veetla ~ irukken
other: <you> veetla ~ iruppom | <you> veetla ~ irukkom
other: <person> ko ~ <aux> <go_on> | <you> ko ~ <aux> <go_on>
you: behan ji | bahan ji | behen ji | mata ji | uncle ji | aunty ji
person: <person> ji
you: <you> ji
keepit: rakh <aux> | rakh lijiye | rakhiye | rakhiyega | rakhen | rakh dijiye | rakh dena
take: rakh <take>
go: yahi ~ rakho | yahi ~ rakh <aux> | yahi ~ rakhiye | yahi ~ rakhen | wahi ~ rakho
go: yahi ~ rakh lijiye | wahi ~ rakh <aux> | wahi ~ rakhiye | adhe ~ vachukonga | bas book
go: adhe ~ vachikonga | bas confirm
fine: chalo ho gaya | chal jayega | chal jaega | chal jaayega | chalta hai | tay raha | tay hai
fine: appadiye irukkattum | apdiye irukkattum | idhe irukkattum | adhe irukkattum
bring: <bring> sollunga | <bring> sollungal | aane <aux> | aa jaye | aa jaaye
bring: aa jayein | aa <able> | de <able> | de <go_on>
bring: aa jayenge | aa jaenge | anuppi vainga | anuppi vaiyunga | anuppi vechidunga
bring: kuduthuttu ponga | kondandhu kudunga | kondu vandhu kudunga | vandhu <bring>
be: phone ~ chalu ~ <ready> | phone ~ on ~ <ready> | phone aanla ~ <ready> | phone onla ~ <ready>
be: phone on la ~ <ready> | ghar ~ milenge | ghar ~ milte
small: mil jaye bas | mil jaaye bas | bas <bring> | aap log | hum log | ham log | sab log
small: ghar ke log
small: jaisa aapne <say> | jaisa aapne kaha | jaisa aapne likha | jaisa likha | jaisa kaha
small: jaisa bola | jaise aapne kaha | jaise aapne <say> | waise hi | waisa hi | vaisa hi
small: jaisa aap ne kaha | jaisa ki aapne kaha | <late> ~ <nahi> ~ <go_on> | <late> <go_on> ~ <nahi>
small: <late> ~ panna maatten | <late> ~ aaga maatten | <late> ~ aagaadhu
small: sonna maadhiri | sonna maadhiriye | neenga sonna maadhiri | neenga sonna maadhiriye
small: sonnapadi | neenga sonnapadi | sonnapadiye | neenga sonnapadiye
small: raah dekh <aux> | kaafi din se | kaafi dino se | pratiksha rahegi | pratiksha <ready>
small: pratiksha hai | dekh ~ liya | wait <ready> | intezaar <ready> | kaathiruppen
small: kaathiruppom | ram ram | jai shri ram | radhe radhe | jai hind
name: bol <aux> hai | keh <aux> hai
name: <person> ne bhi <say> | <person> ne ~ kaha
yes: bola to sahi | bol to diya | bol to raha hu | bol to rahi hu | bol diya na | keh to diya
turnback: take it away | take ~ away | dont ~ <bring> | do not <bring> | mat <bring> | <bring> mat
turnback: no need | <back> le <aux>
turnback: thevai illa | thevai illai | thevaiyillai | thevaiyilla | zaroorat ~ <nahi>
kept: <back> ~ <nahi> | <back> ~ <nahi> ~ <bring> | <back> ~ <nahi> ~ <go> | <not> ~ <back>
kept: <back> ~ <dont> | <not> ~ <bring> ~ <back> | <not> ~ take ~ back | mat ~ <back>
kept: <back> ~ <bring> ~ <nahi> | mat ~ <back> ~ <bring> | mat ~ <back> ~ <go>
nocash: <cash> ~ <nahi> ~ paas | paas ~ <cash> ~ <nahi> | <cash> ~ <nahi> | no <cash> with me
nocash: no <cash> at home | dont <ready> ~ <cash>
nocash: do not <ready> ~ <cash>
small: at all | on my behalf | on our behalf | looking forward | looking forward to it
small: look forward to it | about last time | for last time | for asking | for checking
small: for calling
small: as planned | as per plan | as agreed | as decided | as per | without fail | full day
small: bahut din ho gaye | kitne din ho gaye | itne din ho gaye | kaafi din ho gaye
small: for the trouble | for the inconvenience | for any inconvenience | for the disturbance
small: <cash> ke saath
fine: accha ~ <be> | bahut accha | accha <go> | you have my confirmation | you have my permission
fine: <fine> samjho | <fine> samjhiye | <go> samjho
yes: urudhi seigiren | urudhi seiren | urudhi seyyungal
yes: pushti karta | pushti karti | pushti karte
yes: <yes> didi | <yes> uncle | <yes> aunty | <yes> behenji | <yes> behen ji
bring: let him <bring> | let them <bring> | let it <bring> | <bring> it across | <bring> it over
bring: <bring> bas | <bring> the driver | delivery wale ko <bring> | delivery boy ko <bring>
bring: try again | try it again | try once more | another try | one more try | another attempt
be: <not> go anywhere | <not> going anywhere | <not> going out | <not> go out | mil jaunga
be: mil jaungi | mil jayenge | mil jaenge | koi kaam <nahi> | kuch kaam <nahi> | number ~ on
be: number ~ chalu | mobile ~ on | mobile ~ chalu
payer: <person> ~ pay | she ~ pay | he ~ pay | they ~ pay | i ~ pay | we ~ pay | ill pay
other: i will try | ill try | we will try
other: number <bring> | details <bring> | address <bring> | <bring> number | <bring> address
other: <bring> details | <bring> the number | <bring> the address | <bring> the details
other: <bring> me ~ number | <bring> me ~ address | <bring> me ~ details | <bring> your number
other: <bring> your address | <bring> his number | time kudunga | time tharunga | time thaanga
other: neram kudunga | neram tharunga | neram thaanga | naal kudunga | naal tharunga
other: time dijiye | time <aux> | time dedo | samay dijiye | samay <aux> | samay dedo
rightplace: <fine> address ~ <bring> | <fine> address pe ~ <bring> | <fine> pate pe ~ <bring>
rightplace: <fine> pate ~ <bring> | <fine> mugavari ~ <bring> | <bring> ~ to ~ <fine> address
rightplace: <fine> addressku ~ <bring> | <fine> attrasku ~ <bring> | <fine> addressukku ~ <bring>
rightplace: <bring> ~ to ~ <fine> place | <fine> jagah ~ <bring>
living: where i live | where we live | i live there | i live here | we live here | we live there
living: i stay there | i stay here | i live at this <fine>
reason: already bought another | have changed my mind | already bought | bought ~ another
reason: bought one | got another | changed my mind
reason: change my mind | mind has changed | no longer needed | no longer required | by mistake
reason: no longer <want> | already have one | dusra le liya | dusri le li | doosra le liya
reason: dusra kharid liya | dusra mil gaya | mann badal gaya | man badal gaya | pasand <nahi>
reason: kahin aur se le liya | galti se order | vera vaangitten | vera vaangiten | vera vaangittom
reason: kadaila vaangitten | manasu maaridichu | manasu maariduchu
pay: i ~ pay now | we ~ pay now | pay now | pay it now | google pay | google pe | phone pe
pay: phone pay | pe panren
pay: pe pannuren | pe pannidren | pay panren | pay pannuren | pay pannidren
"""
