"""Spoken Tamil typed in Latin letters. How a line is read: see `parts.py`."""

PARTS = {
    "HELLO": """
= hello
= hi
vanakkam
hello bro
hlo
hello anna
p: Vanakkam sir
p: Vanakkam madam
e: Vanakkam pa, ippo dhan message paathen
e: Hello thambi
r: vanakkam nga
r: hello thala
""",
    "OPENER": """
p: Vanakkam sir,
p: Vanakkam,
p: Hello sir,
p: Hello madam,
p: Sir,
p: Anna,
e: Thambi,
e: Vanakkam pa,
e: Thambi, enaku chat panna sariya theriyadhu.
e: Naan vayasaanavar pa.
e: Konjam kelu pa,
r: Annae,
r: Bro,
r: Machi,
r: Ennanga,
v: adhaavadhu
v: vandhu
v: actually
v: ada
v: kelunga
v: hello
""",
    "CLOSER": """
= thanks
= nandri
thank you
thanks bro
romba thanks
nandri anna
p: Romba nandri sir.
p: Mikka nandri.
p: Thank you so much sir.
e: Nalla irupa pa.
e: Romba nandri thambi.
e: Kadavul aasirvaadham.
r: nandringa
r: thanks thala
r: dhanksu nga
""",
    "WISH": """
= {when}
= {when} anuppunga
{when} kuduthudunga
{when} vaanga
{when} deliver pannunga
enaku {when} venum
{when} veetla irupen, appo anuppunga
{when} kedacha nalla irukum
marubadiyum {when} try pannunga
thirumba {when} anuppunga
parcel ah {when} anuppi vidunga
{when} vandha ok
{when} free ah irupen, appo kondu vaanga
delivery {when} panna mudiyuma?
enaku {when} dhan set aagum
{when} kondu vaanga
{when} vechukalam
delivery boy ah {when} anuppunga
{when} vara sollunga
{when} vandhudunga, naan irupen
s: {when} ok
s: {when} podhum
s: {when} pls
s: {when} veetla irupen
p: Dhayavu senju {when} anuppunga
p: {when} anuppa mudiyuma sir?
p: Please {when} deliver pannunga sir
p: {when} anuppinaa romba udhaviya irukum
p: {when} konjam anuppi vainga please
a: {when} anuppunga, indha thadava olunga vaanga
a: summa kadha sollama {when} anuppunga
a: ethana thadava solradhu, {when} anuppunga
a: {when} vaanga, bell adinga modhalla
e: {when} anuppu pa, naan veetla dhan irupen
e: Naan {when} veetla irupen, appo paiyana anuppunga
e: {when} vandha marumagalum irupa, appo anuppunga pa
r: {when} anuppungo
r: {when} anuppunga annae
r: {when} vaango, veetla irukom
r: {when} anuppi vidunga nga
r: {when} kondaanga thala
""",
    "WISH_DAY": """
= {day}
{day} anuppunga
{day} vaanga
{day} kudunga
enaku {day} venum
{day} vechukonga
{day} deliver pannunga
{day} enaku ok
{day} kedaikuma
{day} marubadi anuppunga
s: {day} ok
s: {day} podhum
p: Dhayavu senju {day} anuppunga
p: {day} delivery panna mudiyuma sir?
p: {day} anuppi vainga please
a: {day} anuppunga, saaku solladhinga
a: {day} dhan venum enaku
e: {day} anuppu pa, veetla dhan irupen
e: {day} sariya irukum, enaku velai edhuvum illa
r: {day} anuppungo
r: {day} vaanga annae
""",
    "PICK_SLOT": """
= {slot}
{slot} ok
{slot} vaanga
{slot} nalladhu
{slot} dhan best
{slot} vechukonga
{slot} free ah irupen
{slot} sariya irukum
{slot} anuppunga
s: {slot} podhum
s: {slot} dhan
p: {slot} sariya irukum sir
p: {slot} vechukonga please
a: {slot}, late panna koodadhu
a: {slot}. vandha podhum
e: {slot} anuppu pa, appo dhan nalla irukum
e: {slot} sari pa, naan summa dhan irupen
r: {slot} vaango
r: {slot} vandhudunga annae
""",
    "GENERAL_SLOT": """
naan {slot} dhan veetla irupen
{slot} time enaku set aagum
{slot} vandha dhan enna paaka mudiyum
naanga {slot} dhan free
{slot} vandha nalladhu
enaku {slot} time dhan ok
delivery {slot} panna nalla irukum
{slot} yaaravadhu veetla irupaanga
s: {slot} time
p: Engaluku {slot} vasadhiya irukum sir
p: {slot} anuppa mudinja nalla irukum
a: {slot} vaanga, appo dhan irupen
e: Naan {slot} veetla dhan irupen pa
r: {slot} naanga veetla irupom nga
""",
    "PICK_DAY": """
= {day}
{day} pannunga
{day} vechukalam
{day} sari
{day} correct ah irukum
sari {day}
{day} podhum
s: {day} ok
p: {day} vechukonga sir
p: {day} sariya irukum, nandri
a: {day}, kandippa varanum
e: {day} ye irukatum pa
r: {day} vechukongo
r: {day} pannidunga annae
""",
    "VAGUE": """
marubadiyum anuppunga
parcel eppo varum?
enaku parcel venum
thirumba try pannunga
marubadi eppo delivery pannuveenga
innoru thadava anuppunga
ippo epdi en parcel kedaikum
naan veliya irundhen, thirumba anuppunga
en order ah anuppunga bro
s: thirumba anuppunga
s: marubadi vaanga
p: Dhayavu senju innoru thadava anuppunga
p: Enaku indha parcel venum, thirumba anuppunga sir
a: en parcel enga, seekiram anuppunga
a: evlo naal wait panradhu, anuppunga
e: Bell satham kekala pa. Thirumba anuppunga
r: marubadiyum anuppi vidungo
""",
    "YES": """
= aama
= ok
= sari
= seri
= aamaa
ama
aama correct
sari pannunga
ok pannunga
aama sari
kandippa
correct dhan
aama bro
sari dhan, pannunga
okay done
seri ok
aama aama
adhu ok
aama idhu dhan
super, pannunga
ok sari
yes pannunga
aama 👍
nalladhu, pannunga
panniralam
sari vechukalam
adhe dhan
s: aam
s: ok bro
s: seringa
s: ok done
s: hmm sari pannunga
p: Aama sir, pannunga
p: Sari sir, sariya iruku
p: Aamanga, pannidunga please
p: Correct sir, mela proceed pannunga
a: aama aama, pannunga modhalla
a: aama nu sonnen la, pannunga
a: sari, ethana thadava kepinga
a: ok seekiram pannunga
e: Aama pa, sari
e: Aama thambi, correct dhan, pannunga
e: Sari pa, apdiye pannidu
e: Aama aama, adhe dhan pa
r: aamanga, pannidunga
r: serringa annae
r: aama le, pannu
r: seri thala pannidunga
""",
    "YES_DAY": """
aama book pannunga
ok anuppunga
aama vaanga
book pannidunga
aama, yaaravadhu veetla irupaanga
sari naan veetla irupen
sari, anuppi vidunga
aama amma veetla irupaanga, anuppunga
done, book pannunga
ok anuppunga, kaasu ready ah vechuruken
s: book pannunga
s: ok vaanga
p: Sari sir, book pannidunga
p: Aama sir, anuppunga. Naan veetla irupen
a: aama book pannunga, unmaiya vaanga
a: sari anuppunga, time ku vaanga
e: Aama pa, anuppu, veetla dhan iruken
e: Sari thambi, book pannu. Marumaga vaangipa
r: aama anuppi vidungo
r: seringa, book pannidunga
""",
    "YES_REPEAT": """
aama {when} ok
ok {when} confirm
aama {when} anuppunga
sari, {when} pannunga
{when} correct ah irukum, book pannunga
{when} final pannunga
sari {when} paapom
s: ok {when}
p: Aama sir, {when} sariya irukum
p: Sari sir, {when} ye vechukonga
a: aama {when}, ippo book pannunga
e: Aama pa, {when} sari
r: aamanga, {when} ye anuppunga
""",
    "YES_ADDRESS": """
aama address correct
idhu dhan address
aama idhu dhan en address
address correct ah iruku
sari save pannunga
aama indha address ku dhan
s: address ok
p: Aama sir, address sariya iruku
p: Sari sir, idhu dhan address, update pannunga
a: aama idhu dhan address, ippo ezhudhikonga
e: Aama pa, idhu dhan enga address
r: aamanga idhu dhan address
""",
    "YES_PAY": """
aama online pannunga
ok online sari
aama prepaid ah maathunga
online ku maathidunga sari
sari naan online la kattiren
s: online ok
p: Aama sir, online payment ku maathunga
p: Sari sir, online ye pannidunga
a: aama online ku maathi mudinga
e: Aama pa, online pannu, en paiyan kattuvaan
r: aamanga online ye pannidunga
""",
    "YES_RETURN": """
aama return pannunga
ok thirupi anuppunga
sari eduthutu ponga
aama seller ku anuppidunga
aama return dhan pannanum
s: return ok
p: Aama sir, thirupi anuppidunga
p: Sari sir, return pannidunga please
a: aama return pannunga, venaam enaku
e: Aama pa, thirupi eduthutu po
r: aamanga thirupi anuppidunga
""",
    "CHANGE": """
illa irunga, {when} pannunga
illa bro, {when} vechukonga
sorry, {when} mudiyuma
{old} venaam, {when}
ayyo appo velai iruku, {when} anuppunga
maathunga, {when}
illa, {when} vaanga
appo naan irukka maaten, {when} ok
thappa sollitten, {when} pannanum
s: illa, {when}
s: adhuku badhila {when}
p: Mannikanum sir, {when} maatha mudiyuma?
p: Sorry sir, oru velai vandhuduchu. {when} pannunga please
a: illa illa, {when} nu dhane sonnen
a: ada appo illa, {when}. olunga kelunga
e: Illa pa, appo doctor kitta poganum. {when} anuppu
e: Appo veetla pooja iruku pa, {when} vechuko
r: illainga, {when} anuppungo
r: venaam annae, {when} vaanga
""",
    "YES_BUT": """
aama aana {slot}, {old} venaam
naal ok aana {slot} venum
ok aana {slot} pannunga
aama aana {slot} vaanga
adhe naal, {slot} mattum maathunga
{old} ku badhila {slot} pannunga
sari aana {slot} dhan mudiyum
s: ok aana {slot}
s: {slot}, {old} illa
p: Naal sari sir, aana {slot} vechukonga please
p: Sari sir, aana {old} ku badhila {slot} irundha nalladhu
a: naal correct, time thappu. {slot} nu sonnen
e: Naal sari pa, aana {slot} anuppu, {old} venaam
r: aamanga, aana {slot} vaango
""",
    "NO": """
= illa
= no
illai
illa idhu thappu
illa bro
idhu illa
apdi illa
mudiyadhu
thappu
illa appo venaam
s: ila
p: Illa sir, idhu sariya illa
p: Mannikanum sir, adhu mudiyadhu
a: illa!! marubadiyum thappu
e: Illa pa, idhu sari illa
r: illainga
r: illa annae, idhu illa
""",
    "NOT_TODAY": """
inniku venaam, {when} vaanga
inniku anuppadhinga, {when} anuppunga
inniku naan veliya iruken, {when} anuppunga
inniku mudiyadhu, {when} pannunga
inniku vidunga, {when} kudunga
s: inniku illa, {when}
p: Inniku anuppa vendaam sir, {when} anuppunga please
p: Inniku mudiyadhu sir, {when} pannidunga
a: inniku varadhinga, {when} vaanga, purinjudha
e: Inniku virundhaali vandhurukaanga pa, {when} anuppu
r: inniku venaamnga, {when} vaango
""",
    "TWO_DAYS": """
{day} illena {other}, {slot}
{slot}, {day} illana {other}
{day} {slot} illana {other} {slot}
{day} or {other}, {slot} vaanga
s: {day}/{other} {slot}
p: {day} allathu {other}, {slot} anuppunga sir
e: {day} anuppu pa, illana {other}, {slot}
r: {day} illana {other}, {slot} vaango
""",
    "ANY_TIME": """
{day} eppo venaalum vaanga
{day} endha time um ok
{day} full day veetla irupen
{day}, time edhuva irundhalum ok
{day} eppo vandhalum sari
s: {day} anytime
p: {day} endha neram venaalum anuppunga sir
e: {day} naal poora veetla dhan irupen, eppo venaalum vaanga
r: {day} eppo venaalum vaango
""",
    "ASK_FIRST": """
neenga yaaru?
edhu parcel idhu
idhu enna message
idhu fraud illaye
parcel la enna iruku
yen deliver aagala
endha company neenga
en number epdi kedachudhu
yaaru anuppuna parcel idhu
endha order?
s: yaaru?
s: endha parcel
p: Neenga yaaru nu therinjukalama sir?
p: Idhu endha parcel nu solla mudiyuma?
a: yaaru neenga, enna message idhu
e: Puriyala pa. Yaaru neenga?
e: En peran dhan order poduvaan. Endha parcel idhu?
r: yaarunga neenga
r: edhu parcel nga idhu
""",
    "ASK_BETWEEN": """
evlo kaasu kudukanum?
varadhuku munnadi call pannuvaangala
adhe delivery boy dhan varuvaara?
pakkathu veetla kudukalama
parcel safe ah iruka
extra charge iruka
yaaru varuvaanga
open panni paakalama
veetla vandhu upi edupaangala?
s: evlo?
s: call pannuvaangala
p: Evlo amount kudukanum sir?
p: Delivery panravar munnadiye call pannuvaara sir?
a: unga thappuku marubadi kaasu kekka maatingale?
a: indha thadava unmaiya varuvaangala illa poiya?
e: Evlo kaasu eduthu vekkanum pa?
e: Paiyan moonaavadhu maadi varaikum varuvaana? Lift illa
r: evlonga aagum
r: phone pannuvaapla la?
""",
    "WAIT": """
irunga, wife kitta kekaren
oru nimisham, veetla kettutu solren
konjam irunga, paakaren
rendu nimisham, amma kitta kettutu solren
wait pannunga, yaaro vandhurukaanga
konjam wait pannunga
s: irunga
s: 1 min
p: Oru nimisham sir, veetla kettutu solren
p: Konjam time kudunga sir, paathutu solren
a: irunga, paaka vidunga
e: Iru pa, paiyan kitta kettutu solren
r: konjam irungo, veetla kekaren
""",
    "MAYBE": """
sollunga
paakalam
innum confirm illa
apram solren
veetla irupena nu theriyala
yosichu solren
enna aachu?
therla
konja neram kazhichu solren
s: paapom
s: theriyala
s: apram
p: Konja neram kazhichu solren sir
p: Ippo solla mudiyala sir, apram solren
a: ungala epdi nambradhu
e: Ippo solla mudiyadhu pa, paakanum
r: paapom nga, apram solrom
""",
    "IF": """
aama, aana modhalla call pannanum
kandippa varuveenga na ok
maadi varaikum vandha ok
extra kaasu illa na sari
open panni paaka vitta ok
s: call panna dhan ok
p: Sari sir, aana varadhuku arai mani neram munnadi call panna dhan
a: vera aal anuppina dhan ok, avan romba mosam
e: Paiyan maadi varaikum thookitu vandha sari pa
r: seringa, aana phone panna dhan
""",
    "IF_CHEAPER": """
discount kuduthaa ok
ok aana modhalla 20% kammi pannunga
vela kammi pannina book pannunga
sari, aana 100 rupees kammi ah dhan tharuven
s: discount na ok
p: Konjam discount kuduthaa sari sir
a: ivlo kashtathuku discount kudunga, appo dhan aama
r: konjam kammi pannina seringa
""",
    "COMPLAINT": """
yaarume varala, naan veetla dhan irundhen
yaarum call pannala
bell yaarum adikala
poi ezhudhirukaanga, yaarum varala
call um illa message um illa
delivery boy poi solraan, naan inga dhan irundhen
oru missed call kooda illa
watchman yaarum varala nu solraaru
s: yaarum varala
s: call varala
p: Sir, yaarume varala, naanga veetla dhan irundhom
p: Edho thappu nadandhuruku sir, enaku phone varala
a: poi solladhinga, yaarum varala
a: summa fake entry podureenga, naan veetla dhan irundhen
e: Naan vaasal la dhan ukkandhurundhen pa, yaarum varala
r: naanga veetla dhan irundhom nga, yaarum varala
""",
    "RANT": """
enna mosamana service idhu
romba kevalama iruku unga courier
tholla thaanga mudiyala
kadupethureenga
third class service
vela seiya theriyuma theriyadha
che, enna idhu
ivlo mosamana service paathadhe illa
vilayadureengala
en time ellam waste
konjam kooda porupu illa
waste company
""",
    "EXCUSE": """
naan office la irundhen
meeting la irundhen
phone silent la irundhuchu
appa va hospital kootitu ponen
kadaiku poirundhen
phone charge illa
vandi ottitu irundhen
calling bell work aagala
pasangala school la vida poirundhen
thoongitu irundhen, sorry
oorla illa
kulichitu irundhen
phone switch off la irundhuchu
traffic la maatikitten
s: veliya irundhen
s: office la irundhen
s: phone off
p: Mannikanum sir, naan veetla illa
p: Sorry sir, office la irundhen
e: Kovil ku poirundhen pa
e: Enaku bell satham sariya kekadhu pa
r: oorukku poirundhom nga
r: oru kalyanathuku poirundhom
""",
    "PAST_EXCUSE": """
nethu naan veetla illa
nethu veliya poirundhen
nethu veetla yaarum illa
sorry nethu office la irundhen
nethu kalyanathuku poirundhom
nethu call edukka mudiyala
s: nethu veetla illa
p: Mannikanum sir, nethu naan veetla illa
a: nethu evlo neram wait pannen, yaarum varala
e: Nethu kan doctor kitta poirundhen pa
r: nethu naanga veliya poitom nga
""",
    "FAMILY": """
naan avaroda wife, avar office poirukaaru
naan avanoda anna, avan dhan order pannan
en husband order pannaru, avar phone la irundhu type panren
idhu appa number, naan avar paiyan
naan avaloda amma
roommate oda parcel, naan vaangikaren
s: avanoda thambi
p: Sir naan avaroda manaivi pesaren
e: En pethi order panna, naan ava thatha
r: naan avaroda thangachi nga, avar veliya poirukaaru
""",
    "REFUSED_NOT": """
naan venaam nu sollala, enaku venum
yaaru venaam nu sonna? enaku venum
thappu, naan refuse pannala, parcel venum
veetla yaarum venaam nu sollala, engaluku venum
naan eppo refuse pannen, enaku venum
s: refuse pannala, venum
p: Edho thappaana purithal sir, naan refuse pannala. Enaku parcel venum
a: poi, naan refuse pannave illa. enaku venum
e: Naanga venaam nu sollala pa, engaluku venum
r: naanga venaam nu sollalainga, venum
""",
    "CASH_READY": """
annaiku cash illa, ippo iruku
cash ready ah iruku ippo
atm la irundhu kaasu eduthutten
kaasu ready pannitten
cash dhan kudupen, ready ah vekkaren
panam ready
s: cash iruku ippo
s: kaasu ready
p: Ippo cash ready ah iruku sir
p: Mannikanum sir, ippo muzhu panamum ready ah iruku
e: Pension vandhuduchu pa, kaasu ready
r: kaasu ready nga
""",
    "AFTER_BOOKING": """
sorry bro, plan maariduchu. {when} pannunga
maathanum, {when} pannunga
appo irukka maaten, {when} maatha mudiyuma?
oru problem vandhuduchu, {when} anuppunga
idha maathunga, {when}
s: maathunga, {when}
p: Marubadiyum tholla panradhuku mannikanum sir, {when} maathunga
a: office la marubadi plan maathitaanga, {when} pannunga
e: Konjam maathanum pa. {when} anuppu
r: konjam maathanumnga, {when} anuppungo
""",
    "CANCEL_BOOKING": """
irunga, book pannadhinga
illa illa, indha booking cancel pannunga
sorry, ippo book panna venaam
ayyo book pannadhinga
s: book panna venaam
p: Mannikanum sir, book panna vendaam
e: Ayyo thappu pannitten pa, book panna venaam
r: irungo, book pannadhingo
""",
    "RETURN": """
ippo venaam
thirupi eduthutu ponga
seller ke thirupi anuppunga
vera kadaila vaangitten, return pannunga
ini thevai illa, return pannunga
order cancel pannunga
romba late, ippo venaam
theriyama order pannitten, return pannidunga
manasu maariduchu, venaam
vela jaasthi, thirupi anuppunga
s: venaam
s: return pannunga
p: Ippo idhu thevai illa sir, thirupi anuppidunga
p: Dhayavu senju parcel ah return pannunga, enaku venaam
a: unga parcel neengale vechukonga, enaku venaam
a: ivlo late, thirupi eduthutu ponga
e: Paiyan vera vaangi kuduthutaan pa, idha thirupi eduthutu ponga
r: engaluku venaamnga, thirupi eduthukongo
""",
    "NEVER_ORDERED": """
naan idha order pannave illa, venaam
edhuvum order pannala, thirupi eduthutu ponga
idhu en order illa, return pannunga
veetla yaarum order pannala, return pannidunga
s: order pannala, return
p: Naan indha madhiri order edhuvum podala sir, thirupi anuppidunga
a: indha kuppaiya naan order pannala, eduthutu ponga
e: Naanga edhuvum order pannala pa, thirupi eduthutu ponga
r: naanga order ye pannalainga, thirupi anuppidunga
""",
    "KEEP": """
irunga, return pannadhinga, enaku venum
illa illa thirupi anuppadhinga, vaangikaren
manasu maariduchu, naane vechukaren
return venaam, parcel venum
wife ku venumaam, return pannadhinga
s: return venaam, vaangikaren
p: Mannikanum sir, return panna vendaam. Enaku parcel venum
a: illa! return pannadhinga, enaku venum
e: Illa pa, return venaam, peranuku venumaam
r: illainga, return pannadhingo, vaangikarom
""",
    "ADDRESS": """
{line1}, {landmark} pakkathula, {pincode}
en address {line1}, {landmark} pakkathula, pincode {pincode}
correct address: {line1}, near {landmark}, pin {pincode}
{line1}, {landmark} edhirla, {pincode}
address ezhudhikonga, {line1}, {landmark} pakkathula, {pincode}
pudhu address {line1}, {landmark} pinnadi, pin {pincode}
s: {line1}, near {landmark}, {pincode}
p: Sir correct address {line1}, {landmark} pakkathula, pincode {pincode}
p: Dhayavu senju note pannikonga: {line1}, near {landmark}, pin code {pincode}
a: olunga ezhudhunga: {line1}, {landmark} pakkathula, {pincode}
e: Enga address {line1}, {landmark} pakkathula, pin code {pincode}
r: address {line1}, {landmark} kitta, pincode {pincode}
""",
    "ADDRESS_NO_PIN": """
{line1}, {landmark} pakkathula
en address {line1}, {landmark} pakkathula
{line1}, {landmark} edhirla
address: {line1}, near {landmark}
s: {line1}, near {landmark}
p: Sir en correct address {line1}, {landmark} pakkathula
a: {line1}, {landmark} pakkathula. kandupidikka kashtam illa
e: Enga veedu {line1}, {landmark} pakkathula
r: {line1}, {landmark} kitta nga
""",
    "ADDRESS_NO_LANDMARK": """
{line1}, {pincode}
en address {line1}, pincode {pincode}
address: {line1}, pin {pincode}
correct aanadhu {line1}, {pincode}
p: Sir correct address {line1}, pin code {pincode}
e: Ezhudhiko pa: {line1}, pin code {pincode}
r: enga address {line1}, pincode {pincode}
""",
    "ADDRESS_LINE": """
{line1}
en address {line1}
idhu dhan address {line1}
address: {line1}
p: Sir correct address {line1}
r: enga veedu {line1}
""",
    "LANDMARK_PIN": """
{landmark} pakkathula, {pincode}
{pincode}, {landmark} pakkathula
pin {pincode}, landmark {landmark}
{landmark} edhirla, pincode {pincode}
p: Pin code {pincode} sir, {landmark} pakkathula
r: {landmark} kitta, pincode {pincode}
""",
    "PIN": """
= {pincode}
pincode {pincode}
pin {pincode}
{pincode} dhan pincode
idho {pincode}
p: Pin code {pincode} sir
e: Pin code {pincode} pa, current bill la iruku
r: pincode {pincode} nga
""",
    "PIN_FIX": """
sorry, {pincode}
thappa type pannitten, {pincode} dhan
ayyo sorry, pincode {pincode}
{pincode} dhan, typing mistake
p: Mannikanum sir, correct pin code {pincode}
a: {pincode}. ippo ok va?
e: Thappaana button amukkitten pa. {pincode}
r: mannichukonga, {pincode} dhan correct
""",
    "ADDRESS_FIX": """
illa, veetu number thappu. {line1}, {landmark} pakkathula, {pincode}
illa idhu correct illa, {line1}, {landmark} pakkathula, {pincode}
thappa ezhudhitten. {line1}, {landmark} pakkathula, pincode {pincode}
s: illa. {line1}, near {landmark}, {pincode}
p: Mannikanum sir, thappu aayiduchu. Correct address {line1}, {landmark} pakkathula, {pincode}
r: illainga, thappu. {line1}, {landmark} kitta, {pincode}
""",
    "PAY_ONLINE": """
online la pay pannalama?
cash illa, upi la kudukalama
payment link anuppunga
online payment pannanum
gpay la anuppava
idha prepaid ah maathunga
veetla cash illa, online ok va?
phonepe ok va? cash illa
card la pay panna mudiyuma
s: online pay pannanum
s: upi ok va?
p: Naan online la pay panna mudiyuma sir?
p: Cash illa sir, UPI la vaangikonga please
a: ippo yaaru cash vechurupaa, online la vaangunga
e: En paiyan online la kattuvaan nu solraan pa. Mudiyuma?
r: online la kuduthudarom nga, cash illa
""",
    "CASH_AFTER_ALL": """
illa, cash ye kudukaren
online venaam, cash iruku
illa illa, cash dhan ok
online vidunga, appa cash kudupaaru
s: illa cash dhan
p: Mannikanum sir, cash ye kudukaren
a: illa, online venaam. cash dhan tharuven
e: Illa pa, online mela nambikkai illa. Cash ye tharen
r: illainga, cash dhan kudupom
""",
    "STOP": """
= STOP
= stop
message anuppadhinga
enaku message anuppuradha niruthunga
en number ah list la irundhu eduthudunga
ini message venaam
indha messages ah niruthunga
marubadiyum message pannadhinga
enaku unga message venaam
list la irundhu en peru eduthudunga
s: msg pannadhinga
s: msg niruthunga
p: Dhayavu senju enaku ini message anuppa vendaam
p: En number ah unga list la irundhu neekidunga sir
a: podhum, message anuppuradha niruthunga
a: oru message kooda ini varakoodadhu indha number ku
e: Indha number ku message anuppadha pa
r: engaluku message anuppadhingo
r: message podradha niruthunga annae
""",
    "YES_STOP": """
aama book pannunga, adhuku apram message anuppadhinga
ok sari, aana ini message anuppuradha niruthunga
aama. marubadiyum message pannadhinga
aama correct, ini messages niruthunga
p: Aama sir, book pannunga, adhuku apram message anuppa vendaam
a: sari pannunga, message anuppuradha niruthunga
""",
    "LIKE_STOP": """
delivery ah niruthadhinga, {when} anuppunga
bus stop la iruken ippo, {when} kondu vaanga
cancel pannadhinga, {when} anuppunga
kadai moodi irundhuchu, {when} vaanga
gate pooti irundhuchu, {when} vaanga
lift stop aayiruchu annaiku, {when} anuppunga
s: cancel venaam. {when}
p: Order cancel panna vendaam sir, {when} anuppunga
a: yen delivery ah niruthineenga? {when} anuppunga
r: order ah niruthadhingo, {when} anuppungo
""",
    "INSULT": """
neenga ellam muttaal
ellarum loosu pasanga
thirutu company
evlo kevalamana aalunga neenga
vetti pasanga
ellam poi solra pasanga
arivu irukka ungaluku, muttaalunga
onnuthukum udhavaadha koottam
s: muttaal pasanga
s: loosunga
a: thirudanga neenga ellam, fraud pasanga
a: vekkame illaya, arivuketta pasanga
e: Vekkam ketta aalunga neenga
r: verum dhandam neenga
r: dhanda company, vetti payaluga
""",
    "DISCOUNT": """
discount kudutha vaangikaren
ivlo late, konjam kaasu kammi pannunga
vela kammi pannunga, appo vaangikaren
10% off kedaikuma?
tholla ku cashback kudunga
delivery free ah pannunga, unga thappu dhane
romba vela, kammi pannunga
edhavadhu compensation kedaikuma
s: discount kedaikuma?
s: rate kammi pannunga
p: Konjam discount kedaikuma sir?
p: Vela konjam kammi panna mudiyuma sir?
a: ivlo kashta paduthiteenga, discount kudunga
e: Naan pension vaangaravan pa, konjam kammi pannu
r: konjam kammi pannunga nga
r: last evlo ku tharuveenga? kammi pannunga
""",
    "PERSON": """
oru manushan kitta pesanum
customer care kitta connect pannunga
enaku oru aal kitta pesanum
unga team la yaaravadhu kitta pesa vidunga
agent kitta connect pannunga
s: agent kudunga
s: aal kitta pesanum
p: Dhayavu senju oru adhigaari kitta pesa vidunga
p: Unga colleague yaaravadhu kitta pesa mudiyuma sir?
a: bot venaam, oru manushana kudunga
a: unga manager kitta connect pannunga
e: Enaku machine kitta pesa pidikala pa, oru aal kitta kudu
r: aal yaaravadhu kitta pesanumnga, machine venaam
""",
    "STORY": """
parcel enaku already vandhuduchu
idhu deliver aayiduchu, en kitta iruku
pakkathu veetukaaranga kuduthutaanga, parcel kedachuduchu
naan already online la pay pannitten
kaasu en account la irundhu poiduchu, payment aayiduchu
wrong number, naan avar illa
thappaana number idhu
s: vandhuduchu parcel
s: wrong number
p: Enaku parcel already kedachuduchu sir, nandri
p: Mannikanum, idhu wrong number
a: enaku already vandhuduchu, unga system paarunga
e: Parcel vandhuduchu pa, table mela iruku
r: engaluku already kedachuduchunga
""",
    "OFF_TOPIC": """
match yaaru jeichaa?
goa la climate epdi iruku
enaku edhavadhu velai iruka
biryani epdi pannuradhu
aadhaar la address epdi maathuradhu
en phone ku recharge pannunga
oru joke sollunga
india la periya nadhi edhu
vaadagaiku veedu kedaikuma
friend ku birthday wish ezhudhi kudunga
thanga vela enna ippo
weight epdi kuraikuradhu
s: ipl score enna
s: joke sollunga
p: Passport epdi edukuradhu nu solla mudiyuma sir?
p: Nalla school edhavadhu solla mudiyuma sir?
e: Muttu vali ku edhavadhu marundhu sollu pa
e: Ramayanam endha channel la varudhu?
r: endha padam nalla iruku ippo
r: en machan ku velai edhavadhu irukaanga
""",
}
