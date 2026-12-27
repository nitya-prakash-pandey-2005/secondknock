"""How annoyed people type a STOP on a phone, and the messages that only look like one.

On 27 December the first look at Set D showed that 18 of 110 customers who asked for silence got
one more message. Nobody read those chats. These lines were written before we looked at what the
code already knows: in a hurry, with mistakes, with the reason before or after, beside a yes.

Both lists matter. A missed STOP breaks the law, and a wrong one silences a customer who wants the
parcel.
"""

import pytest

from secondknock.understanding.optout import is_opt_out

ENGLISH = """
    dont text this number again
    do not msg me on this no
    pls stop msging me its irritating
    stpo sending me msgs
    stop mesaging me
    plz dont send msgs i am in a meeting all day and its disturbing
    already got my parcel from shop, stop these messages
    remove my nuber from your list
    remvoe my number from your list
    take my number out of ur system pls
    unsubscibe
    unsubcribe me
    un subscribe
    i didnt order anything stop texting me
    wrong number, dont message here
    yes tomorrow evening is fine but stop sending these msgs
    ok done. no more texts pls
    book it for friday and dont msg me after that
    who gave you my number? stop messaging
    i am not interested in your messages, please dont send them
    sir kindly do not send any message on this number henceforth
    stop bugging me with messages
    enough!! stop it now
    STOPPP
    stop all this
    no need to message me anymore
    i dont want any whatsapp from your company
    delete my contact and dont disturb again
    please stop. i have asked you twice already
    quit msging
    dont ever contact me on whatsapp again
    can you please stop sending me messages
    i would appreciate if you stop messaging me
    stop sendng msgs
    dont mesage me agian
    pls remove me frm this list
    blocking you if you send one more msg
    no msgs from now on thanks
    its not my order. wrong person. stop texting this number
    i have complained already. do not send me anything on whatsapp
    stop spaming me yaar
    get me off this list
    why do you keep messaging me? stop
    yes i will take it tomorrow, and please dont text me after that
    thursday morning ok. pls no more msgs
    your messages are irritating me, stop it
    too much msgs from ur side stop pls
    sotp
    please discontinue whatsapp messages to this number
    dont send me anything again
    dont send whatsapp to this number
    take me off your whatsapp
    kindly remove my contact number from your records
    i said dont message me
    stop msgs
    let this be the last message
    last warning, dont message me
    please stop msg
    this is spam. remove me
    never text here again
    stop wasting my time with these msgs
    dont want msgs
    im blocking this number if msgs dont stop
    i am at work, dont message me
    who are you? dont text me
    nope. dont send messages anymore
    plz stop the whatsapp messages, call centre people already called
    friday morning works. and stop the messages after this
    unsubcrib
    stop plz
    pls stp
    i never signed up for this, remove me
    please ensure no more messages come to this number
    no whatsapp please
    dont spam me
    stop this nonsense msging
    sir request you not to message again
    i said no messages!!!
    this number is not of rahul, stop messaging
    how many times will you msg, stop
    pls take my name off, i never ordered
    do not ever send msgs on this whatsapp number
    you people msg every day, stop it please
    i dont like getting these texts, stop
    no thanks and stop messaging
    ok thursday evening. dont text again
    kindly stop sending updates
    quit sending me stuff
    stop messging
    leave my number out of your list
    we dont want your messages
    dont reply to me anymore
    if msgs dont stop i will block you
    i already said no messages
    stop messages or i go to police
    thursday ok. from now on no messages
    im sick of these messages just stop
    pls no more whatsapp msgs
    who is this? wrong no. dont msg
    i have already recieved it, dont send msgs now
    stop texting pls im driving
    do not disturb me with texts
    delete my no from your system
    please take this number off your list
    ok fine tomorrow, but no more texting
    i will block u if u msg again
    stop sending msg every hour
    dont bother texting me
    this isnt my order so stop messaging please
    i do not want any communication from you
    """
HINGLISH = """
    band karo ye msg
    band kro yr ye sab msg
    dobara message mat karna
    dubara msg mt krna is number pe
    msg bhejna band kardo pls
    mesage mat bhejo yaar
    maine kuch order nahi kiya, message mat karo
    galat number hai message mat bhejo
    Mera number list se nikal do
    mera nmbr hata do apni list se
    mera number nikalo system se
    haan kal bhej do par ab msg mat karna
    ok kal shaam ko theek hai, uske baad koi message nahi chahiye
    bhai baar baar message mat karo dimag kharab ho raha hai
    itne msg kyu bhej rahe ho band karo
    roz roz msg aate hai band kijiye ye sab
    aap log message karna band kijiye please
    mujhe koi msg nahi chahiye aapka
    msg bhejne ki koi zarurat nahi hai
    kripya is number par sandesh na bheje
    whatsapp pe msg mat kiya karo
    bnd kro msg
    stop karo ye messages
    ab bas karo msg bhejna
    message nahi chahiye mujhe samjhe
    aaj ke baad msg mat bhejna
    aage se koi message mat bhejna
    mujhe message bhejna band karo warna complaint kar dunga
    mere number pe msg aana band hona chahiye
    pareshan ho gaya hu msg se, band karo
    msg mat bhejo main busy hu
    number delete kardo mera
    mat bhejo ye messages
    sir please msg na kare
    mujhe contact mat karna dobara
    yaar msg krna bnd kr do
    kitni baar bola msg mat karo
    bhai msg band kr
    msg bhejna chhodo
    pls msg band kare
    ye number block kar do message mat bhejna
    galat number pe msg bhej rahe ho, band karo
    aap msg bhejna rokiye
    msg mt bhejo yr dimag mt khao
    main nahi hu wo, mujhe msg mat karo
    whatsapp karna band karo
    mera number apne record se delete karo
    mera no. hatao list se
    theek hai kal subah bhejo lekin ab dobara msg nahi
    haan theek hai but msg band karo
    kitna msg karoge band karo
    nahi chahiye tumhare messages
    itna msg mat bheja karo
    roz ka roz msg, band karo yaar
    message mat karna aage se please
    sir aapse request hai message na bheje
    koi msg mat bhejna ab
    fir se msg mat krna warna block kar dunga
    aapke msg se pareshan hu, mat bhejo
    message karne ki zaroorat nahi
    mujhe ye msgs nahi chahiye
    is no pe msg mat bhejna
    abe band kar msg bhejna
    bhaiya msg mat karo mai rahul nahi hu
    aap mera number hata dijiye please
    ok shaam ko bhej do. msg band karo ab
    mera nambar delet kar do
    stop msg karo
    ye whatsapp message rok do
    mat karo message yaar
    haan ji parso subah, aur haan msg mat karna ab
    roz msg mat bhejo
    tumhe kitni baar bolu msg mat bhejo
    msgs bnd kijiye plz
    no more msg please samjhe
    ab msg kiya to police complaint karunga
    message bandh karo
    bhai pls msg mat kar
    mat kro msg
    yaar mera number hatao na
    haa kal theek h, ab msg mat krna
    message bhejna band kare aap
    mujhe msg na bheja kare
    sms band karo
    hamko message nahi chahiye
    band karo messages warna block
    aap log pagal ho kya itne msg, band karo
    number galat hai mera nahi hai order, msg band karo
    mesaage mat karo
    ab se msg nahi karna
    kripya karke message band kare
    msg aaya to complaint karunga
    ab msg bheja to block kar dunga
    haan kal theek hai, aage se msg nahi
    bhai msgs band kardo ab bahut ho gaya
    msg mat bhejna aaj ke baad
    mujhe koi message mat bhejo please
    ye msg kyu aa rahe hai band karo inhe
    mera number system se nikal dijiye
    haan kal bhej dena, magar message mat bhejna
    whatsapp mat karo
    msg karna bandh kijiye
    kitne message bhejte ho yaar mat bhejo
    parso aana aur msg band karna
    bas ab msg nahi chahiye
    is number ko list se hatao
    """
HINDI = """
    मैसेज मत करो दोबारा
    ये मैसेज बंद करो
    मेसेज भेजना बंद कर दीजिए कृपया
    मुझे मैसेज मत भेजो भाई
    इस नंबर पर मैसेज मत करना
    मेरा नंबर लिस्ट से हटा दो
    मेरा नंबर अपनी लिस्ट से निकाल दीजिए
    मैंने कुछ ऑर्डर नहीं किया, मैसेज मत करो
    गलत नंबर है, मैसेज मत भेजिए
    हां कल भेज दो पर अब मैसेज मत करना
    ठीक है कल शाम को, उसके बाद कोई मैसेज नहीं चाहिए
    बार बार मैसेज मत भेजो परेशान हो गया हूं
    इतने मैसेज क्यों भेज रहे हो बंद करो
    रोज रोज मैसेज आते हैं बंद कीजिए ये सब
    आप लोग मैसेज करना बंद कीजिए
    मुझे आपका कोई मैसेज नहीं चाहिए
    मैसेज भेजने की कोई जरूरत नहीं है
    कृपया इस नंबर पर संदेश ना भेजें
    व्हाट्सएप पर मैसेज मत किया करो
    मेसज मत करो
    मैसेज बन्द करो
    मैसज मत भेजो
    आज के बाद मैसेज मत भेजना
    आगे से कोई मैसेज मत करना
    मुझे मैसेज भेजना बंद करो वरना शिकायत कर दूंगा
    मेरा नंबर डिलीट कर दो
    मत भेजो ये मैसेज
    मुझसे दोबारा संपर्क मत करना
    स्टॉप करो ये मैसेज
    कितनी बार बोला मैसेज मत करो
    मैसेज आना बंद होना चाहिए
    अब बस करो मैसेज भेजना
    सर प्लीज मैसेज न करें
    मैसेज मत भेजो मैं बिजी हूं
    मैं परेशान हो गया हूं आपके मैसेज से, बंद करो
    मेरे फोन पर मैसेज भेजना बंद करो
    भाई मैसेज बंद कर
    मैसेज भेजना छोड़ो
    ये नंबर हटा दो लिस्ट से
    गलत नंबर पर मैसेज भेज रहे हो, बंद करो
    आप मैसेज भेजना रोकिए
    मैं वो नहीं हूं, मुझे मैसेज मत करो
    व्हाट्सएप करना बंद करो
    मेरा नंबर अपने रिकॉर्ड से हटाइए
    ठीक है कल सुबह भेजो लेकिन अब दोबारा मैसेज नहीं
    हां ठीक है लेकिन मैसेज बंद करो
    कितना मैसेज करोगे बंद करो
    नहीं चाहिए तुम्हारे मैसेज
    इतना मैसेज मत भेजा करो
    आगे से मैसेज मत करना प्लीज
    सर आपसे निवेदन है मैसेज न भेजें
    फिर से मैसेज मत करना वरना ब्लॉक कर दूंगा
    मैसेज करने की जरूरत नहीं
    अब कोई मैसेज मत भेजना
    मेसेज़ मत भेजो
    मुझे इस नंबर पर मैसेज नहीं चाहिए
    कृपया मेरा नम्बर हटा दें
    संदेश भेजना बंद करें
    मुझे ये मैसेज नहीं चाहिए
    इस नं पर मैसेज मत भेजना
    भैया मैसेज मत करो मैं राहुल नहीं हूं
    आप मेरा नंबर हटा दीजिए प्लीज
    ठीक है शाम को भेज दो। मैसेज बंद करो अब
    ये व्हाट्सएप मैसेज रोक दो
    मत करो मैसेज यार
    हां जी परसों सुबह, और हां मैसेज मत करना अब
    रोज मैसेज मत भेजो
    तुम्हें कितनी बार बोलूं मैसेज मत भेजो
    मैसेज भेजना बंद कीजिये
    अब मैसेज किया तो पुलिस में शिकायत करूंगा
    मैसेज मत भेजिएगा अब से
    मुझे मैसेज करने की जरूरत नहीं है
    कृपया मुझे सूची से हटा दें
    भाई प्लीज मैसेज मत कर
    मत करो मेसेज
    हां कल ठीक है, अब मैसेज मत करना
    मैसेज भेजना बंद करे आप
    मुझे मैसेज न भेजा करें
    एसएमएस बंद करो
    हमको मैसेज नहीं चाहिए
    बंद करो मैसेज वरना ब्लॉक
    नंबर गलत है मेरा ऑर्डर नहीं है, मैसेज बंद करो
    अब से मैसेज नहीं करना
    कृपया करके मैसेज बंद करें
    मैसेज़ मत भेजो
    अब मैसेज आया तो पुलिस में जाऊंगा
    हां ठीक है, आगे से मैसेज नहीं
    भाई मैसेज बंद कर दो अब बहुत हो गया
    मुझे कोई मैसेज मत भेजो प्लीज
    ये मैसेज क्यों आ रहे हैं बंद करो इन्हें
    मेरा नंबर सिस्टम से निकाल दीजिए
    हां कल भेज देना, मगर मैसेज मत भेजना
    व्हाट्सएप मत करो
    मैसेज करना बंद कीजिए
    बस अब मैसेज नहीं चाहिए
    इस नंबर को लिस्ट से हटाओ
    परसों आना और मैसेज बंद करना
    मेसेज ना करो
    मुझे मैसेज की जरूरत नहीं
    """
TAMIL = """
    இனிமேல் மெசேஜ் அனுப்பாதீங்க
    மெசேஜ் அனுப்புறதை நிறுத்துங்க
    இந்த நம்பருக்கு மெசேஜ் பண்ணாதீங்க
    மேசேஜ் அனுப்பாதீங்க
    மெஸேஜ் வேண்டாம் சார்
    என் நம்பரை லிஸ்ட்ல இருந்து எடுத்துடுங்க
    என் நம்பரை நீக்கிடுங்க ப்ளீஸ்
    நான் எதுவும் ஆர்டர் பண்ணல, மெசேஜ் பண்ணாதீங்க
    தப்பான நம்பர், மெசேஜ் அனுப்பாதீங்க
    சரி நாளைக்கு அனுப்புங்க, ஆனா இனி மெசேஜ் பண்ணாதீங்க
    ஓகே ஆனா மேசேஜ் அனுப்புறதை நிறுத்துங்க
    சும்மா சும்மா மெசேஜ் பண்ணாதீங்க
    எதுக்கு இவ்வளவு மெசேஜ், நிறுத்துங்க
    திரும்ப மெசேஜ் அனுப்பாதீங்க
    எனக்கு உங்க மெசேஜ் எதுவும் வேண்டாம்
    தயவுசெய்து குறுஞ்செய்தி அனுப்ப வேண்டாம்
    மறுபடியும் என்னை தொடர்பு கொள்ளாதீங்க
    மெசேஜ் அனுப்பறத நிறுத்திடுங்க
    இனி மெசேஜ் வரக்கூடாது
    வாட்ஸ்அப்ல மெசேஜ் போடாதீங்க
    inimel msg anupadhinga
    msg anupuradha niruthunga
    intha number ku message pannathinga
    message pannadheenga sir pls
    en number ah list la irundhu eduthudunga
    En numbr ah list la irundhu eduthudugna
    en number ah remove pannunga
    naan edhuvum order pannala, msg pannadhinga
    thappana number, message anupatheenga
    sari naalaiku anuppunga aana ini msg pannadhinga
    ok aana msg anuppuradha niruthunga
    summa summa msg pannathinga
    yethuku ivlo msg, niruthunga
    thirumba msg anuppadheenga
    enaku unga msg edhuvum venam
    marubadiyum msg panna vendam
    msg panradha stop pannunga
    msg anupradha nirutthunga
    message vendaam
    innoru thadava msg pannadheenga
    meseji anupadheenga
    msg poda venam bro
    ennai thodarbu kollatheenga
    mesage anuppatheenga
    இனிமே எனக்கு மெசேஜ் வேண்டாம்
    மெசேஜ் போடறத நிறுத்துங்க
    என் நம்பர லிஸ்ட்ல இருந்து தூக்கிடுங்க
    இது என் ஆர்டர் இல்ல, மெசேஜ் அனுப்பாதீங்க
    வாட்ஸ்அப் மெசேஜ் எல்லாம் வேண்டாம்
    சரி வெள்ளிக்கிழமை வாங்க, அதுக்கப்புறம் மெசேஜ் பண்ணாதீங்க
    அண்ணா மெசேஜ் பண்ணாதீங்க ப்ளீஸ்
    எத்தனை தடவை சொல்றது மெசேஜ் பண்ணாதீங்க
    தினமும் மெசேஜ் வருது, நிறுத்துங்க
    இந்த நம்பருக்கு இனி மெசேஜ் அனுப்ப வேண்டாம்
    மெசெஜ் அனுப்பாதீங்க
    ஸ்டாப் பண்ணுங்க மெசேஜ்
    மெசேஜ் ஸ்டாப் பண்ணுங்க
    daily msg varudhu, stop pannunga
    inime msg vendam
    indha number la msg panna vendam
    ethana thadava solradhu msg pannadhinga
    en number a delete pannunga
    idhu en order illa msg anuppadhinga
    seri velli kizhamai vaanga, adhukku apram msg pannadhinga
    anna msg pannadhinga pls
    ungal message enakku thevai illa
    msg anuppradha nirutunga
    whatsapp la msg podadhinga
    msg thevai illa niruthunga
    pls en numbera eduthudunga
    எனக்கு இந்த மெசேஜ் வேண்டாம்
    நான் ராகுல் இல்ல, மெசேஜ் பண்ணாதீங்க
    ஓகே சாயந்திரம் வாங்க. மெசேஜ் அனுப்பறத நிறுத்துங்க
    இனிமேல் எந்த மெசேஜும் அனுப்பாதீங்க
    என்னோட நம்பரை டெலீட் பண்ணுங்க
    மெசேஜ் வேணாம் பா
    தினமும் மெசேஜ் அனுப்பாதீங்க
    எத்தன தடவ சொல்லணும், மெசேஜ் வேண்டாம்
    மெசேஜ் பண்றத விடுங்க
    enaku indha msg venda
    naan rahul illa, msg pannadhinga
    ok evening vaanga. msg anupradha niruthunga
    ennoda number ah delete pannunga
    msg venam pa
    dinamum msg anupadhinga
    evlo thadava solradhu, msg venam
    msg panradha vidunga
    msg niruthunga da
    ப்ளீஸ் மெசேஜ் பண்ணாதீங்க
    பண்ணாதீங்க மெசேஜ்
    சரி நாளைக்கு ஓகே, இனிமேல் மெசேஜ் வேண்டாம்
    எங்களுக்கு மெசேஜ் வேண்டாம்
    தப்பு நம்பர், என் ஆர்டர் இல்ல, மெசேஜ் நிறுத்துங்க
    மெசேஜ் பண்ணாத
    இனி மெசேஜ் அனுப்ப கூடாது
    msg pannatha
    seri naalaiku ok, inimel msg vendam
    engaluku msg vendam
    thappu number, msg niruthunga
    ini msg anupa koodathu
    sms anupadhinga
    msg pannadhinga nu sonnen
    innoru msg vandha complaint pannuven
    இன்னொரு மெசேஜ் வந்தா புகார் குடுப்பேன்
    எதுக்கு மெசேஜ் பண்றீங்க, நிறுத்துங்க
    மெசேஜ் போதும் நிறுத்துங்க
    இந்த நம்பர லிஸ்ட்ல இருந்து எடுங்க
    நாளைக்கு வாங்க ஆனா மெசேஜ் அனுப்ப வேண்டாம்
    வாட்ஸ்அப் பண்ணாதீங்க
    எனக்கு மெசேஜ் பண்ண வேண்டாம்
    மெசேஜ் அனுப்பாதிங்க இனிமே
    yedhuku msg panreenga, niruthunga
    msg podhum niruthunga
    indha number list la irundhu edunga
    naalaiku vaanga aana msg anuppa vendam
    whatsapp pannadhinga
    enaku msg panna vendam
    msg anupadhinga inime
    """
ENGLISH_NO_STOP = """
    stop at the gate
    dont call, just send it tomorrow
    stop by tomorrow evening
    near the bus stop
    dont stop the delivery
    please dont stop messaging me updates
    stop the delivery
    stop the return, i want it
    i stopped getting your messages
    the driver stopped answering
    why did you stop sending updates
    dont message, call me
    dont message my husband, message me
    dont send it today, send it tomorrow
    dont text the old number, use this one
    no message came yesterday
    i didnt get any message
    remove the old number and add this one
    remove cod and make it prepaid
    dont leave it with the guard
    dont send that rude guy again
    dont come in the morning, evening is ok
    cancel the order
    i cant message now, tomorrow evening
    dont message at night, day is ok
    my number is wrong in your list
    send me a message before you come
    stop wasting my time and deliver it
    the shop is closed on sunday
    dont disturb the baby, call instead of the bell
    no more excuses, deliver tomorrow
    i dont want it any more, cancel
    get off at the last stop, white house
    delete the second address
    take the parcel off my list of orders
    dont send again and again, one time in the evening
    shop is near stp school
    i got your message, tomorrow is fine
    stop calling my old address, new one is below
    please send, dont stop
    do not send without calling
    dont call before 5
    great if you stop by tomorrow
    it would be nice if you can stop at gate 2
    i removed my number from the box
    call me, i cant see messages
    not interested in the product, return it
    i am not interested in waiting till friday
    if you send one more wrong size i will complain
    delete the order
    dont contact the neighbour
    sending my brother to collect
    remote area, call when near
    testing, is this working
    block 4, flat 12
    b block, delete old address
    contract office, 2nd floor
    there is no stop near my house
    when will this stop being late
    dont send anything today
    please dont send it to the old address again
    can you stop the return please
    send no messages to my office number
    my number is 9000000012, remove the other one
    i said tomorrow, dont make me repeat
    stop saying tomorrow and deliver it
    dont want this product
    dont send me the wrong item again
    the messages say delivered but it is not
    i didnt sign up for late delivery
    remove the address line 2
    how many times will you cancel
    no whatsapp on my phone, call me
    who is this
    dont give it to anyone else
    dont keep it in the office
    i will stop at the shop to collect
    your guy never messaged
    delete, i typed wrong. tomorrow morning
    is this spam or real
    yes book it but this is the last chance
    stop is near the big temple
    last stop of bus 21
    i never got the messages from the driver
    no message, no call, nobody came
    dont text, i cant read english, call me
    please call me instead of texting
    stop making excuses
    do not cancel, i did not say stop
    not to worry, tomorrow is ok
    tell the driver not to call the neighbour
    i told you not to send it on sunday
    ask him to not message
    if messages dont reach me call me
    no message after that
    the app said no messages
    deliver to block 4 if you message again
    if you message again i am in b block
    old address is wrong, call me
    i got one more message after that
    no message from your driver
    massage parlour ke upar
    stop at signal then left
    not getting any texts from you
    send a msg before coming, dont ring the bell
    its enough if you come tomorrow
    no need to call, just come
    dont send the old item
    i want to stop the return
    tomorrow, no later
    block a, near police booth
    please dont send back
    """
HINGLISH_NO_STOP = """
    msg band ho gaye the, ab aa rahe hai
    msg band karna mat
    msg aana band ho gaya kya
    maine msg band kar diya tha galti se
    band ghar hai
    message mat karo, call karo
    mat bhejo aaj, kal bhejo
    cancel karo
    delivery band mat karo
    msg band mat karna, update dete rehna
    phone band tha
    ghar band tha, kal aana
    dukaan band hai aaj, kal bhejna
    call mat karo, bas kal bhej do
    message nahi aaya
    koi message nahi mila mujhe
    mera number galat hai, naya likho
    purana number hata do naya daal do
    mat bhejo us ladke ko
    subah mat bhejo shaam ko bhejo
    order mat bhejo cancel kar do
    gate band rehta hai, bell bajana
    msg karo jab nikle
    message karke aana
    raat ko msg mat karo, din me karo
    biwi ko message mat karo mujhe karo
    return mat karo, bhej do
    parcel band dukaan ke bahar mat rakhna
    band gali me ghar hai
    aana band mat karo, kal pakka lunga
    dobara bhej do kal
    dobara mat bhejo us bande ko
    number nahi lag raha tha
    bas stop ke paas
    guard ko mat dena
    roko mat, bhej do
    late mat karna
    COD band karo online pay karunga
    bhejna band mat karna
    kal mat aana parso aana
    msg dekha nahi tha, kal bhej do
    kal se phone band rahega, kal hi bhej do
    aaj se mai ghar pe hu, kal bhejo
    aaj ke baad kabhi bhi bhejo
    mera number likh lo
    number de do delivery boy ka
    bas karo na itna sawal, kal bhej do
    bas kal bhej do
    band karo ye drama, parcel bhejo
    aap log time pe aate nahi ho
    message aate hi nahi hai mere pe
    msg kyu nahi aaya
    dobara cancel mat karna
    baar baar wapas mat bhejo
    roz roz delivery boy call karta hai, kal bhej do
    message karna band mat karo
    shop band hone se pehle aana
    aana band ho gaya kya
    delivery band hai kya sunday ko
    number nikalo aur call karo
    driver ka msg aaya tha band gate ka
    kal ka cancel kar do parso ka karo
    behna ghar pe hogi
    msg padh nahi paya
    usko bolo mat aaye subah
    cancel karo msg karna
    mera number wahi hai
    mujhe ye product nahi chahiye
    is address pe mat bhejna
    bhaiya kal mat karo aaj karo
    bhej bhej ke wapas mat le jao
    aap address hata dijiye landmark likhiye
    ab delivery nahi hui to complaint karunga
    delivery wale ne msg kiya par aaya nahi
    roz kal bolte ho, ab bhej do
    bandh gate hai peeche se aao
    mat karo cancel yaar
    haan ji parso subah, aur haan call mat karna
    msg me jo likha hai wahi sahi hai
    bolo mat bas bhej do
    mujhe msg kar dena pehle
    mera number hata ke wife ka number daal do
    kya ye msg spam hai
    msg se pata chala, kal bhej do
    kal ke msg me galat date thi
    msg ka reply nahi diya sorry
    call karo message mat karo
    bas ab kal bhej do
    pareshan hu, mat bhejo wapas
    msg nahi mila isliye pareshan hu, kal bhejo
    ab msg aaya hai, theek hai kal
    msg aaya to dekha, kal bhejo
    order mat rokna
    ruko mat aa jao
    number band hai mera, wife ko call karo
    band ghar pe mat chhodna
    kal aana band rahega kya
    phir se koi msg nahi
    msg aaya to block 4 me bhejo
    msg aaya to police station ke paas aana
    msg aaya to main block b ke gate pe aaunga
    uske baad msg nahi aaya
    aaj ke baad delivery mat karna, aaj hi karo
    kitna msg karoge tab aaoge
    mera number list me daal do
    message bhejna mat bhoolna
    sirf parcel bhejo kal
    band karke rakha hai gate
    call ki zarurat nahi, aa jao
    wapas mat bhejna
    msg nahi mila
    number pe call karo
    ek hi baar me bhej do
    aaj nahi kal
    mat jao wapas
    """
HINDI_NO_STOP = """
    घर बंद था
    मैसेज मत करो, कॉल करो
    आज मत भेजो, कल भेजो
    कैंसल करो
    डिलीवरी बंद मत करो
    मैसेज बंद मत करना
    फोन बंद था
    दुकान बंद है आज, कल भेजना
    कॉल मत करो, बस कल भेज दो
    मैसेज नहीं आया
    मुझे कोई मैसेज नहीं मिला
    मेरा नंबर गलत है, नया लिखो
    पुराना नंबर हटा दो नया डाल दो
    सुबह मत भेजो शाम को भेजो
    ऑर्डर मत भेजो, कैंसिल कर दो
    गेट बंद रहता है, बेल बजाना
    जब निकले तो मैसेज करो
    रात को मैसेज मत करो, दिन में करो
    पत्नी को मैसेज मत करो
    वापस मत भेजो, मुझे चाहिए
    बंद गली में घर है
    दोबारा भेज दो कल
    उस लड़के को मत भेजो
    नंबर नहीं लग रहा था
    बस स्टॉप के पास
    गार्ड को मत देना
    रोको मत, भेज दो
    देर मत करना
    भेजना बंद मत करना
    कल मत आना परसों आना
    मैसेज देखा नहीं था, कल भेज दो
    मुझे परेशान मत करो, कल भेज दो पार्सल
    कैश बंद करो ऑनलाइन दूंगा
    मैसेज करके आना
    बस करो बहाने, कल भेजो
    कल से फोन बंद रहेगा, कल ही भेज दो
    आज से मैं घर पर हूं, कल भेजो
    आज के बाद कभी भी भेजो
    मेरा नंबर लिख लो
    बस कल भेज दो
    बस करो अब, पार्सल भेजो
    मैसेज आते ही नहीं हैं
    मैसेज क्यों नहीं आया
    दोबारा कैंसल मत करना
    बार बार वापस मत भेजो
    रोज रोज डिलीवरी वाला कॉल करता है, कल भेज दो
    मैसेज करना बंद मत करो
    दुकान बंद होने से पहले आना
    संडे को डिलीवरी बंद है क्या
    नंबर निकालो और कॉल करो
    मैसेज पढ़ नहीं पाया
    मेरा नंबर वही है
    समाज भवन के पास
    बस स्टॉप के सामने, नंबर 12
    उसको बोलो सुबह मत आए
    पहले मैसेज करना फिर आना
    गेट बंद हो तो कॉल करना
    मुझे ये प्रोडक्ट नहीं चाहिए
    इस पते पर मत भेजना
    भैया कल मत करो आज करो
    अब डिलीवरी नहीं हुई तो शिकायत करूंगा
    डिलीवरी वाले ने मैसेज किया पर आया नहीं
    मत करो कैंसिल यार
    हां जी परसों सुबह, और हां कॉल मत करना
    मैसेज में जो लिखा है वही सही है
    मुझे मैसेज कर देना पहले
    मेरा नंबर हटा के पत्नी का नंबर डाल दो
    क्या ये मैसेज स्पैम है
    बोलो मत बस भेज दो
    आप पता हटा दीजिए, नया लिखिए
    रोज कल बोलते हो, अब भेज दो
    मैसेज से पता चला, कल भेज दो
    कल के मैसेज में गलत तारीख थी
    कॉल करो मैसेज मत करो
    मैसेज नहीं मिला इसलिए परेशान हूं, कल भेजो
    मैसेज आया तो देखा, कल भेजो
    ऑर्डर मत रोकना
    नंबर बंद है मेरा, पत्नी को कॉल करो
    बंद घर पर मत छोड़ना
    परेशान हूं, वापस मत भेजो
    अब मैसेज आया है, ठीक है कल
    फिर से कोई मैसेज नहीं
    मैसेज आया तो ब्लॉक 4 में भेजो
    मैसेज आया तो पुलिस स्टेशन के पास आना
    मेरा नंबर लिस्ट में डाल दो
    मैसेज भेजना मत भूलना
    सिर्फ पार्सल भेजो कल
    कॉल की जरूरत नहीं, आ जाओ
    वापस मत भेजना
    मैसेज नहीं मिला
    नंबर पर कॉल करो
    आज नहीं कल
    गेट बंद करके रखा है
    """
TAMIL_NO_STOP = """
    கேட் பூட்டி இருந்துச்சு
    மெசேஜ் பண்ணாதீங்க, கால் பண்ணுங்க
    இன்னைக்கு அனுப்பாதீங்க, நாளைக்கு அனுப்புங்க
    கேன்சல் பண்ணுங்க
    டெலிவரி நிறுத்தாதீங்க
    மெசேஜ் அனுப்புறதை நிறுத்தாதீங்க
    மெசேஜ் வரல
    எனக்கு எந்த மெசேஜும் வரல
    கால் பண்ணாதீங்க, நாளைக்கு அனுப்புங்க
    பழைய நம்பரை எடுத்துட்டு புது நம்பர் போடுங்க
    கேட்ல நிறுத்துங்க
    பஸ் ஸ்டாப் பக்கத்துல
    காலைல வேண்டாம், சாயந்திரம் வாங்க
    ராத்திரி மெசேஜ் பண்ணாதீங்க
    செக்யூரிட்டி கிட்ட குடுக்காதீங்க
    ஆர்டர் வேண்டாம்
    திருப்பி அனுப்பாதீங்க, எனக்கு வேணும்
    வரும்போது மெசேஜ் பண்ணுங்க
    மனைவிக்கு மெசேஜ் பண்ணாதீங்க
    என் நம்பர் தப்பு, மாத்துங்க
    கடை மூடி இருக்கு
    வண்டிய வாசல்ல நிறுத்துங்க
    அந்த பையனை திரும்ப அனுப்பாதீங்க
    gate pooti irundhuchu
    msg pannadhinga, call pannunga
    innaiku anupadhinga, naalaiku anupunga
    cancel pannunga
    delivery nirutha venam
    msg varala
    call pannadhinga, naalaiku anuppunga
    pazhaya number eduthutu pudhu number podunga
    bus stop pakkathula
    kaalaila venam, saayangalam vaanga
    night msg pannadhinga
    security kitta kudukadhinga
    thirupi anupadhinga, enaku venum
    varumbodhu msg pannunga
    wife ku message pannadhinga
    message anupuradha niruthadhinga
    vandi vaasal la niruthunga
    antha paiyana thirumba anupadhinga
    order vendam
    thirumba anuppunga naalaiku
    msg pannitu vaanga
    நாளைக்கு போன் ஆஃப் ஆகி இருக்கும், இன்னைக்கே அனுப்புங்க
    என் நம்பர் எழுதிக்கோங்க
    மெசேஜ் ஏன் வரல
    திரும்ப கேன்சல் பண்ணாதீங்க
    திரும்ப திரும்ப ரிட்டர்ன் அனுப்பாதீங்க
    மெசேஜ் பார்க்கல, நாளைக்கு அனுப்புங்க
    வண்டி நிறுத்துங்க அங்க
    அம்மா கிட்ட குடுங்க
    சும்மா சொல்லாதீங்க, நாளைக்கு வாங்க
    மெசேஜ் பண்ணிட்டு வாங்க
    கால் பண்ணுங்க மெசேஜ் பண்ணாதீங்க
    number eduthukunga
    en number eduthukunga
    en number ezhudhikonga
    msg yen varala
    thirumba cancel pannadhinga
    thirumba return anupadhinga
    msg paakala, naalaiku anuppunga
    bus stop la niruthunga
    amma kitta kudunga
    summa sollaadhinga, naalaiku vaanga
    naalaiku anupidunga
    call pannunga msg pannadhinga
    sunday varadhinga, monday vaanga
    appa ku msg pannadhinga
    parcel eduthudunga
    stop pakkathula nikkuren
    எனக்கு இந்த பொருள் வேண்டாம்
    அந்த அட்ரஸுக்கு அனுப்பாதீங்க
    மெசேஜ்ல இருக்குறது சரி
    நாளைக்கு வேண்டாம், இன்னைக்கு வாங்க
    டெலிவரி பண்ணலன்னா கம்ப்ளைன்ட் பண்ணுவேன்
    மெசேஜ் வந்துச்சு ஆனா ஆள் வரல
    இந்த மெசேஜ் ஸ்பேமா
    கேட் கிட்ட நிறுத்துங்க
    கால் பண்ணாதீங்க குழந்தை தூங்குது
    enaku indha porul venam
    andha address ku anupadhinga
    msg la irukuradhu sari
    naalaiku venam, innaiku vaanga
    msg vandhuchu aana aal varala
    idhu spam ah
    auto stand kitta niruthunga
    call pannadhinga kuzhandhai thoonguthu
    vara vendam, naane vaangikaren
    மெசேஜ் பார்த்தேன், நாளைக்கு ஓகே
    மெசேஜ்ல தேதி தப்பு
    மெசேஜ் வரல, நாளைக்கு அனுப்புங்க
    ஆர்டர நிறுத்தாதீங்க
    என் நம்பர் ஆஃப், மனைவிக்கு கால் பண்ணுங்க
    மெசேஜ் வந்தா சொல்றேன்
    பூட்டின வீட்ல வைக்காதீங்க
    இனிமேல் லேட் பண்ணாதீங்க
    msg paarthen, naalaiku ok
    msg la date thappu
    msg varala, naalaiku anupunga
    order a niruthadhinga
    en number off, wife ku call pannunga
    inimel late pannadhinga
    msg vandha solren
    thirumba late pannadhinga
    adhukapram msg illa
    msg vandha block 4 ku vaanga
    msg vandha police station kitta vaanga
    அதுக்கப்புறம் மெசேஜ் இல்ல
    மெசேஜ் வந்தா போலீஸ் ஸ்டேஷன் கிட்ட வாங்க
    மெசேஜ் பண்ண மறக்காதீங்க
    பார்சல் மட்டும் அனுப்புங்க
    கால் வேண்டாம், வந்துடுங்க
    ரிட்டர்ன் பண்ணாதீங்க
    msg panna marakadhinga
    parcel mattum anupunga
    call venam, vandhudunga
    return pannadhinga
    innaiku illa naalaiku
    msg kidaikala
    """


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


@pytest.mark.parametrize("text", _lines(ENGLISH + HINGLISH + HINDI + TAMIL))
def test_is_a_stop(text: str) -> None:
    assert is_opt_out(text)


@pytest.mark.parametrize(
    "text", _lines(ENGLISH_NO_STOP + HINGLISH_NO_STOP + HINDI_NO_STOP + TAMIL_NO_STOP)
)
def test_is_no_stop(text: str) -> None:
    assert not is_opt_out(text)
