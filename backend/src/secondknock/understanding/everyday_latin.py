"""More everyday words around a yes, as people type them in Latin letters.

The same form as `everyday.py`, which comes first: a word that stands there keeps its tag. Only
words that leave a yes as it is belong here. A place, a price, another day, a condition, a delay
and "nahi" never do.

"talk" is small talk that leaves a yes to a delivery as it is. A yes to a return needs the return
named beside it: "yes, it is a gift" wants the parcel.
"""

ENGLISH = """
yes: yeahh yahh yesh yea ofcourse ofc
fine: nice noice sorted alryt alrgt gud superb
talk: gift gifts present presents birthday bday anniversary medicine medicines important needed
talk: happily patiently eagerly safely calmly comfortably truly
talk: okies hii heyy hlo hlw namaskaram
other: see notice shame
thanks: thankyou thanku thankuu thnku thnkyou tq tqsm ty tysm thx
person: mama papaji mumma mommy grandparents inlaws
"""

TAMIL = """
go: panniralam pannidalam panniralaam pannidalaam pannirlaam pannidlaam
yes: aaam
"""

HINDI = """
talk: aaram araam aaraam shanti tasalli khushi swagat welcome aadar
talk: gift tohfa birthday janamdin janmdin janamdivas anniversary salgirah dawai dawa dawaiyan
talk: medicine kitab kitaabein kapde kapda khilona khilone joote chashma
talk: isey isse ise isko inko isme ismein isse issi yahin aisa aise waisa waise vaisa vaise jaisa
talk: jaise
talk: itna itni itne likhi likhe
talk: maharaj huzoor bandhu huzur miya
fine: shaandar umda
talk: acche achhe acchi achhi khoob
you: bhaijan bhau dada bhaiyo bhaiyaa bhaisahab sahib saheb paaji paji veerji praji uncle aunty
go: nischit sunischit
thanks: dhanywad dhanyavaad dhanyvad dhanyawaad shukriyaa shukran shukar kripa
service: samhal samhalke sambhalkar dhyaan savdhani hifazat
person: mataji pitaji mammiji papaji bhaiya bhabi bhabhiji didiji ghr gharwala biwiji
"""

# See `everyday.TOGETHER` for the signs.
TOGETHER = """
yes: adhe dhan | adhe than | adhe tha | adhe dha | adhuve dhan
yes: aama le | aama la | aama nu sonnen la | aama nu sonnen | aamanu sonnen la | aamanu sonnen
other: sure ho | sure hai kya | will confirm
other: number do | number dedo | number de do | number dijiye | number bhejo
talk: khuda hafiz | allah hafiz | shabba khair | shubh ratri | shubh sandhya | phir milte hai
talk: jai mata di | jai jinendra | sat sri akal | jai bhim | jai shree krishna | om sai ram
talk: aaram se | araam se | tasalli se | khushi se | swagat hai | swagat hai aapka
be: chai pila denge | chai pilaunga | chai pilayenge | chai bhi pila denge | chai pi ke jana
be: ghanti baja <aux> | ghanti bajana | ghanti bajao | bell baja <aux> | bell bajana | bell bajao
be: ghanti baja <bring> | bell baja <bring> | <trouble> ke liye <oh>
be: ghanti baja lena | bell baja lena | darwaza khatkhatana | darwaza khatkhata <aux>
be: ring ~ bell | tell him to ring ~ bell | tell them to ring ~ bell | ask him to ring ~ bell
be: ring ~ bell when you come | ring ~ bell when he comes | knock the door | knock on the door
be: ghanti kharab hai | bell kharab hai | lift kharab hai | lift band hai | bell not working
be: seedhi se <bring> | stairs se <bring>
be: i missed it | i missed it last time | missed it last time | missed you last time
be: i missed you last time | i missed him last time | i missed the call
be: missed the call last time
be: i missed the call last time | was not home last time | i was not home last time
be: i was not at home last time | not at home last time
be: pichli baar nahi tha | pichli baar nahi thi | pichli baar ghar pe nahi tha | us din nahi tha
be: pichli baar ghar pe nahi thi | pichli baar miss ho gaya | pichli baar nahi mil paya
be: pichli baar nahi mil payi | us din ghar pe nahi tha | us din ghar pe nahi thi
be: us din nahi thi
be: us din nahi mil paya | us din nahi mil payi | us din miss ho gaya | us din bahar tha
talk: us din | uss din | that day | on that day
talk: jaisa likha hai waisa | jaisa likha hai waisa hi | jo likha hai | jo likha hai wahi
talk: jo likha hai wo | jo aapne likha hai | jo aapne likha
be: khulle <cash> hai | khulle <cash> ready hai | <cash> nikal liya hai | <cash> nikal liye hai
be: <cash> nikal liya | <cash> nikal liye | <cash> nikaal liya hai | <cash> nikaal liye hai
be: <cash> ka intezam hai | <cash> ka intezaam ho gaya | <cash> ka intezaam hai
talk: wala option | wala option lo | wala slot | wala slot lo | wala time | wali slot | ye option
talk: yahi option | this option | wala option theek
talk: khatam $ | baat khatam | baat khatam karo | thoda jaldi karo baat | bas dekh lena | dekh lena
talk: ek baar | ek baar phir | phir se | from my side | is confirmed from my side
talk: kya baat hai | acchi service | acchi service hai | <fine> service
talk: <person> ko bata diya hai | <person> ko bol diya hai | sabko bata diya hai | sabko bata diya
be: so i will <be> | because i will <be>
be: gate khula rahega | darwaza khula rahega | gate khula hoga | door will be open
be: ka gift hai | ke liye gift hai | ka birthday hai | ka janamdin hai
be: <person> ka gift hai | <person> ke liye gift hai | <person> ka birthday hai
be: <person> ka janamdin hai | <person> ki dawai hai
talk: dhyan rakhna | dhyan rakho | dhyan rakhiye | khayal rakhna | dhyan dena | dhyan de
be: phone silent tha | phone silent pe tha | phone band tha | phone off tha
be: phone was on silent | my phone was on silent | phone was off | my phone was off
fine: yahi time best hai | yahi time <fine> hai | yahi time <fine> | yahi best hai | best hai
go: aisa hi <go> | aise hi <go> | waisa hi <go> | waise hi <go> | aisa <go> | aise <go>
be: main khud <be> | hum khud <be>
bring: dobara <bring> | dubara <bring>
go: dobara kar do | dobara karo | dobara book karo
bring: ab time pe <bring> | ab time se <bring> | ab to <bring>
talk: bhaag ke <bring> | daud ke <bring> | bhaag ke | daud ke
drop: seller ko | to seller | to the seller | scrap ~ it
be: mat bhoolna | mat bhulna | bhoolna mat | bhulna mat | bhool mat jana | bhul mat jana
drop: i already bought | already bought it | already bought from shop | i bought from shop
drop: i already bought from shop | bought another one | dukaan se le liya | market se le liya
drop: bazaar se le liya | dusra le liya | dusri jagah se le liya | naya le liya
drop: company ko wapas | seller ke paas | dukaandar ko
go: karo aur bata do | kar do aur bata do
go: isey <go> | ise <go> | isko <go> | ise confirm <go>
yes: isko confirm karta hu | isko confirm karti hu | isey confirm karta hu | isey confirm karti hu
yes: ise confirm karta hu | ise confirm karti hu | isse confirm karta hu | isse confirm karti hu
yes: ke liye confirm karta hu | ke liye confirm karti hu | haan bola to | haan bol to raha hu
yes: haan kaha to | haan keh to raha hu | haan bol diya | haan keh diya | mera haan hai
yes: meri taraf se haan | meri taraf se haan hai | haan samjho | haan hi samjho | haan hi hai
yes: bola to $ | kaha to $ | kah to raha hu | kah to rahi hu | keh to rahi hu
fine: bahut acche | bahut acchi baat hai | acchi baat hai | bahut badhiya
fine: <fine> uncle $ | <fine> aunty $ | <fine> hai uncle $ | <fine> hai aunty $
yes: <yes> uncle $ | <yes> aunty $
fine: perfect timing | good timing | timing <fine> | timing <fine> hai
fine: mujhe manzoor | mujhe koi dikkat <nahi> | mujhe chalega | mereko chalega | mere ko chalega
fine: humko chalega | hame chalega | sabko chalega
be: koi mil jayega | koi mil jaega | koi mil jaayega | koi to mil jayega | koi to hoga | koi hoga
be: koi to rahega | koi rahega | <person> mil jayenge | <person> mil jayegi | <person> mil jayega
be: niche mil jaunga | niche mil jaungi | niche aa jaunga | niche aa jaungi | niche aa jaunga lene
be: niche aa jaungi lene | gate pe aa jaunga | gate pe aa jaungi | gate pe mil jaunga
be: gate pe mil jaungi | niche khada rahunga | niche khada milunga | gate pe khada rahunga
be: phone ~ paas ~ <ready> | phone paas ~ hai | phone ~ paas hi hai | phone haath me hai
be: phone dekhta rahunga | phone dekhti rahungi | call uthaunga | call uthaungi | call utha lunga
be: call utha lungi | phone silent nahi rahega | phone silent nahi hoga | phone khula rahega
be: meri chutti hai | chutti hai meri | off hai mera | mera off hai
be: weekly off hai | ghar se ~ kaam ~ <go> | aaj kal ghar pe hi hu
take: receive kar <take> | receive kar <aux> | receive <go> <aux> | receive kr <take>
take: receive kr <aux> | main le <take> | main hi le <take>
take: haath me le <take>
person: ghar wale | gharwale log | ghar ke bade | mere ghar wale | sab ghar wale
"""
