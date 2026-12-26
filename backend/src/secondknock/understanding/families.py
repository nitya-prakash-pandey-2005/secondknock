"""Groups of words that point to one wish, for `second_look.py`.

A single spelling is enough for Hindi and Tamil, see `sounds.py`. A `*` at the end stands for any
ending, and `_` joins words that must follow each other. No group decides anything alone.
"""

from collections.abc import Callable, Sequence

from secondknock.understanding.sounds import hindi_key, is_shortened, tamil_key
from secondknock.understanding.words import TIME_WORDS, edits, fold, spellings_of

# A short key fits too many words.
_SHORTEST_TAMIL = 5


def _is_tamil(word: str) -> bool:
    return any("\u0b80" <= char <= "\u0bff" for char in word)


class Family:
    """Words for one thing in all four languages.

    `as_typed` holds words that sound like an everyday word. They count only as they are written.
    """

    def __init__(
        self, english: str = "", hindi: str = "", tamil: str = "", as_typed: str = ""
    ) -> None:
        self._plain = {
            tuple(entry.split("_"))
            for entry in fold(f"{english} {hindi} {tamil} {as_typed}").split()
        }
        self._hindi = {tuple(map(hindi_key, e.split("_"))) for e in fold(hindi).split()}
        self._tamil = {tuple(map(tamil_key, e.split("_"))) for e in fold(tamil).split()}
        self._longest = max(map(len, self._plain))

    def __contains__(self, word: object) -> bool:
        return isinstance(word, str) and self.is_in([word])

    def is_in(self, words: Sequence[str]) -> bool:
        hindi = [hindi_key(word) for word in words]
        # A short Latin word is compared as it is typed.
        tamil = [
            tamil_key(word) if _is_tamil(word) or len(word) >= _SHORTEST_TAMIL else "-"
            for word in words
        ]
        return any(
            _is_there(said, entries, self._longest)
            for said, entries in ((words, self._plain), (hindi, self._hindi), (tamil, self._tamil))
        )


def _is_there(said: Sequence[str], entries: set[tuple[str, ...]], longest: int) -> bool:
    for i in range(len(said)):
        for size in range(1, min(longest, len(said) - i) + 1):
            if tuple(said[i : i + size]) in entries:
                return True
        if any(
            len(entry) == 1 and entry[0].endswith("*") and said[i].startswith(entry[0][:-1])
            for entry in entries
        ):
            return True
    return False


NOT = Family(
    "not no dont never wont cant didnt nothing without",
    "nahi mat na nai bina",
    "illa illai ille venaam vendaam venda maatten maattom mudiyaadhu koodaadhu",
)
WANT = Family(
    "want need require interested",
    "chahiye chahie chahta chahti chahte lena leni zaroorat jarurat",
    "venum vendum thevai theva",
)
ASKS = Family(
    "what why how when where who which whose",
    "kya kyu kyun kyon kaun kab kahan kaise kitna kitne kitni kaunsa konsa kidhar",
    """enna yen eppo eppodhu eppadi epdi evlo evvalavu yaaru edhukku ethana ethanai varumaa
    mudiyumaa irukkumaa irukkaa theriyumaa kidaikkumaa eppavum""",
)
TELL_ME = Family(
    "tell_me let_me_know suggest recommend looking_for",
    "batao bataiye bata_do sunao sunaiye suna_do",
    "sollunga sollungal",
)

HUMAN = Family(
    """human person manager executive supervisor representative operator staff senior officer agent
    customer_care customer_support customer_service support_team helpline""",
    """insaan adhikari afsar manager malik vyakti staff senior customer_care helpline
    helplain aadmi_se""",
    """manushan manushanga manidhan adhikaari officer manager customer_care customer_carela
    helpline aal aalu aala aale
    yaaraavadhu yaaravadhu yaaraiyaavadhu yaarayavadhu yaaraiyavadhu yaarkittayaavadhu""",
)
SOMEONE = Family("someone somebody anyone team", "kisi koi", "yaaraavadhu yaaraachum")
CALL_ME = Family(
    "call_me ring_me phone_me contact_me call_back callback",
    """call_karo call_karao call_karwao call_karwaiye call_kara call_karwa call_kar phone_karo
    phone_karwao phone_karwaiye""",
    "call_pannunga call_panna phone_pannunga phone_panna koopidunga koopida",
)
DRIVER = Family(
    "delivery_agent delivery_boy delivery_guy delivery_man delivery_person delivery_executive",
    "delivery_wala",
)
# "Call me before you come" is a word for the driver.
BEFORE = Family("before when once", "pehle jab", "munnadi munnaadi varumbodhu")
MACHINE = Family(
    "machine robot bot computer ai automated", "machine robot bot", "machine* robot bot"
)
TALK = Family(
    "talk speak chat connect discuss talking speaking",
    "baat baatcheet milwao milwa bulao bula bulaiye bulwao",
    "pesanum pesa pesunga pesalaam pesuren pesi pesurathu koopidunga",
)
GIVE_ME = Family(
    "give_me get_me",
    "mujhe_do mujhe_de number_do number_de number_dijiye",
    "number_kudunga number_anuppunga number_thaanga",
)
GIVE = Family(
    "give leave hand handover drop keep",
    "de dena dedo dijiye dijiyega dedena chhod chhodo chhodna rakh rakhna rakhwa pakda saunp",
    """kudunga kudungal kuduthudunga kuduthurunga kudutthidunga kodunga koduthudunga vainga
    vachidunga vechudunga vachudunga tharunga kudu kuduthudu kuduthuttu kuduthu""",
)
LEAVE = Family(
    "leave keep drop",
    "rakh rakhna rakho rakhdo rakhdena chhod chhodo chhodna chod chodo choddo chor",
    "vachidunga vechudunga vachudunga vechidunga",
)
AT_THE_DOOR = Family(
    "doorstep the_door my_door at_door front_door the_gate my_gate at_gate main_gate",
    "gate_pe gate_par gate_ke darwaze_pe darwaze_par darwaze_ke darwaje_pe ghar_ke_bahar",
    "gate_la vaasalla vasalla",
)
NEXT_DOOR = Family(
    """neighbour neighbor neighbours neighbors nextdoor next_door guard watchman security
    gatekeeper reception receptionist lobby concierge caretaker""",
    """padosi pados padosan bagal_wale bagal_wali bagal_ke bagal_mein bagal_me baju_wale side_wale
    saamne_wale saamne_wali guard chowkidar""",
    "pakkathu pakkaththu ethir edhir ethirtha watchman",
)

PAID = Family(
    "already_paid have_paid been_paid was_paid i_paid we_paid debited deducted paid_already",
    "kat_gaya kat_gaye kat_gayi kat_chuka katgaya",
    "kattitten kattiten kattiyaachu selutthitten kattittom kattiyirukken",
)
PAYING = Family(
    "pay paying paid payment online upi gpay phonepe paytm card netbanking",
    "paisa paise payment online bhugtan paytm gpay upi card",
    "panam kaasu payment online gpay",
)
ALREADY = Family("already", "pehle_hi pahle_hi already", "erkanave munnadiye already")
ONLINE = Family(
    """online upi gpay googlepay google_pay phonepe phone_pe paytm card netbanking net_banking
    prepaid paylink pay_link payment_link""",
    "online upi gpay google_pay gugal_pe phonepe phone_pe fonpe paytm card prepaid",
    "online* aanlain* upi* yupiai* upiai* gpay* phonepe* paytm card kaard*",
)
# What people do with an online payment. "I ordered it online" is something else.
PAY_THAT_WAY = Family(
    """pay paying payment pays option mode method switch change convert do make possible can could
    want prefer instead""",
    """karo kar kardo karna karni karunga karungi karenge dunga dungi denge dena de badal badlo
    payment pay hoga sakta sakti sakte chahiye bhej""",
    """pannunga panren pannuren pannidren pannidaren panniduren pannalaama pannalaam pannanum
    kattaren katturen kattalaam kattalaama kattidaren kattidren kattiduren kattanum maathunga
    maathidunga maathi mudiyumaa payment pay kudukkalaama kudukkuren""",
)
BOUGHT_ONLINE = Family(
    "ordered order site website shopping bought", "order mangaya mangwaya kharida", "order vaangi*"
)
CASH = Family("cash cod", "cash nakad cod", "cash kaasu cod")
AGAIN = Family(
    "again instead still anyway",
    "phir_se fir_se dobara dubara wapas phirse",
    "marubadiyum marupadiyum thirumba thirumbavum meendum",
)
SEND = Family(
    "send bring deliver resend",
    "bhej bhejo bhejna bhejwa bhijwa lao laana la bhejdo pahuncha",
    "anuppunga anuppa anuppu anuppidunga anuppalaama kondu",
)
ONLY = Family("only just rather", "hi sirf bas", "dhaan mattum")
RIGHT = Family(
    "fine ok okay yes correct better final", "theek sahi haan pakka final", "sari seri aama correct"
)

DONE = Family(
    "already done completed successful",
    "tha diya diye di kiya gaya gayi hogaya chuka chuki chuke",
    """panniten pannitten panniyaachu pannittom aachu aayiduchu kuduthutten kuduthuten
    kuduthaachu erkanave mudinjiduchu""",
)
NOT_YET_PAID = Family(
    """will if when ready salary refund back can cant unable failed fail didnt not arrange
    arranged""",
    """dunga dungi denge karunga karungi karenge agar jab taiyar ready wapas refund mila mile
    milega salary fail nahi rakha rakhe nikal nikala""",
    "kuduppen tharen kattaren katren illa ready refund salary",
)

CHEAPER = Family(
    "less lower reduce discount concession cheaper waive waiver reduction knock slash cut",
    "kam kum sasta sasti chhoot discount muft concession",
    "kammi kammiya kurai* korai* kurachu* korachu* korach* thallupadi ilavasam discount",
)
MONEY = Family(
    "price charge charges amount rupees rs inr rupee cost percent fee fees money",
    "paisa paise rupaye rupaya rupay charge charges daam kimat kharcha bhaav rate ret",
    "rubaai rubaa rooba rupaai kaasu panam vilai charge",
)
CHARGE = Family("charge charges fee fees", "charge charges kharcha", "charge kattanam")
REMOVE = Family(
    "remove drop skip cancel minus",
    "hata hatao hatado hataiye hata_do hata_dijiye mat_lo mat_lagao",
    "eduthudunga eduthurunga edunga eduthuttu neekkunga illaama illama venaam vendaam",
)
OFFER = Family("offer offers coupon cashback voucher", "offer ofar coupon", "offer ofar aafar")
HALF = Family("half", "aadha aadhe aadhi", "paadhi paathi")
# "Make it 400": beside an amount.
FOR_THIS_MUCH = Family(
    "make_it do_it_for give_it_for give_for take_it_for",
    "me_do me_de me_dedo mein_do",
    "ku_kudunga",
)
ACT = Family(
    "reduce give make do",
    "karo kar_do kardo kijiye kariye karna do dedo de_do dijiye",
    "pannunga pannungal kudunga podunga tharunga pannuveengala pannidunga",
)
# "Maaf karo" alone asks to be forgiven. Beside a charge it asks to pay less.
WAIVED = Family("waive waived", "maaf muft", "ilavasam")
# "I am free tomorrow" is about their time.
FOR_FREE = Family(
    "for_free free_of make_it_free do_it_free free_delivery",
    "free_kar free_karo free_kardo free_me free_mein free_delivery",
    "free_ah free_a free_la free_delivery free_telivari",
)
AT_LEAST = Family("at_least more_or_less", "kam_se_kam")

CANCEL = Family(
    "cancel cancellation return rto refuse reject",
    """cancel radd return lauta lautao lautado lauta_do wapas_le wapas_kar wapas_bhej wapas_karo
    le_jao le_jaiye""",
    "cancel kaansal kensal return ritarn raththu thiruppi_anuppunga thiruppi_eduthukonga",
)
COMES_BACK = Family(
    "returning will_return i_return back_on return_on",
    "aaunga aaungi aayenge lautunga lautungi lautenge aane",
    "varuven varuvom vandhuduven thirumbi",
)
NO_USE = Family(
    """no_need not_interested dont_need dont_want not_needed not_required changed_my_mind
    no_longer""",
    """nahi_lena nahi_leni lena_nahi leni_nahi zaroorat_nahi jarurat_nahi nahi_chahiye
    chahiye_nahi zaroorat_hi_nahi chahiye_hi_nahi""",
    "thevaiyilla thevaiyillai thevai_illa theva_illa thevaillai venaam vendaam",
)
# "Leave it" may give up the parcel or a discount. The rest of the message decides.
LEAVE_IT = Family("forget_it leave_it", "rehne_do rahne_do rehnedo jaane_do", "vidunga vitudunga")
MESSAGE = Family("message messages msg text sms call calls", "message msg sandesh", "message")
BOUGHT = Family(
    "bought purchased got ordered",
    "le_liya le_li leliya khareed_liya kharid_liya mangwa_liya mil_gaya kharid",
    "vaangitten vaangittom vaangiten vaangitom vaangiyaachu vaanginen",
)
ANOTHER = Family(
    """another elsewhere somewhere_else other_shop other_site local nearby from_a_shop from_shop
    from_the_shop from_market from_the_market from_amazon from_flipkart""",
    "dusra dusri dusre doosra doosri doosre kahin_aur aur_kahin aur_jagah bazaar",
    "vera vere veru innoru",
)
# "I got another house" is no reason to send the parcel back.
WHERE_THEY_LIVE = Family(
    "address number house home flat", "pata address number ghar", "address mugavari veedu number"
)
PLACES = Family("office shop gate home house", "office dukaan ghar gate", "office kadai veetla")

ABUSE = Family(
    """idiot idiots stupid stupids useless fraudsters cheaters cheats thieves thief liars moron
    morons bloody fools rubbish nonsense pathetic shameless crooks scammers losers dumb clown
    incompetent clowns joker jokers fraud frauds disgusting go_to_hell get_lost shut_up""",
    """nikamma nikamme nikammi nalayak nalaayak bakwas bakwaas faltu ghatiya kamina
    kamine ullu bewakoof badtameez haramkhor harami kutte kutta besharam
    dhokebaaz lootere dimag_mat dimaag_mat""",
    """thirudan* thiruttu thirutu muttaal muttaal* loosu naaye naayinga porukki
    porukkinga pongadaa pongada podaa poda daridram kevalam kevalamaana urupada* uruppada*""",
    # "Baad mein" is "later", "chhor do" is "leave it there", "sale" is a sale, and "sir, mat
    # bhejo" is as polite as it gets.
    """bhaad_mein bhaad_me bhad_mein bhad_me भाड़_में chor choron चोर चोरों saale saaley साले gadhe
    gadha गधे गधा sar_mat_kha sar_mat_khao sar_mat_khaiye सर_मत_खा सर_मत_खाओ""",
)

# "Shaadi mein tha" is why nobody was at home. Only a question about it is something else.
OCCASIONS = Family("marriage married wedding", "shaadi", "kalyaanam")

# A question with one of these may be about the parcel, so it is not "something else".
OUR_BUSINESS = Family(
    """parcel package order orders delivery deliver delivered courier address payment pay paid
    cash cod money refund cancel return driver boy guy agent call phone number charge charges
    price amount home door product item items thing bring send come came coming time timing slot
    pincode tracking status receive received book booking booked message bot you your late""",
    """parcel order delivery saman samaan courier address paisa paise kharcha kab ghar aayega
    aayegi aaoge aaya bhejo bhej laoge number driver daam badal mera_order mujhe_milega milega""",
    """parcel paarsal order aardar delivery telivari address attras mugavari panam kaasu veetla
    anupp* varuv* vaanga eppo koriyar porul""",
)

OUR_PARCEL = Family(
    "parcel package order delivery deliver courier refund cod",
    "parcel order delivery saman courier",
    "parcel order delivery porul",
)
# Nobody asks about these for the sake of a parcel.
OTHER_THINGS = Family(
    """camera cab taxi train bus flight ticket tickets hotel loan insurance joke movie film song
    match cricket ipl football score weather temperature rain gold silver petrol diesel recipe
    news election president minister capital homework exam game games horoscope stock shares
    girlfriend boyfriend shoes laptop iphone sell job jobs vacancy vacancies
    openings hiring resume""",
    """cab train ticket loan shayari chutkula joke film gaana match cricket score mausam barish
    sona sone petrol recipe resipi naukri garmi dhoop khabar chunav dawai pakwaan""",
    """cab train ticket loan kavidhai joke padam paattu match cricket score vaanilai mazhai
    thangam petrol samayal veyil lone resipi velaivaaippu seidhi therdhal jothidam""",
)


# --- a day or a part of the day in an unusual spelling -----------------------------------

_SHORTEST_KEY = 4
_LONG_KEY = 6
# Rain sounds like evening: "mazhai" and "maalai".
# "Person" sounds like "parso".
_RAIN = frozenset(fold("mazhai mazha malai மழை மழையா மழைக்கு person parson பர்சன் பெர்சன் पर्सन").split())


def _time_keys(key: Callable[[str], str]) -> dict[str, str | None]:
    """None marks a key of two different times."""
    keys: dict[str, str | None] = {}
    for word, meaning in spellings_of(TIME_WORDS).items():
        said = key(word)
        keys[said] = meaning if keys.get(said, meaning) == meaning else None
    return keys


_HINDI_TIMES = _time_keys(hindi_key)
_TAMIL_TIMES = _time_keys(tamil_key)


def time_by_sound(word: str, tamil: bool) -> str | None:
    """The day or the part of the day that this unknown word sounds like, or None."""
    if word in _RAIN:
        return None
    ways = [(_HINDI_TIMES, hindi_key(word)), (_TAMIL_TIMES, tamil_key(word))]
    for times, said in reversed(ways) if tamil else ways:
        if len(said) < _SHORTEST_KEY:
            continue
        if times.get(said):
            return times[said]
        if len(said) >= _LONG_KEY:
            near = {
                meaning
                for full, meaning in times.items()
                if len(full) >= _LONG_KEY and full[0] == said[0] and edits(said, full, 1) <= 1
            }
            if len(near) == 1:
                return near.pop()
    return _without_vowels(word)


# "Dophr", "sbh" and "saayndram": what is left must still name the word.
_FEWEST_CONSONANTS = 3
_VOWELS = frozenset("aeiou")
_TIME_SPELLINGS = {
    word: meaning for word, meaning in spellings_of(TIME_WORDS).items() if word.isascii()
}


def _without_vowels(word: str) -> str | None:
    if len(set(word) - _VOWELS) < _FEWEST_CONSONANTS:
        return None
    found = {meaning for full, meaning in _TIME_SPELLINGS.items() if is_shortened(word, full)} | {
        meaning
        for full, meaning in _TAMIL_TIMES.items()
        if is_shortened(tamil_key(word), full) and len(full) >= _LONG_KEY
    }
    return found.pop() if len(found) == 1 else None
