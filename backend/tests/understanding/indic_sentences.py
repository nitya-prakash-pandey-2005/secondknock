"""Whole sentences in Tamil, Roman Tamil and Hindi, in the format of `indic_talk.py`.

They were written after the rules for `indic_talk.py`, to see what the rules do with sentences that
do not come from its families. An AI model wrote them. Native speakers have not checked them.
"""

from collections.abc import Iterator

from understanding.indic_talk import Said, whole

UNDERSTOOD = """
ASK wish wed evening: புதன் சாயந்தரம் வந்தீங்கன்னா நல்லா இருக்கும்
ASK wish wed evening: நாளைக்கு மாலை ஏழு மணிக்கு மேல அனுப்புங்க
ASK wish wed evening: நான் ஆபீஸ் போயிட்டேன், நாளைக்கு சாயங்காலம் ஆறு மணிக்கு மேல வந்தா நான் \
இருப்பேன்
ASK wish wed evening: நாளைக்கு ஈவினிங் பாத்துக்கலாம்
ASK wish wed evening: நாளைக்கு கண்டிப்பா இருப்பேன் சாயங்காலம் வாங்க
ASK wish wed evening: நாளைக்குச் சாயங்காலம் அனுப்பவும்
ASK wish wed evening: naalaikku saayangaalam 6 manikku mela vaanga nan irupen
ASK wish wed evening: phone switch off ayiduchu, naalaikku evening kudunga
ASK wish wed evening: naalaiku eve ku vandha nalla irukum | naalai maalai
ASK wish wed evening: कल शाम छः बजे के बाद कभी भी | बुधवार की शाम ठीक रहेगी
ASK wish wed evening: भाई साहब कल साँझ को आ जाना
ASK wish wed evening: அண்ணே நேத்து நான் ஆஸ்பத்திரில இருந்தேன் அதான் எடுக்க முடியல நாளைக்கு \
சாயந்தரம் வந்தீங்கன்னா கண்டிப்பா இருப்பேன்
ASK wish wed evening: பார்சல் வேணும் தான் ஆனா இன்னைக்கு முடியாது புதன்கிழமை சாயங்காலம் பாருங்க
ASK wish wed evening: நாளைக்கு எனக்கு லீவு எப்ப வேணாலும் வாங்க சாயங்காலம் வந்தா பெட்டர்
ASK wish wed evening: நாளைக்கு சாயங்காலம் ஓகே வா
ASK wish wed evening: நாளைக்கு சாயங்காலம் நாலு மணிக்கு மேல எப்ப வேணாலும்
ASK wish wed evening: நாளைக்கு என் தங்கச்சி இருப்பா சாயங்காலம் குடுத்துடுங்க
ASK wish wed evening: மறுபடி நாளை மாலை முயற்சி செய்யவும் | நாளைக்கு சாயங்காலத்துக்கு மாத்திக்கலாம்
ASK wish wed evening: நாளை மாலை பெற்றுக்கொள்கிறேன் | நாளைக்கு சாயங்காலம் வாங்கிக்கிறேன்
ASK wish wed evening: கொஞ்சம் வேலையா இருந்தேன் சார் நாளைக்கு மாலை கொடுத்தால் வாங்கிக்கொள்வேன்
ASK wish wed evening: நாளைக்கு சாயங்காலம் அஞ்சு மணிக்கு அப்புறம் யாராவது இருப்பாங்க
ASK wish wed evening: நாளைக்கு மாலை நேரம் ஒதுக்குங்க | நாளைக்கு ஈவ்னிங் ஸ்லாட் புக் பண்ணுங்க
ASK wish wed evening: மத்தவங்க யாரும் இல்ல நான் மட்டும் தான், நாளைக்கு சாயங்காலம் வாங்க
ASK wish wed evening: வண்டில போயிட்டு இருந்தேன் போன் பாக்கல. நாளைக்கு சாயங்காலம் குடுத்தா போதும்
ASK wish wed evening: parcel venum dhan aana iniku mudiyadhu budhan kizhamai sayangalam parunga
ASK wish wed evening: naalaiku enaku leave eppa venalum vanga sayangalam vandha better
ASK wish wed evening: kaalaila ettu manikellam kelambiduven adhanala nalaiku sayangalam dhan \
sari padum
ASK wish wed evening: nalaiku sayangalam ok va | nalaiku sayangalathuku mathikalam
ASK wish wed evening: nalaiku evening slot book pannunga
ASK wish wed evening: vandila poitu irundhen phone pakala nalaiku sayangalam anupunga
ASK wish fri morning: வெள்ளிக்கிழமை காலையில பத்து மணிக்கு மேல வாங்க
ASK wish fri morning: வெள்ளிக்கிழமைக்கு மாத்தி காலைல குடுங்க
ASK wish fri morning: velli kelamai kaalaila anuppi vidunga anna | आठ जनवरी सुबह सुबह ले आना
ASK wish fri morning: டெலிவரி பாய் வந்தப்போ நான் குளிச்சிட்டு இருந்தேன் வெள்ளிக்கிழமை காலைல ஒரு \
தடவை வரச்சொல்லுங்க
ASK wish fri morning: எனக்கு 8ம் தேதி காலை வசதியாக இருக்கும் | வெள்ளிக்கிழமை காலை வாங்கிக்கலாம்
ASK wish fri morning: வெள்ளிக்கிழமை மார்னிங் ஸ்லாட்டே ஓகே
ASK wish fri morning: delivery boy vandhappo kulichitu irundhen friday kaalaila oru thadava \
vara sollunga
ASK wish wed afternoon: நாளை மதியம் ரெண்டு மணிக்கு வீட்ல இருப்பேன் அப்போ வாங்க
ASK wish wed afternoon: புதன்கிழமை மதியம் தான் ஃப்ரீ
ASK wish wed afternoon: நாளைக்கு லீவு தான், எப்போ வேணா வாங்க, மதியம்னா நல்லது
ASK wish wed afternoon: naalaiku madhiyam 2 manikku mela varalaam
ASK wish wed afternoon: budhan kilama madhiyanam ok va irukum | nalaiku noon ku mela free
ASK wish wed afternoon: en ponnu veetla irupa nalaiku madhiyam, kuduthudunga
ASK wish wed afternoon: कल दोपहर में मेरी बेटी घर पर होगी उसे दे देना
ASK wish wed afternoon: कल आफ्टरनून में डिलीवर करवाइए
ASK wish wed afternoon: எங்க வீட்ல பெரியவங்க மட்டும் தான் இருந்தாங்க அவங்களுக்கு தெரியாது \
நாளைக்கு மதியம் கொண்டாங்க
ASK wish wed afternoon: நாளைக்கு மத்தியானம் சாப்பாட்டு நேரத்துல வந்தீங்கனா நல்லது
ASK wish wed afternoon: நாளைக்கு ஆஃப்டர்நூன் டூ தேர்ட்டிக்கு வீட்ல இருப்பேன்
ASK wish wed afternoon: புதன்கிழமை மதியானம் ஒரு மணிலேர்ந்து மூணு மணி வரைக்கும் இருப்பேன்
ASK wish wed afternoon: enga veetla periyavanga mattum dhan irundhanga avangaluku theriyadhu \
nalaiku madhiyam kondanga
ASK wish wed afternoon: nalaiku madhyanam vandhingana nalladhu
ASK wish thu morning: வியாழக்கிழமை காலைல கொண்டு வந்து குடுத்துடுங்க
ASK wish thu morning: ஏழாம் தேதி காலையில் டெலிவரி செய்யவும் | 7th kaalaila anupunga pa
ASK wish thu morning: परसों सवेरे भिजवाओ | सात तारीख की सुबह को
ASK wish thu morning: ஆமாங்க எனக்கு வேணும் வியாழக்கிழமை காலைல அனுப்பி விடுங்க
ASK wish fri evening: வீட்ல யாரும் இல்ல இப்போ, வெள்ளி மாலை வாங்க
ASK wish fri evening: குழந்தை தூங்கிட்டு இருந்தான், வெள்ளிக்கிழமை சாயங்காலம் வர முடியுமா
ASK wish fri evening: 8 ஆம் தேதி மாலை அனுப்பி வைக்கவும் | friday sayangalam thaan mudiyum
ASK wish fri evening: 8 aam thethi saayndhram vandhudunga | फ्राइडे इवनिंग में करवा दो
ASK wish fri evening: अभी बाहर हूं शुक्रवार सुबह तक लौटूंगा शाम को भेजना
ASK wish fri evening: வெள்ளிக்கிழமை சாயங்காலம் ஆறுலருந்து எட்டு மணிக்குள்ள வாங்க
ASK wish fri evening: இந்த வெள்ளிக்கிழமை சாயங்காலம் ஓகேவா பாருங்க
ASK wish fri evening: டெலிவரியை வெள்ளிக்கிழமை மாலைக்கு மாற்றவும்
ASK wish fri evening: வெள்ளிக்கிழமை மாலை டெலிவரி வைத்துக்கொள்ளலாம்
ASK wish fri evening: அவசரம் இல்ல வெள்ளிக்கிழமை சாயங்காலம் குடுத்தா போதும்
ASK wish fri evening: velli kizhamai sayangalam aarulendhu ettu manikulla vanga
ASK wish fri evening: avasaram illa velli kizhamai sayangalam kudutha podhum
ASK wish thu evening: எனக்கு வியாழக்கிழமை சாயங்காலம் தான் முடியும் | தேதி 7 மாலை
ASK wish thu evening: vyalakilama evening ku apram vanga
ASK wish thu evening: thursday saayangalam 5 to 7 veetla irupom
ASK wish thu evening: मैं मंदिर गई थी, गुरुवार शाम को आइए | 7 जनवरी शाम 7 बजे से पहले
ASK wish thu evening: வியாழக்கிழமை ஈவ்னிங் ஃபைவ் ஓ க்ளாக் மேல வாங்க
ASK wish thu evening: நான் வியாழக்கிழமை மாலை வீட்டில் இருப்பேன்
ASK wish thu evening: வியாழன் சாயங்காலம் ஆறு மணிக்கு டைம் குடுங்க | viyazhan sayangalam vangikiren
ASK wish wed morning: நாளை காலை முதல் வேளை அனுப்பவும் | தம்பி நாளைக்கு காலைல வந்துரு
ASK wish wed morning: பெல் அடிச்சது கேக்கல, நாளைக்கு காலைல திரும்ப வாங்க
ASK wish wed morning: புதன் கிழமை காலை பதினோரு மணிக்குள்ள வந்துடுங்க | புதன்கிழமை காலையிலேயே வாங்க
ASK wish wed morning: nalaikku kaalaila 10 to 12 kulla vaanga
ASK wish wed morning: naan ippo velila iruken nalaiku kalaila vanga | wed mrng anupunga
ASK wish wed morning: nalaiki kaalaiye | नमस्ते भैया मैं बुधवार सुबह दस बजे के बाद घर पर रहूंगी
ASK wish wed morning: घंटी सुनाई नहीं दी कल सुबह फिर से आ जाइए | वेडनेसडे मॉर्निंग सही रहेगा
ASK wish wed morning: कल सुबह-सुबह | இல்லீங்க நான் ரிஜெக்ட் பண்ணல நாளைக்கு காலைல கொண்டு வாங்க
ASK wish wed morning: டுமாரோ மார்னிங் டென் ஓ கிளாக் அனுப்புங்க | நாளைக்கு காலையில வர முடியுங்களா
ASK wish wed morning: எங்க அம்மா நாளைக்கு காலைல வீட்ல இருப்பாங்க அவங்ககிட்ட குடுத்துருங்க
ASK wish wed morning: இன்னொரு தடவ நாளைக்கு காலைல ட்ரை பண்ணுங்க
ASK wish wed morning: புதன்கிழமை காலை தேதிக்கு மாற்றி தரவும் | புதன்கிழமை காலை ஸ்லாட் குடுங்க
ASK wish wed morning: டோர் லாக் பண்ணிட்டு கடைக்கு போயிருந்தேன், நாளைக்கு காலைல வாங்க ப்ளீஸ்
ASK wish wed morning: சீக்கிரம் வேணும் நாளைக்கு காலைலயே குடுங்க
ASK wish wed morning: ரொம்ப அவசரம் சார் நாளைக்கு காலைல முதல்ல எங்களுக்கு குடுத்துடுங்க
ASK wish wed morning: illainga naan reject pannala nalaiku kaalaila kondu vanga
ASK wish wed morning: enga amma nalaiku kaalaila veetla irupanga avanga kitta kuduthurunga
ASK wish wed morning: innoru thadava nalaiku kaalaila try pannunga
ASK wish wed morning: seekiram venum nalaiku kaalailaye kudunga | budhan kaalai slot kudunga
ASK wish thu afternoon: வியாழன் மதியத்துக்கு மேல டெலிவரி பண்ணுங்க | थर्सडे दोपहर को ही फ्री हूं
ASK wish thu afternoon: डिलीवरी वाला आया तब सो रहे थे, बृहस्पतिवार दोपहर भेज दो
ASK wish thu afternoon: நம்பர் மாத்திட்டேன் அதான் கால் வரல, வியாழக்கிழமை மதியம் அனுப்புங்க
ASK wish thu afternoon: thursday madhiyam 1 lendhu 3 varaikum irupen
ASK wish fri afternoon: இப்போ வெளியூர்ல இருக்கேன், வெள்ளிக்கிழமை மதியம் வந்துருவேன், அப்போ \
அனுப்புங்க
ASK wish fri afternoon: शुक्रवार को दोपहर दो बजे के आसपास भेज दीजिएगा
ASK wish fri afternoon: தயவு செஞ்சு வெள்ளிக்கிழமை மதியம் மறுபடியும் முயற்சி பண்ணுங்க
ASK wish fri afternoon: marubadiyum velli kizhamai madhiyam try pannunga
SLOT wish morning: காலைல வாங்க | kaalaila thaan irupen | सुबह जल्दी
SLOT wish evening: சாயங்காலம் ஏழு மணி | மாலை தான் வசதி | saayangalam pola vaanga | evening ah vanga
SLOT wish evening: शाम वाला ठीक है | शाम के टाइम
SLOT wish afternoon: mathiyam ok | दोपहर को आओ
DAY wish fri: வெள்ளிக்கிழமையே வாங்க | velli kizhamai ok
DAY wish wed: புதன் போதும் | நாளைக்கே முடிச்சிடுங்க | naalaikke vanga | budhan thaan nalladhu
DAY wish wed: कल ही भेज दीजिए
DAY wish thu: गुरुवार चलेगा
SHOWN book: ஆமா சார் நாளைக்கு வாங்க | சரி அப்படியே செய்யுங்க
SHOWN book: ஓகே தம்பி நாளைக்கு சாயங்காலம் பாக்கலாம் | ஆமாம் சரியா தான் இருக்கு
SHOWN book: புக் பண்ணிக்கோங்க நன்றி | சரி சார் ரொம்ப நன்றி | ஆமா கண்டிப்பா வீட்ல இருப்போம்
SHOWN book: ஓகே கன்ஃபார்ம் | சரி தம்பி கொண்டு வந்து குடு | aama correct dhan
SHOWN book: sari anna nalaiku evening vanga | ok pannidunga nandri | seri thambi naan veetla irupen
SHOWN book: aamam pa anupi vidunga | super ok | book pannikonga sir | हाँ जी कल शाम को आ जाइए
SHOWN book: ठीक है भाई पक्का कर दो | जी हाँ बिल्कुल सही है | ओके जी भेज दीजिए घर पर ही हूं
SHOWN book: हां हां कर दो बुक | सही है शाम को मिलते हैं | हाँ बेटा भेज दो
SHOWN book: ஆமாங்க அப்படியே வச்சுக்கோங்க | ஆமாங்க நீங்க சொன்ன மாதிரியே பண்ணிடுங்க
SHOWN book: சரிங்க நாளைக்கு சாயங்காலம் வீட்ல இருக்கேன் கொண்டு வாங்க
SHOWN book: ஓகே சார் நாளைக்கு சாயங்காலம் எதிர்பார்க்கிறேன் | ஆமா அதுவே சரியான நேரம்
SHOWN book: சரி அதையே புக் பண்ணிடுங்க சார் | அது ஓகே தான் கன்ஃபார்ம் பண்ணிடுங்க
SHOWN book: நல்லது அப்படியே செய்ங்க | ஆமாம் எனக்கு சம்மதம் | ஆமா சொன்னது சரி தான்
SHOWN book: சரிங்க சார் நான் இருக்கேன் வாங்க | ம்ம் ஆமா பண்ணுங்க | ஆமா கரெக்ட் தான் அனுப்பி விடுங்க
SHOWN book: ஓகே டன் | டன் சார் | தாராளமா வாங்க | கண்டிப்பா வாங்க வீட்ல தான் இருப்போம்
SHOWN book: ஆமா புதன்கிழமை சாயங்காலம் வாங்க நான் வீட்ல இருப்பேன் | சரி நாளை மாலை வந்தால் போதும்
SHOWN book: ஓகே ஓகே நாளைக்கு ஈவ்னிங் கொண்டு வந்து குடுங்க | ஆமாங்க அந்த டைம்ல இருப்பேன்
SHOWN book: aamanga appadiye vachukonga | aama neenga sonna madhiriye pannidunga
SHOWN book: seringa nalaiku sayangalam veetla iruken kondu vanga | aama adhuve sariyana neram
SHOWN book: seri adhaye book pannidunga sir | adhu ok dhan confirm pannidunga | ok done
SHOWN book: dharalama vanga | aama andha timela irupen | seri nalaiku evening vandha podhum
SHOWN book: aama correct ah irukum | ok pa adhe time ku vandhudunga
SHOWN book: அப்படியே இருக்கட்டும் புக் பண்ணிடுங்க | எனக்கு ஓகே | எங்களுக்கு ஓகே தான் வாங்க
SHOWN book: அது ஓகே | எல்லாம் ஓகே | எல்லாம் சரியா இருக்கு | ஆமா கரெக்டா இருக்கும்
SHOWN book: எனக்கு வசதியா இருக்கும் | அந்த நேரம் வசதி தான் | ஒண்ணும் பிரச்சனை இல்ல வாங்க
SHOWN book: எந்த பிரச்சனையும் இல்ல அனுப்புங்க | அது எனக்கு ஒத்து வரும் | ஒத்து வரும் பண்ணிடுங்க
SHOWN book: அந்த டைம் செட் ஆகும் | எனக்கு செட் ஆகும் வாங்க | அப்போ ஃப்ரீ தான் வாங்க
SHOWN book: சம்மதம் அனுப்புங்க | முழு சம்மதம் | நான் ஒத்துக்கிறேன் | ஏத்துக்கிறேன்
SHOWN book: உறுதி பண்ணிடுங்க | உறுதியா வாங்க | உறுதி செய்கிறேன் | ஃபிக்ஸ் பண்ணிடுங்க
SHOWN book: ஃபைனல் பண்ணிடுங்க | டன் பண்ணிடுங்க | ஓகே டன் நன்றி | சூப்பர் வாங்க | பெர்ஃபெக்ட்
SHOWN book: பெர்பெக்ட் டைம் | யெஸ் ஓகே | நல்லதுங்க | நல்லது வாங்க | நல்ல டைம் தான் வாங்க
SHOWN book: ஆமா அனுப்பி விடுங்க | சரி பண்ணி விடுங்க | ஓகே போட்டு விடுங்க | சரி கொண்டு வந்து விடுங்க
SHOWN book: ஆமா புக் பண்ணி விடுங்க | ஆமா பதிவு செய்யவும் | சரி உறுதி செய்யவும்
SHOWN book: ஆம் அனுப்பி வைக்கவும் | ஆம் ஏற்பாடு செய்யுங்கள் | சரி ஏற்பாடு பண்ணுங்க
SHOWN book: ஆமா அரேஞ்ச் பண்ணுங்க | ஓகே ஷெட்யூல் பண்ணுங்க | ஓகே ப்ரொசீட் பண்ணுங்க | கோ அஹெட்
SHOWN book: முடிச்சிடுங்க சரி | ஆமா முடிச்சு விடுங்க | சரி பாத்து பண்ணுங்க
SHOWN book: சரிங்க பார்த்து செய்யுங்க | ஆமா அந்த நேரத்துக்கே வாங்க | சரி அதே டைம்க்கு வாங்க
SHOWN book: சரி அதே டைம்ல குடுங்க | அதே நேரத்துல வாங்க | அதையே பண்ணுங்க | அதையே கன்ஃபார்ம் பண்ணுங்க
SHOWN book: சரி அதே மாதிரி பண்ணுங்க | நீங்க சொன்ன நேரத்துக்கே வாங்க | நீங்க சொன்னபடியே செய்யுங்க
SHOWN book: சொன்ன டைம்ல வாங்க | சரி சொன்ன நேரத்துக்கு வாங்க | நீங்க சொன்னது சரி
SHOWN book: நீங்க சொல்றது சரி தான் | ஆமா நான் வீட்ல இருப்பேன் | ஆமா வீட்ல தான் இருக்கேன்
SHOWN book: சரி நான் வெயிட் பண்றேன் | சரி வெயிட் பண்ணுறேன் வாங்க | ஆமா காத்திருக்கேன்
SHOWN book: சரி காத்துட்டு இருப்பேன் | சரி நான் காத்திருப்பேன் | ஓகே நான் ரெடியா இருப்பேன்
SHOWN book: சரி நான் ரெடி | ஆமா எல்லாரும் வீட்ல இருப்போம் | சரி யாராவது இருப்பாங்க
SHOWN book: ஓகே வீட்ல ஆள் இருக்கும் | சரி நான் எங்கயும் போக மாட்டேன்
SHOWN book: ஆமா வீட்ல தான் இருப்பேன் எங்கயும் போகல | சரி அதுக்குள்ள வந்துடுவேன்
SHOWN book: சரி நான் வீட்டுக்கு வந்துடுவேன் | ஆமா அன்னைக்கு வீட்ல தான் இருப்பேன்
SHOWN book: சரி அன்னைக்கு லீவு தான் வாங்க | ஆமா அப்போ வீட்ல இருப்பேன் | சரி எதிர்பார்க்கிறேன்
SHOWN book: ஓகே சார் எதிர்பாக்குறேன் | சரி நான் வாங்கிக்கிறேன் | ஆமா வாங்கிப்பேன்
SHOWN book: சரி வாங்கிடுறேன் | ஓகே நான் எடுத்துக்குறேன் | ஆம் பெற்றுக்கொள்கிறேன்
SHOWN book: சரி அம்மா வாங்கிப்பாங்க | சரி அப்பா வாங்கிக்குவார் | ஓகே என் பொண்ணு வாங்கிப்பா
SHOWN book: ஆமா தம்பி வாங்கிக்குவான் | சரி கேஷ் ரெடியா வச்சிருக்கேன் | ஆமா பணம் ரெடி
SHOWN book: ஓகே காசு எடுத்து வச்சுட்டேன் | சரி சில்லறை ரெடியா வச்சிருப்பேன்
SHOWN book: ஓகே கேஷ் குடுத்துடுறேன் | சரி பணம் குடுத்துடுவேன் | சரி காசு தந்துடுறேன் வாங்க
SHOWN book: ஓகே ரொம்ப நன்றி | சரி தேங்க்ஸ் ப்ரோ | நன்றிங்க வாங்க | சரிங்க சிரமத்துக்கு மன்னிக்கவும்
SHOWN book: ஆமா சாரி லேட் ஆயிடுச்சு | சரி இந்த தடவ மிஸ் ஆகாது | சரி இந்த தடவை கண்டிப்பா எடுப்பேன்
SHOWN book: ஓகே இந்த வாட்டி போன் எடுப்பேன் | சரி போன் ஆன்ல இருக்கும்
SHOWN book: சரி போன் பக்கத்துலயே வச்சிருப்பேன் | ஆமா மறந்துடாதீங்க | சரி மறக்காதீங்க
SHOWN book: ஓகே மிஸ் பண்ணிடாதீங்க | சரி லேட் பண்ணாதீங்க | சரி லேட் ஆக்காதீங்க | ஓகே டைம்க்கு வாங்க
SHOWN book: சரி கரெக்டா வாங்க | சரி கரெக்ட் டைம்க்கு வாங்க | ஆமா கண்டிப்பா வரணும்
SHOWN book: சரி இந்த தடவ கண்டிப்பா வாங்க | சரி பத்திரமா கொண்டு வாங்க | சரி பாத்து கொண்டு வாங்க
SHOWN book: சரிங்க அண்ணாச்சி வாங்க | சரி டா வா | ஓகே மச்சி வா | சரி தலைவா | ஓகே ஜி வாங்க
SHOWN book: சரிங்க மேடம் | ஆமா மேடம் அனுப்புங்க | சரி நாளைக்கு பாக்கலாம் வாங்க
SHOWN book: ஆமா நாளைக்கு சாயங்காலம் வந்தா போதும் | சரி அந்த நேரம் குடுத்தா போதும்
SHOWN book: ஆமா நாளைக்கு சாயங்காலம் அனுப்பினா போதும் | ஆமா நாளைக்கு சாயங்காலம் வந்தா சரி
SHOWN book: ஆமா நாளை மாலை தான் | ஆமா புதன்கிழமை மாலை சரி தான் | சரி புதன் சாயங்காலம் ஃபிக்ஸ்
SHOWN book: நாளைக்கு சாயங்காலம் கன்ஃபார்ம் | நாளைக்கு சாயங்காலமே வாங்க
SHOWN book: ஆமாம் எனக்கு அந்த பார்சல் வேணும் அனுப்புங்க | ஆமா வேணும் வாங்க | சரி டெலிவரி பண்ணுங்க
SHOWN book: ஆமா டெலிவர் பண்ணிடுங்க | சரி கொண்டாந்து குடுங்க | சரி வீட்டுக்கு கொண்டு வாங்க
SHOWN book: ஆமா வீட்ல வந்து குடுங்க | சரி அதே அட்ரஸ்ல குடுங்க | ஓகே அதே அட்ரஸுக்கு அனுப்புங்க
SHOWN book: சரி வரச்சொல்லுங்க | ஆமா வர சொல்லுங்க நாளைக்கு | சரி அந்த நேரம் ஆள அனுப்புங்க
SHOWN book: appadiye irukattum book pannidunga | enaku ok | engaluku ok dhan vanga | adhu ok
SHOWN book: ellam ok | ellam sariya iruku | enaku vasadhiya irukum | andha neram vasadhi dhan
SHOWN book: onnum prachana illa vanga | endha prachanaiyum illa anupunga | adhu enaku othu varum
SHOWN book: andha time set aagum | enaku set aagum vanga | appo free dhan vanga
SHOWN book: sammadham anupunga | naan othukiren | urudhi pannidunga | fix pannidunga
SHOWN book: final pannidunga | done pannidunga | ok done nandri | super vanga | perfect | yes ok
SHOWN book: nalladhu vanga | nalla time dhan vanga | aama anupi vidunga | seri panni vidunga
SHOWN book: ok potu vidunga | seri kondu vandhu vidunga | aama book panni vidunga
SHOWN book: seri confirm panni vidunga | aama erpadu pannunga | aama arrange pannunga
SHOWN book: ok schedule pannunga | ok proceed pannunga | go ahead | mudichidunga seri
SHOWN book: seri pathu pannunga | aama andha nerathuke vanga | seri adhe time ku vanga
SHOWN book: seri adhe time la kudunga | adhaye pannunga | adhaye confirm pannunga
SHOWN book: seri adhe madhiri pannunga | neenga sonna nerathuke vanga | neenga sonnapadiye seinga
SHOWN book: sonna time la vanga | aama sonnadhu seri dhan | neenga sonnadhu correct
SHOWN book: neenga solradhu seri dhan | aama naan veetla irupen | aama veetla dhan iruken
SHOWN book: seri wait panuren vanga | aama kathirukken | seri kathutu irupen
SHOWN book: ok naan ready ah irupen | seri naan ready | aama ellarum veetla irupom
SHOWN book: seri yaravadhu irupanga | seri adhukulla vandhuduven | seri naan veetuku vandhuduven
SHOWN book: aama anniku veetla dhan irupen | seri anniku leave dhan vanga | aama appo veetla irupen
SHOWN book: seri ethirpakuren | ok sir edhirpakiren | seri naan vangikiren | aama vangipen
SHOWN book: seri vangiduren | ok naan eduthukuren | seri amma vangipanga | seri appa vangikuvar
SHOWN book: ok en ponnu vangipa | aama thambi vangikuvan | seri cash ready ah vachiruken
SHOWN book: aama panam ready | ok kaasu eduthu vachuten | seri chillarai ready ah vachirupen
SHOWN book: ok cash kuduthuduren | seri panam kuduthuduven | ok romba nandri | seri thanks bro
SHOWN book: nandringa vanga | seringa siramathuku mannikavum | aama sorry late ayiduchu
SHOWN book: seri indha thadava miss aagadhu | seri indha thadava kandippa edupen
SHOWN book: ok indha vaati phone edupen | seri phone on la irukum | aama marandhudadhinga
SHOWN book: seri marakadhinga | ok miss pannidadhinga | seri late pannadhinga | ok timeku vanga
SHOWN book: seri correct ah vanga | seri correct time ku vanga | aama kandippa varanum
SHOWN book: seri indha thadava kandippa vanga | seri pathirama kondu vanga | seri da vaa
SHOWN book: ok machi vaa | seri thalaiva | ok ji vanga | seringa madam | seri nalaiku pakalam vanga
SHOWN book: aama nalaiku sayangalam vandhal podhum | seri andha neram kudutha podhum
SHOWN book: aama nalaiku sayangalam anupina podhum | aama nalaiku evening vandha seri
SHOWN book: aama nalaiku evening dhan | aama budhan kizhamai maalai seri dhan
SHOWN book: seri budhan evening fix | nalaiku evening confirm | nalaiku sayangaalame vanga
SHOWN book: aama enaku andha parcel venum anupunga | aama venum vanga | seri delivery pannunga
SHOWN book: aama deliver pannidunga | seri kondandhu kudunga | seri veetuku kondu vanga
SHOWN book: aama veetla vandhu kudunga | seri adhe address la kudunga | ok adhe address ku anupunga
SHOWN book: seri vara sollunga | aama vara sollunga nalaiku | seri andha neram aala anupunga
SHOWN book: sari ok | sary anna | serri | okk pannunga | ok pannunga pa | aamaa pannidunga
SHOWN book: aama bro | ss ok | yes pannunga | yes anna vanga | हाँ वैसा ही रहने दीजिए
SHOWN book: ऐसे ही रहने दो बुक कर दो | मुझे ठीक लगा | हमारे लिए ठीक है आ जाओ | सब ठीक है
SHOWN book: सब सही है | हाँ बिल्कुल सही रहेगा | मेरे लिए सुविधाजनक है | वो टाइम सही है
SHOWN book: कोई दिक्कत नहीं आ जाओ | किसी तरह की दिक्कत नहीं भेज दीजिए | मुझे मंजूर है
SHOWN book: मंज़ूर है भेज दो | मैं सहमत हूं | स्वीकार है | पक्का कर दीजिए | फिक्स कर दो
SHOWN book: फाइनल कर दीजिए | डन | ओके डन धन्यवाद | बढ़िया आ जाओ | परफेक्ट | एकदम परफेक्ट | यस ओके
SHOWN book: अच्छी बात है आ जाओ | हां भेज दीजिएगा | हाँ करवा दीजिए | जी बुक करवा दीजिएगा
SHOWN book: हाँ व्यवस्था कर दीजिए | हाँ अरेंज कर दो | ओके शेड्यूल कर दो | ओके प्रोसीड करो | गो अहेड
SHOWN book: हाँ निपटा दो | हाँ देख के कर दो | हाँ उसी समय आ जाइए | ठीक है उसी टाइम पर दे देना
SHOWN book: उसी वक्त आना | वही कर दो | वही कन्फर्म कर दीजिए | हाँ वैसे ही कर दो
SHOWN book: जैसा आपने कहा वैसा ही करो | आपने जो समय बताया उसी पर आ जाओ | हाँ आपने सही कहा
SHOWN book: हाँ मैं घर पर रहूंगा | हाँ घर पर ही हूं | ठीक है मैं इंतज़ार करूंगा
SHOWN book: ठीक है इंतजार कर रहा हूं | हां मैं तैयार रहूंगा | हाँ सब घर पर होंगे
SHOWN book: ठीक है कोई ना कोई रहेगा | ठीक है मैं कहीं नहीं जाऊंगा | ठीक है तब तक आ जाऊंगा घर
SHOWN book: हाँ उस दिन घर पर ही हूं | ठीक है उस दिन छुट्टी है आ जाओ | ठीक है मैं ले लूंगा
SHOWN book: हाँ रिसीव कर लूंगी | ठीक है मम्मी ले लेंगी | ठीक है पापा रिसीव कर लेंगे
SHOWN book: ओके मेरी बेटी ले लेगी | ठीक है कैश तैयार रखूंगा | हाँ पैसे रेडी हैं
SHOWN book: ओके पैसे निकाल के रखे हैं | ठीक है खुल्ले रखूंगा | ओके कैश दे दूंगा
SHOWN book: ओके बहुत बहुत धन्यवाद | ठीक है थैंक्स भाई | धन्यवाद जी आ जाइए | जी परेशानी के लिए माफी
SHOWN book: ओके लेट जवाब के लिए सॉरी | ठीक है इस बार मिस नहीं होगा | ठीक है इस बार फोन जरूर उठाऊंगा
SHOWN book: ठीक है फोन चालू रहेगा | हाँ भूलना मत | ठीक है भूलिएगा नहीं | ओके देर मत करना
SHOWN book: ठीक है टाइम पर आना | ठीक है सही समय पर आइएगा | हाँ जरूर आना | ठीक है इस बार पक्का आना
SHOWN book: ठीक है ध्यान से लाना | ठीक है काका आ जाओ | ठीक है यार | ओके बॉस | ठीक है मैडम
SHOWN book: जी मैडम भेज दीजिए | ठीक है कल मिलते हैं | ठीक है कल शाम को आ जाए तो अच्छा है
SHOWN book: हाँ कल शाम को ही | हाँ बुधवार शाम सही है | ठीक है बुधवार शाम फिक्स | कल शाम कन्फर्म
SHOWN book: कल शाम को ही आ जाइए | हाँ मुझे वो पार्सल चाहिए भेज दो | हाँ चाहिए आ जाओ
SHOWN book: ठीक है डिलीवरी कर दो | हाँ डिलीवर कर दीजिए | ठीक है घर पर ले आओ
SHOWN book: ठीक है उसी पते पर दे दो | ओके सेम एड्रेस पर भेज दो | हाॅं भेज दो | हॉं जी ठीक है
SHOWN book: हा भाई कर दो | हाँजी कर दीजिये | ठिक है | ठीक हैं भेज दो | ठीक हे कर दो | ओक भेज दो
SHOWN book: जी हजूर | बिलकुल भेजिए | बिल्कुल जी आइए | हाँ जी पक्का आइएगा | जरूर भेजिए | जरुर आइए
SHOWN book: बेशक भेज दो
SHOWN unbooked: சரி ஆனா காலைல வாங்க | ஆமா ஆனா வேற நாள் வேணும் | சரி டைம் கொஞ்சம் மாத்தி குடுங்க
SHOWN unbooked: ஓகே நாளைக்கு இல்ல வெள்ளிக்கிழமை | சரி மாத்திடுங்க | ஆமா மாத்துங்க
SHOWN unbooked: சரி வேற நேரம் மாத்தி அனுப்புங்க | ஆமாங்க தேதி மாத்தணும் | மாத்திக்கலாம் சரி
SHOWN unbooked: சரி கொஞ்சம் லேட்டா வாங்க | சரி சீக்கிரம் காலையிலேயே வாங்க | seri maathidunga
SHOWN unbooked: aama maathunga | ok maathi anupunga | seri vera time kudunga
SHOWN unbooked: ok aana friday ku maathunga | seri innoru naal vanga
SHOWN unbooked: aama aana konjam late ah vanga | seri naalaikku venam | ok va? | हाँ बदल दो
SHOWN unbooked: ठीक है टाइम बदल के भेजो | हाँ लेकिन सुबह | ठीक है पर परसों | जी दूसरे दिन भेजो
SHOWN unbooked: ஆமா ஆனா ஆறு மணிக்கு மேல தான் வரணும் | சரி ஆனா வீட்ல யாரும் இருக்க மாட்டாங்க
SHOWN unbooked: ஓகே நாளைக்கு காலைல வாங்க | வேற நாளைக்கு மாத்த முடியுமா
SHOWN unbooked: சரி வெள்ளிக்கிழமைக்கு மாத்திடுங்க | ஆமாம் மாற்றுங்கள் | ஓகே மாற்றவும்
SHOWN unbooked: சரி நேரத்தை மாற்றவும் | மாத்தினா நல்லா இருக்கும் | சரி மாத்தினா நல்லா இருக்கும்
SHOWN unbooked: ஆமா மாத்தி விடுங்க | seri maathi vidunga | aama maathina nalla irukum
RETURN returned: சரி திருப்பி எடுத்துக்கோங்க | ஆமா வேண்டாம் திருப்பி அனுப்பிடுங்க
RETURN returned: seri return pannidunga | हाँ वापस ले जाओ | ஆமா ரிட்டர்ன் எடுத்துக்கோங்க
RETURN returned: ஆமா எனக்கு வேண்டாம் கேன்சல் பண்ணிடுங்க
RETURN unreturned: சரி நாளைக்கு கொண்டு வாங்க | இல்ல இல்ல எனக்கு வேணும் | திருப்பி அனுப்ப வேணாம்
RETURN unreturned: seri anupunga veetuku | नहीं वापस मत भेजो
RETURN unreturned: வேணாம் ரிட்டர்ன் வேணாம் நாளைக்கு சாயங்காலம் கொண்டு வாங்க
PAY paid: சரி லிங்க் அனுப்புங்க | ஆமா ஆன்லைன்ல கட்டுறேன் | seri online ku maathunga
PAY paid: हाँ ऑनलाइन कर दो
PAY unpaid: இல்ல கேஷ் தரேன் | seri cash tharen | ठीक है कैश दूंगा
ASK nothing: நாளைக்கு முடியாது | புதன்கிழமை வேணாம் | வெள்ளிக்கிழமை ஊர்ல இருக்க மாட்டேன்
ASK nothing: நாளைக்கு சொல்றேன் | nalaiku veetla yaarum illa | naalaiku mudiyathu
ASK nothing: velli kizhamai oorukku poren | naalaikku kelvi pattu solren | कल नहीं हो पाएगा
ASK nothing: शुक्रवार को शादी में जाना है | कल सोच के बताऊंगी
OPEN return: பார்சல் வேணாம் திருப்பி அனுப்பிடுங்க | enaku indha parcel vendam return pannidunga
OPEN return: मुझे नहीं चाहिए वापस कर दो | இது நான் ஆர்டர் பண்ணல திருப்பி எடுத்துட்டு போங்க
OPEN return: வேற கடைல வாங்கிட்டேன் இனி வேணாம்
OPEN stop: மெசேஜ் அனுப்பாதீங்க | message anupatheenga | मैसेज करना बंद करो
SHOWN_ADDRESS saved: ஆமா அட்ரஸ் சரி தான் | சரியா இருக்கு அனுப்புங்க
SHOWN_ADDRESS saved: சரி கரெக்ட் போய் புக் பண்ணுங்க
SHOWN_ADDRESS unbooked: இல்ல அட்ரஸ் தப்பு
RETURN wish wed morning: இல்ல திருப்பி அனுப்பாதீங்க நாளைக்கு காலைல வாங்க
RETURN wish wed morning: illa return venam nalaiku kaalaila vanga
REFUSED wish wed evening: நான் வேணாம்னு சொல்லல நாளைக்கு சாயங்காலம் கொண்டு வாங்க
REFUSED wish wed evening: naan venamnu sollala nalaiku sayangalam kondu vanga
REFUSED wish wed morning: தெரியாம வேணாம்னு சொல்லிட்டாங்க நாளைக்கு காலைல அனுப்புங்க
REFUSED return: ஆமா வேண்டாம் திருப்பி அனுப்பிடுங்க
"""

# Clear to a person, and we still ask once more. That costs a message and books nothing wrong.
ASKED_ONCE_MORE = """
ASK wish wed morning: bro naliku morng vanga
ASK wish wed morning: நாளைக்கு காலைல இருந்து மதியம் வரைக்கும் இருப்பேன் காலைலயே வந்துடுங்க
ASK wish fri evening: innum vendam, velli kizhama saayandhiram konduvanga
ASK wish fri afternoon: जुमे को दोपहर बाद
SLOT wish afternoon: மதியத்துக்கு மேல
DAY wish fri: शुक्रवार ही रखो
SHOWN book: seri appo nalaiku pakalam | அந்த நேரம் ஃப்ரீ தான் | ஓகே தொந்தரவுக்கு மன்னிக்கணும்
SHOWN book: சரி லேட் ரிப்ளைக்கு சாரி | seri naan wait panren | seri naan engayum poga maten
SHOWN book: seri ga | aprm enna anupunga | ये मुझे सूट करेगा | ठीक है संभाल के लाना
SHOWN book: हाँ चाचा जी भेज दो | हाँ घर आकर दे दो | ठीक है भाई को भेज दो उस समय
SHOWN book: हाँ लड़के को भेज दो
ASK wish wed evening: காலைல எட்டு மணிக்கெல்லாம் கிளம்பிடுவேன் அதனால நாளைக்கு சாயங்காலம் தான் \
சரிப்படும்
ASK wish wed evening: anne nethu hospital la irundhen adhan edukka mudiyala nalaiku sayandharam \
vandhinga na kandippa irupen
RETURN returned: சரிங்க திரும்ப எடுத்துட்டு போங்க
RETURN wish fri evening: வேணாம் ரிட்டர்ன் பண்ணாதீங்க வெள்ளிக்கிழமை சாயங்காலம் புக் பண்ணுங்க
"""


def understood() -> Iterator[Said]:
    return whole(UNDERSTOOD, "whole sentences")


def asked_once_more() -> Iterator[Said]:
    return whole(ASKED_ONCE_MORE, "asked once more")
