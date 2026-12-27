"""Read an Indian postal address out of a chat message, without any outside service.

The message is cut at commas and full stops. Each piece is then sorted into a landmark, a
part of the address, or ordinary talk. What the customer typed is returned unchanged,
apart from hidden characters and Hindi or Tamil digits.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import pairwise, product

from secondknock.contracts import AddressDraft
from secondknock.understanding.spoken import digits_in_figures
from secondknock.understanding.words import (
    FILLER,
    clean,
    fold,
    is_word_char,
    meaning_of,
    split_words,
    without_times,
    word_set,
)

_PHONE = re.compile(r"(?<!\d)(?:\+?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?!\d)")

# --- word lists -----------------------------------------------------------------------


def _folded(text: str) -> frozenset[str]:
    return frozenset(split_words(fold(text)))


# A name in front of these is a street or an area. The address may go on after them.
_AREAS = _folded(
    """road rd street st lane marg nagar colony extension extn layout sector phase apartment
    apartments apts apt society residency enclave vihar puram garden gardens heights towers
    tower complex building bldg villa villas block cross gali galli mohalla chowk bazaar
    bazar bagh ganj pur circle avenue ave estate salai theru park quarters chawl wadi
    vadi tola basti peth hills flats pettai palayam kunj dham sadan bhavan bhawan niwas nivas illam
    illum veedhi theruvu lines highway hwy bypass bhag khand kudiyiruppu agraharam
    रोड सड़क मार्ग नगर कॉलोनी कालोनी सेक्टर अपार्टमेंट सोसायटी सोसाइटी गली मोहल्ला चौक टावर
    ब्लॉक विहार एन्क्लेव बिल्डिंग लेन बाजार फेज टोला बस्ती पेठ कुंज धाम सदन भवन निवास चाल
    वाड़ी बाग गंज पुर पुरम लेआउट क्रॉस टावर्स रेजीडेंसी हाइट्स खंड स्ट्रीट
    தெரு சாலை நகர் காலனி அபார்ட்மெண்ட் அடுக்குமாடி ரோடு பிளாக் சந்து குறுக்குத்தெரு
    வீதி பேட்டை பாளையம் குடியிருப்பு இல்லம் லேஅவுட் அவென்யூ ஸ்ட்ரீட் அக்ரஹாரம்"""
)
# These come before a number.
_HOUSES = _folded(
    """flat house ghar plot door hno dno room shop floor makaan makan kothi quarter wing gate
    villa bungalow building survey khasra ward
    फ्लैट मकान प्लॉट घर कमरा दुकान मंजिल वार्ड कोठी
    வீடு வீட்டு veedu kadhavu கதவு பிளாட் பிளாட்டு மாடி கடை அறை"""
)
_NUMBER_WORDS = _folded("no number num nos nambar नंबर नम्बर न संख्या எண் நம்பர் இலக்கம்")
_LANDMARK_LABELS = _folded("landmark landmrk लैंडमार्क லேண்ட்மார்க் அடையாளம்")


def _phrases(*parts: str) -> Iterator[tuple[str, ...]]:
    """Every combination with one word of each part. "-" stands for no word."""
    for words in product(*(part.split() for part in parts)):
        yield tuple(split_words(fold(" ".join(word for word in words if word != "-"))))


def _phrase_list(text: str) -> Iterator[tuple[str, ...]]:
    for phrase in text.split("|"):
        yield tuple(split_words(fold(phrase)))


_HINDI_SIDES = """paas pass pas samne saamne saame samney saamney piche peeche pichhe peechhe pichey
    bagal bagl baju baaju upar uper oopar niche neeche aage nazdeek najdik nazdik karib kareeb
    opposite पास सामने पीछे बगल बाजू ऊपर नीचे आगे नजदीक करीब"""
_TAMIL_SIDES = """arugil aruge arugila arukil pakkathula pakkathil pakathula pakkathile pakkathla
    pakkam pakkathule ethirla ethiril ethire ethirile ethirula ethir edhirla edhiril edhire
    edhirula edhir pinnadi pinnaadi pinnala pinnaala அருகில் அருகே அருகாமையில் பக்கத்தில்
    பக்கத்துல பக்கத்துலே பக்கம் எதிரில் எதிரே எதிர்ல எதிர்க்க எதிர்புறம் எதிர் பின்னால்
    பின்னால பின்னாடி பின்புறம்"""
_FRONT_MARKERS = (
    *_phrase_list(
        """near|nr|opp|opposite|behind|beside|besides|adjacent to|next to|close to|in front of
        |infront of|nearby|across from|across|above|just behind|right behind|just opposite
        |right opposite|back side of|landmark|landmrk|लैंडमार्क|லேண்ட்மார்க்|அடையாளம்"""
    ),
    *_phrases("near opp opposite behind beside", "to the"),
)
# After the name: "City Mall ke paas". Here "ke" is needed, because "paas" alone is "pass".
_BACK_MARKERS = (
    *_phrases("ke k के", "- thik theek bilkul just ठीक बिल्कुल", _HINDI_SIDES, "- me mein में hi ही"),
    *_phrases("- ku kku", _TAMIL_SIDES),
    *_phrase_list("kitta|kitte|கிட்ட|கிட்டே"),
)
# Before the name, in "saamne Durga mandir hai" and "பக்கத்துல சிவன் கோவில் இருக்கு".
_SIDES_FIRST = (*_phrases(_HINDI_SIDES, "- me mein mai में hi ही"), *_phrases(_TAMIL_SIDES))
# "SBI ATM opposite", at the end of a piece.
_SIDES_LAST = (
    *_phrase_list("opposite|opp|nearby|near|behind|back side|backside|beside"),
    *_phrases("paas pass pas पास", "- me mein में hi ही", "hai h है"),
)
# "After SBI ATM". Only inside an address, because "after school" is a time.
_BEFORE_AND_AFTER = (*_phrase_list("just before|just after|before|after"),)
_LONGEST_MARKER = max(map(len, (*_FRONT_MARKERS, *_BACK_MARKERS)))
# Between the words of one name, in "Paud wali road" and "पानी की टंकी".
_OF = _folded("ka ki ke wala wali wale waali waale of का की के वाला वाली वाले")
# "This is near the bank" and "from here the tank is near": these point and name nothing.
_POINTERS = _folded("ye yeh yehi yahi wahi yahan yahaan se idhu ithu ये यह यही वही यहां यहाँ से இது")
# "Beside Nehru Street there is a school": the street is the address, the school the landmark.
_THERE_IS = _folded("hai h है iruku irukku irukkuthu irukkudhu இருக்கு இருக்குது இருக்கிறது உள்ளது")
_PIN_WORDS = _folded("pin pincode pinkod pinkode zip zipcode postal पिन पिनकोड பின் பின்கோடு")
_PIN_EXTRAS = _folded("code कोड கோடு கோட் no number is hai है का ka ye नंबर எண்") | {"was"}
_PLACES = _folded(
    """mandir temple masjid mosque church gurudwara school college hospital station atm bank
    market metro mall chemist petrol pump thana chauraha kovil dargah hotel theatre
    dhaba dukaan clinic dispensary bakery medical medicals stores pharmacy stand depot tanki
    मंदिर मस्जिद स्कूल कॉलेज अस्पताल स्टेशन बैंक मार्केट दुकान डाकघर टंकी
    கோவில் கோயில் பள்ளி மருத்துவமனை நிலையம் வங்கி மசூதி ஸ்டோர்ஸ் பூங்கா"""
)
# Talk words that also start names, as in "Anna Salai" and "New Colony".
_NAME_STARTS = _folded("anna amma ayya main sir அண்ணா அம்மா ஐயா")
_AGES = word_set("new old")
_NEW_CITIES = _folded("delhi mumbai town दिल्ली मुंबई")
# "Add flat 7" and "put house 12"
_LIVES = _folded(
    """shifted moved rehta rehti rehte reside residing staying stay live living
    रहता रहती रहते குடியிருக்கிறேன்"""
)
_NEVER_A_PLACE = _LIVES | _folded(
    """add put write use instead likh likho likhna likhiye likhlo urgent emergency important
    kku nu nnu kondu maathunga mathunga maatunga maathu mathidunga maathidunga
    க்கு னு கொண்டு மாத்துங்க மாத்துங்கள் மாற்றுங்கள் மாத்தணும்
    matlab yaani मतलब यानी यानि adhavadhu athavathu அதாவது யானி தப்பா எழுதிட்டேன்"""
)
# In a sentence these stand right behind an address: "Andheri East pe bhej do".
_BEHIND_A_PLACE = _folded(
    """pe par per me mein mai m ko la le ku kku nu nnu hai he h is only thanks thank thx
    please pls plz than dhan thaan likh likho likhna likhiye likhlo
    पर पे में को है लिखो लिख ல க்கு னு தான் இல்"""
)
# "Ground floor, 9 Temple Road" has no number in its first part.
_FLOORS = _folded("floor flr manzil manjil mala maala maadi basement portion मंजिल माला மாடி தளம்")
# --- names with a word that means something else in a chat: "Budhwar Peth", "Lower Parel"
_TIMES = word_set(
    "monday tuesday wednesday thursday friday saturday sunday morning afternoon evening night kal"
)
_ALSO_NAMES = word_set(
    "good cash call order parcel available return paid online back correct home offtopic"
)
_TITLES = _folded("bhai bhaiya bhaiyya sir madam ji anna amma ayya mother day time do")
_NAMED_ALONE = _folded("nagar vihar ganj kunj puram pur peth")
# "Kal society me aana" is a wish for tomorrow. "Raat Rani Society" is a name.
_MEETING_POINTS = _folded(
    """society colony building bldg apartment apartments apts apt flats block tower towers
    complex quarters"""
)
_NAMES_AFTER_NAI = _folded("basti sarak sadak bazaar bazar abadi mandi delhi colony gali")
_NAMES_AFTER_KR = _folded("puram market circle nagar")
_BANKS = _folded("yes dena")
# "Bata showroom" is a shoe shop, and "bas depot" is a bus depot. Before any other word "bata"
# is "tell" and "bas" is "enough", as in "bas mandir ke paas".
_NAMES_OF_TWO_WORDS = (
    (
        _folded("bata"),
        _folded(
            """showroom store stores shop shops outlet factory footwear shoe shoes dukaan dukan
            dukkaan kadai शोरूम स्टोर शॉप दुकान आउटलेट ஷோரூம் ஸ்டோர் ஸ்டோர்ஸ் கடை"""
        ),
    ),
    (
        _folded("bas बस"),
        _folded(
            """depot dipo depo stand stend adda adde addey terminal terminus
            डिपो डेपो स्टैंड स्टैण्ड स्टेंड स्टैन्ड अड्डा अड्डे टर्मिनल"""
        ),
    ),
)
_LONGEST_NAME = 4
_PERIODS = _folded("week month year hafte mahine")
_NUMBERS_IN_NAMES = (("24", "hours"), ("24", "hrs"), ("24", "hour"), ("7", "eleven"))
# "Link Road" and "Station Road" are streets. "This road" and "wrong street" are talk.
_BEFORE_A_STREET = word_set(
    "call link gadget offtopic match order cash price good available fine want"
)
_STREETS = _folded("road rd street st lane marg nagar colony gali salai रोड मार्ग नगर कॉलोनी गली")
# "Sunday Market" is a place, not a day.
_MARKETS = word_set("market bazaar bazar mandi")
_MOVED = _LIVES | _folded("village gaon गांव ஊர் kudi")
_NOT_PINCODES = _folded("order awb otp id rs inr tracking invoice ref ticket ऑर्डर ஆர்டர்")
# "is" and "was" stand between a detail and the word that corrects it.
_JOINING = word_set("_ was hai tha address")
_WRONG = word_set("wrong old nahi illa not cancelled")
_HAS_STOPS = word_set("bus tram metro")
_ANSWERS_LOCATED = word_set("home")
_WINGS = _folded("block wing ब्लॉक विंग பிளாக்")
# "I am free at 5, Rose Street" names an hour.
_BEFORE_AN_HOUR = word_set("at by after before around till until from on")
_BEFORE_MONEY = word_set("cash price pay upi discount rs inr")
_LAST_HOUR = 12
_LONGEST_HOUSE_NUMBER = 4
_SHORT_PINCODE = 4

# Built once, because the reader asks for them at every word.
_HOUSES_AREAS_PLACES = _HOUSES | _AREAS | _PLACES
_AREAS_PLACES_FLOORS = _AREAS | _PLACES | _FLOORS
_ENDS_OF_A_NAME = _AREAS | _MARKETS | _PLACES
_ENDS_AFTER_A_TIME = _AREAS | _MARKETS
_AFTER_A_WEEKDAY = _MARKETS | {"peth"}
_AFTER_I = _MEETING_POINTS | {"sector", "phase"}
_AFTER_A_NAME_START = _AREAS | _MARKETS | {"gate"}
_AFTER_OLD_OR_NEW = _AREAS | _MARKETS | _NEW_CITIES
_AFTER_PAREL = _BEHIND_A_PLACE | _AREAS
_INSIDE_A_NAME = _TITLES | _OF
_FLOORS_AND_HOUSES = _FLOORS | _HOUSES
_KNOWN_IN_LANDMARKS = _ALSO_NAMES | _AGES
_TITLES_OF_LANDMARKS = _TITLES | {"more"}
_NOT_IN_LANDMARKS = word_set("order parcel return")

# --- pieces of the message ------------------------------------------------------------

_BREAKS = re.compile(r"[,;\n|।॥:]|[.!?]+(?=\s|$)")
_SHORT_FORMS = _folded("no opp nr st rd dr apt bldg flr ext h sec mr mrs smt ft nagar") | {"h.no"}
_WORD = re.compile(r"\S+")
# "V.O.C." and "வ.உ.சி.": one letter with its vowel sign before each full stop.
_INITIALS = re.compile(
    r"(?:[a-z]|[\u0900-\u097f]{1,2}|[\u0b80-\u0bff]{1,2})(?:\.(?:[a-z]|[\u0900-\u097f]{1,2}|[\u0b80-\u0bff]{1,2}))+"
)
_DIVIDED = re.compile(r"\d+/\d+[a-z]?")
_ORDINAL_OR_NUMBER = re.compile(r"\d+(?:st|nd|rd|th|%)?")


@dataclass(frozen=True, slots=True)
class _Word:
    start: int
    end: int
    key: str
    meaning: str | None

    @property
    def is_number(self) -> bool:
        return self.key.isdigit()


@dataclass(frozen=True, slots=True)
class _Part:
    """Words from the message that may belong to the address."""

    start: int
    end: int
    piece: int
    certain: bool
    # It is the first, or the last, thing in its piece of the message.
    starts: bool
    ends: bool
    # It may belong to the part before it, or after it.
    joins_previous: bool
    joins_next: bool
    # "56" in "Now I stay at 56, Rose Villa": a house number may end the talk before a street.
    leads: bool = False

    @property
    def alone(self) -> bool:
        """Nothing in its piece of the message was ordinary talk."""
        return self.starts and self.ends


def _words(text: str, start: int, end: int) -> list[_Word]:
    words = []
    for match in _WORD.finditer(text, start, end):
        a, b = match.span()
        while a < b and not is_word_char(text[a]):
            a += 1
        while b > a and not is_word_char(text[b - 1]):
            b -= 1
        if a < b:
            shown = fold(text[a:b])
            # "45/2" is a house number, not the number 452.
            key = shown if _DIVIDED.fullmatch(shown) else "".join(split_words(shown))
            words.append(_Word(a, b, key, meaning_of(key)))
    return words


def _pieces(text: str) -> list[tuple[int, int]]:
    """Cut at commas and sentence ends, but not after "H.No." or "landmark:"."""
    pieces = []
    start = 0
    for match in _BREAKS.finditer(text):
        before = fold(text[max(start, match.start() - 20) : match.start()]).split()
        last = before[-1] if before else ""
        is_short = last in _SHORT_FORMS or len(last) == 1 or _INITIALS.fullmatch(last)
        if text[match.start()] == "." and is_short:
            continue
        if text[match.start()] == ":" and last in _LANDMARK_LABELS | _PIN_WORDS | _PIN_EXTRAS:
            continue
        pieces.append((start, match.start()))
        start = match.end()
    pieces.append((start, len(text)))
    return pieces


# --- pincode --------------------------------------------------------------------------

_DIGITS = re.compile(r"(?<![\w/-])(?:\d{6}|\d{3}[ -]\d{3}|\d{2,9})(?![\w/])")


@dataclass(frozen=True, slots=True)
class _Pincode:
    start: int
    end: int
    digits: str
    labelled: bool


def _ends_an_address(text: str, match: re.Match[str], digits: str) -> bool:
    """True for "5600" in "Flat 302, MG Road, 5600": the house has its number already."""
    before, after = text[: match.start()].rstrip(), text[match.end() :]
    is_alone = before.endswith((",", ".", "\n", "-")) and not after.strip(" .,\n")
    return len(digits) == _SHORT_PINCODE and is_alone and any(c.isdigit() for c in before)


def _is_denied(between: str, after: list[_Word]) -> bool:
    """True for the number in "56003 galat hai", and not in "560038 not 56003"."""
    if set(between) & set(",.;"):
        return False
    if after[0].key == "not" and after[1:] and after[1].is_number:
        return False
    instead = [word.key for word in after] in (["ki", "jagah"], ["ke", "badle"])
    return instead or after[0].meaning in _WRONG


def _find_pincode(text: str, *, address_near: bool) -> _Pincode | None:
    """Return the pincode as typed, even with five digits, so the caller can explain."""
    candidates: list[_Pincode] = []
    refused: list[_Pincode] = []
    for match in _DIGITS.finditer(text):
        before = _words(
            text, max(text.rfind(",", 0, match.start()), match.start() - 40, 0), match.start()
        )[-4:]
        after = _words(text, match.end(), min(len(text), match.end() + 30))[:2]
        start = match.start()
        labelled = False
        for word in reversed(before):
            if word.key in _PIN_WORDS:
                start, labelled = word.start, True
                break
            if word.key not in _PIN_EXTRAS:
                break
        digits = re.sub(r"\D", "", match.group())
        attached = bool(before) and before[-1].key in _HOUSES | _NUMBER_WORDS | _AREAS
        likely = len(digits) == 6 or (
            address_near
            and not attached
            and (len(digits) in (5, 7) or _ends_an_address(text, match, digits))
        )
        if not labelled and not likely:
            continue
        if any(word.key in _NOT_PINCODES for word in before):
            continue
        found = _Pincode(start, match.end(), digits, labelled)
        keys_before = [word.key for word in before]
        denied_before = keys_before[-1:] in (["not"], ["purana"], ["old"]) or (
            keys_before[-2:] == ["instead", "of"]
        )
        denied_after = bool(after) and _is_denied(text[match.end() : after[0].start], after)
        (refused if denied_before or denied_after else candidates).append(found)
    best = [c for c in candidates if len(c.digits) == 6] or candidates or refused
    labelled_ones = [c for c in best if c.labelled]
    best = labelled_ones or best
    # Two different pincodes and no hint which one is right: ask instead of guessing.
    return best[-1] if len({c.digits for c in best}) == 1 else None


# --- landmark and first line ----------------------------------------------------------


def _marker_at(words: list[_Word], i: int, markers: tuple[tuple[str, ...], ...]) -> int:
    """Return how many words the landmark marker at `i` has, or 0."""
    for size in range(min(_LONGEST_MARKER, len(words) - i), 0, -1):
        if tuple(word.key for word in words[i : i + size]) in markers:
            return size
    return 0


def _is_place_word(words: list[_Word], i: int) -> bool:
    """True if this word can be part of an address, and is not ordinary talk."""
    word = words[i]
    following = words[i + 1].key if i + 1 < len(words) else ""
    before = words[i - 1] if i else None
    if word.key in _NEVER_A_PLACE:
        return False
    if word.key == "day" and before is not None and before.key == "coffee":
        # "Cafe Coffee Day" is a shop.
        return True
    if word.key in _HOUSES_AREAS_PLACES:
        # "ghar pe" is home. "ghar 14", "ghar number 14" and "Mehta House" are addresses.
        if word.meaning in _ANSWERS_LOCATED:
            named = word.key == "house" and before is not None and before.meaning is None
            return (
                named
                or following[:1].isdigit()
                or (following in _NUMBER_WORDS and _digit_soon(words, i))
            )
        return True
    if following in _AFTER_A_WEEKDAY and (word.meaning or "").endswith("day"):
        return True
    if following in _NAMED_ALONE and word.meaning in _TIMES:
        return True
    if following == "bank" and word.key in _BANKS:
        return True
    if any(word.key in first and following in second for first, second in _NAMES_OF_TWO_WORDS):
        return True
    if word.key == "kr" and following in _NAMES_AFTER_KR:
        return True
    if word.key in _NUMBER_WORDS or (word.key == "h" and following in _NUMBER_WORDS):
        return _digit_soon(words, i)
    if word.key == "main" and following in _AFTER_I:
        # "Main tower 3 me rehta hu": "main" is "I".
        return before is not None and before.key[:1].isdigit()
    if word.key in _NAME_STARTS and following in _AFTER_A_NAME_START:
        return True
    if word.meaning in _AGES and _is_name_of_area(words[i + 1 :]):
        return True
    if word.key in _OF and before is not None:
        return _stands_in_a_name(words, i)
    if following in _STREETS and word.meaning in _BEFORE_A_STREET:
        return True
    if word.key == "stop":
        return before is not None and before.key in _HAS_STOPS
    if word.key == "main":
        return before is not None and before.key[:1].isdigit()
    if following in _WINGS and len(word.key) == 1:
        # "A block"
        return True
    return word.meaning is None


def _is_name_of_area(words: list[_Word]) -> bool:
    """True for the rest of "Old Airport Road", and not of "new address" or "old flat 5"."""
    for word in words[:3]:
        if word.key in _AFTER_OLD_OR_NEW:
            return True
        if word.meaning is not None or word.key in _HOUSES or word.is_number:
            return False
    return False


def _stands_in_a_name(words: list[_Word], i: int) -> bool:
    """True for "wali" in "Paud wali road": a name or a place on both sides."""
    if i + 1 >= len(words):
        return False
    before, after = words[i - 1], words[i + 1]
    return all(
        word.key in _AREAS_PLACES_FLOORS
        or (word.meaning is None and not any(char.isdigit() for char in word.key))
        for word in (before, after)
    ) and any(word.key in _AREAS_PLACES_FLOORS for word in (*words[i + 1 : i + 3], before))


def _digit_soon(words: list[_Word], i: int) -> bool:
    return any(word.key[:1].isdigit() or _mixed(word.key) for word in words[i + 1 : i + 3])


def _mixed(key: str) -> bool:
    """True for "b17" and "12a", but not for "14" or "2nd"."""
    return any(c.isdigit() for c in key) and not _ORDINAL_OR_NUMBER.fullmatch(key)


def _runs(words: list[_Word], *, inside: bool = False) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    i = 0
    while i < len(words):
        goes_on = bool(runs) and runs[-1][1] == i
        size = int(_is_place_word(words, i))
        if not size and (goes_on or (inside and i == 0)):
            size = _name_from(words, i)
        if size and goes_on:
            runs[-1] = (runs[-1][0], i + size)
        elif size:
            runs.append((i, i + size))
        i += size or 1
    return runs


def _name_from(words: list[_Word], i: int) -> int:
    """How many words from `i` make a name like "Good Shepherd Road" or "Kal Bhairav Nagar".

    Only for a place inside an address. Elsewhere "kal" and "good" are ordinary talk.
    """
    first = words[i]
    following = words[i + 1].key if i + 1 < len(words) else ""
    if first.key == "parel":
        # The area in Mumbai, and also a misspelt parcel.
        return int(not following or following in _AFTER_PAREL)
    if first.key == "nai":
        return 2 if following in _NAMES_AFTER_NAI else 0
    is_time = first.meaning in _TIMES
    if not (is_time or first.meaning in _ALSO_NAMES or first.key in _TITLES):
        return 0
    ends = _ENDS_AFTER_A_TIME if is_time else _ENDS_OF_A_NAME
    for j in range(i + 1, min(len(words), i + _LONGEST_NAME)):
        word = words[j]
        if word.key in ends:
            return 0 if is_time and j == i + 1 and word.key in _MEETING_POINTS else j - i + 1
        fits = word.key in _INSIDE_A_NAME or word.meaning is None or word.meaning in _ALSO_NAMES
        if not fits or word.key in _NEVER_A_PLACE:
            return 0
    return 0


def _is_certain(words: list[_Word]) -> bool:
    keys = {word.key for word in words}
    has_digit = any(any(c.isdigit() for c in key) for key in keys)
    if any(_mixed(key) for key in keys) and len(words) < 8:
        return True
    return bool(keys & _AREAS) or (has_digit and (bool(keys & _HOUSES) or len(words) > 1))


def _line_parts(words: list[_Word], piece: int, *, inside: bool = False) -> list[_Part]:
    parts = []
    for a, b in _runs(words, inside=inside):
        before = next((w.meaning for w in reversed(words[:a]) if w.meaning not in _JOINING), None)
        if before in ("old", "not") or _is_corrected(words[b:]):
            continue
        starts, ends = a == 0, b == len(words)
        keys = {word.key for word in words[a:b]}
        parts.append(
            _Part(
                words[a].start,
                words[b - 1].end,
                piece,
                certain=_is_certain(words[a:b]),
                joins_previous=starts and (ends or words[b].key in _BEHIND_A_PLACE),
                joins_next=ends and (starts or not keys.isdisjoint(_FLOORS_AND_HOUSES)),
                starts=starts,
                ends=ends,
                leads=ends and a == b - 1 and _is_house_number(words, a),
            )
        )
    return parts


def _is_corrected(following: list[_Word]) -> bool:
    """True for "12 Hill Road was wrong", and not for "12 Hill Road since last week"."""
    for i, word in enumerate(following):
        if word.meaning not in _JOINING:
            is_period = i + 1 < len(following) and following[i + 1].key in _PERIODS
            return word.meaning in _WRONG and not is_period
    return False


def _is_house_number(words: list[_Word], i: int) -> bool:
    word = words[i]
    if not word.is_number or len(word.key) > _LONGEST_HOUSE_NUMBER:
        return False
    if i == 0:
        return True
    before = words[i - 1]
    is_hour = int(word.key) <= _LAST_HOUR and before.key in _BEFORE_AN_HOUR
    counts_something = before.key in _NOT_PINCODES or before.meaning in _BEFORE_MONEY
    return not (is_hour or counts_something)


def _landmark_before(words: list[_Word], *, inside: bool = False) -> tuple[int, int] | None:
    """In "Flat 5 MG Road City Mall | ke paas" find "City Mall"."""
    end = start = len(words)
    while start and _is_in_landmark(words, start - 1):
        start -= 1
    while start < end and words[start].key in _OF | _POINTERS:
        start += 1
    if start == end:
        return None
    first = start
    while first and _starts_a_landmark(words, first - 1):
        first -= 1
    if first < start and (_is_place_word(words, first - 1) if first else inside):
        return first, end
    for i in range(end - 2, start - 1, -1):
        is_saint = words[i].key == "st" and (i == start or words[i - 1].key in _AREAS)
        if is_saint or (words[i].key, words[i + 1].key) in _NUMBERS_IN_NAMES:
            continue
        if words[i].key in _AREAS or words[i].key[:1].isdigit():
            after = i + 1
            while after < end - 1 and words[after].key in _POINTERS:
                after += 1
            return after, end
    # Without a comma or street word, a house number means we cannot see the border.
    return None if _is_certain(words[start:end]) and _mixed(words[start].key) else (start, end)


def _starts_a_landmark(words: list[_Word], i: int) -> bool:
    """True for "Good" in "Good Shepherd School" and for "Cash" and "and" in "Cash and Carry"."""
    word = words[i]
    following = words[i + 1 : i + 3]
    if not following or word.key == "kal" or word.meaning in _NOT_IN_LANDMARKS:
        return False
    if word.meaning == "and":
        return i > 0 and words[i - 1].meaning in _ALSO_NAMES and following[0].meaning is None
    if word.meaning in _TIMES:
        # "Evening mandir ke paas aana" is a time and a landmark.
        return following[0].key in _MARKETS or (
            len(following) > 1 and all(w.meaning is None for w in following)
        )
    is_known = word.meaning in _KNOWN_IN_LANDMARKS or word.key in _TITLES_OF_LANDMARKS
    return is_known and (following[0].meaning is None or following[0].meaning == "and")


def _is_in_landmark(words: list[_Word], i: int) -> bool:
    """Next to "ke paas" more words belong to a name: "bade peepal ke ped", "amma unavagam"."""
    word = words[i]
    if _is_place_word(words, i):
        return True
    named = i + 1 < len(words) and words[i + 1].meaning is None
    return named and (word.key in _OF | _NAME_STARTS or word.meaning in _AGES)


def _is_a_wrong_pincode(word: _Word) -> bool:
    """ "Near the temple 64012": one digit is missing, and it is no part of the temple."""
    return word.is_number and len(word.key) in (5, 7)


def _landmark_after(words: list[_Word]) -> tuple[int, int] | None:
    """In "near | SBI ATM please come" find "SBI ATM"."""
    start = 0
    while start < len(words) and words[start].key in _PIN_EXTRAS | {"the", "a", "my"}:
        start += 1
    end = start
    while end < len(words) and _starts_a_landmark(words, end):
        end += 1
    while end < len(words) and not (end > start and _is_a_wrong_pincode(words[end])):
        if not (_is_place_word(words, end) or (end > start and _is_in_landmark(words, end))):
            break
        end += 1
    if start == end and end + 1 < len(words) and words[end + 1].key in _PLACES:
        # "Near Dena bank": the name of a place may be a word that we know. A small word is none.
        end += 2 if words[end].meaning not in (None, FILLER) else 0
    if start < end < len(words) and words[end].key == "stop":
        # "near Lake View stop" names a bus stop. Left behind, it would read as STOP.
        end += 1
    return (start, end) if end > start else None


_HOUSE_NUMBER = (
    r"(?<![\w/-])(?!\d+(?:st|nd|rd|th)\b)(?:[a-z][-/]?)?\d{1,4}(?:[-/]?[a-z]{1,2}|[-/]\d{1,3}[a-z]?)?"
    r"(?![\w/-])(?! *(?:am|pm|baje|bje|o'?clock|बजे|மணி)(?!\w))"
)
_WRONG_HOUSE_NUMBER = re.compile(
    rf"(?i)(?:instead of|in place of) +{_HOUSE_NUMBER}(?=.*{_HOUSE_NUMBER})"
    rf"|\bchange +{_HOUSE_NUMBER} +to\b(?= +{_HOUSE_NUMBER})"
    rf"|(?<=\w) +not +(?:{_HOUSE_NUMBER}|\d+(?:st|nd|rd|th) floor\b)"
    rf"|{_HOUSE_NUMBER} +(?:ko|को)(?= +{_HOUSE_NUMBER} +(?:kar|badal|कर|बदल))"
    rf"|{_HOUSE_NUMBER} +(?:ki jagah|ke badle|ke bajay|nahi|nahin|illa|illai|की जगह|के बदले|के बजाय"
    rf"|नहीं|नही|இல்ல|இல்லை|பதிலா|பதிலாக)(?: +(?:hai|है))?(?= +{_HOUSE_NUMBER})"
)
_TWO_NUMBERS = 2


def _without_wrong_house_number(shown: str) -> str:
    """Blank the 46-A in "46-B not 46-A" and in "46-A ki jagah 46-B"."""
    if len(re.findall(r"\d+", shown)) < _TWO_NUMBERS:
        return shown
    return _WRONG_HOUSE_NUMBER.sub(lambda match: " " * len(match[0]), shown)


# "I wrote 560999 by mistake, the right pincode is 560038"
_MISTAKE = r"(?:galti se|galati se|by mistake|mistakenly|गलती से|தவறுதலா|தப்பா|thappa|thavarudhala)"
_TYPED = r"(?:likha|likh diya|likhi|diya|bheja|typed|wrote|gave|लिखा|लिख दिया|दिया)"
_MISTYPED_PINCODE = re.compile(
    rf"(?:pin ?code )?{_MISTAKE} (?:maine )?\d{{6}}(?: {_TYPED})?|\d{{6}} {_MISTAKE}(?: {_TYPED})?",
    re.IGNORECASE,
)
_QUOTES = re.compile('["\u201c\u201d\u201e]')
_PINCODES = re.compile(r"(?<!\d)\d{6}(?!\d)")


def _without_mistyped_pincode(shown: str) -> str:
    """Only if another pincode is left. The text keeps its length."""
    rest = _MISTYPED_PINCODE.sub(lambda match: "," + " " * (len(match.group()) - 1), shown)
    return rest if _PINCODES.search(rest) else shown


# "Lane 6, Model Town its near the petrol pump": the area ends before "its".
_ITS_NEAR = re.compile(
    r" (?=(?:it'?s|it is|which is|that'?s|that is) (?:right |just |very )?"
    r"(?:near|opp|opposite|behind|beside|next to|close to|in front of)\b)",
    re.IGNORECASE,
)
# In "Landmark: near post office" the label already says it.
_LANDMARK_NEAR = re.compile(
    r"\b(landmark *[:-]? *)((?:near|nr)(?: to)?(?: the)? )(?=\w)", re.IGNORECASE
)
# "I am on the road" names no road.
_ON_THE_ROAD = re.compile(
    r"(?:(?<=^)|(?<=[.,;!?\n])|(?<=\bmain)|(?<=\babhi)) *(?:road|raste|highway) "
    r"(?:pe|par|mein|me) (?:hi )?(?:hoon|hun|hu|tha|thi)\b",
    re.IGNORECASE,
)


def _with_clear_places(shown: str) -> str:
    """The text keeps its length."""
    shown = _ITS_NEAR.sub(",", shown)
    shown = _LANDMARK_NEAR.sub(lambda match: match[1] + " " * len(match[2]), shown)
    return _ON_THE_ROAD.sub(lambda match: " " * len(match[0]), shown)


# "no." may be read in one way only. With two ways, "no.no.no." doubles the work with every "no.".
_BARE_HOUSE = re.compile(
    r"(?i)(?:(?:it is|it's|its|number|no|num|n0\.|h\.? ?no|नंबर|नम्बर|நம்பர்|எண்)[ .:#-]*)*"
    r"(?P<house>\d{1,4}(?:[-/ ]?[a-z])?(?:[-/]\d{1,4})?|[a-z][-/ ]?\d{1,4}(?:[-/]\d{1,4})?)"
    r"(?:[ ,]*(?:number|hai|h|he|है|thaan|than|dhaan|தான்|நம்பர்|நம்பர்தான்|sir|ji|जी|please|pls"
    r"|only|bas|बस|okay|ok))*[ .!]*"
)


def bare_house_number(text: str) -> str | None:
    """ "302", "12/A" or "302 hai". Only for the answer to "Which house number?"."""
    found = _BARE_HOUSE.fullmatch(digits_in_figures(clean(text)).strip())
    return found["house"] if found else None


def split_address(text: str, expecting: bool) -> tuple[AddressDraft | None, str]:
    """Return the address and the message without it, so its words cannot be misread."""
    text = digits_in_figures(clean(text))
    shown = _PHONE.sub(lambda match: " " * len(match.group()), text)
    shown = _QUOTES.sub(" ", shown)
    shown = _without_wrong_house_number(shown)
    shown = _with_clear_places(_without_mistyped_pincode(shown))
    landmarks: list[tuple[int, int]] = []
    markers: list[tuple[int, int]] = []

    def read(shown: str) -> list[_Part]:
        landmarks.clear()
        markers.clear()
        parts: list[_Part] = []
        number = 0
        inside = False
        for start, end in _pieces(shown):
            count = len(landmarks)
            words = _words(shown, start, end)
            found = _read_piece(words, number, landmarks, markers, inside=inside)
            inside = inside or any(part.certain or part.leads for part in found)
            parts += found
            # A landmark in the middle does not break the address in two.
            number += bool(found) or len(landmarks) == count
        return parts

    first_look = read(shown)
    near = expecting or bool(landmarks) or any(part.certain for part in first_look)
    pincode = _find_pincode(shown, address_near=near)
    if pincode:
        # A comma keeps the words on both sides of the pincode apart.
        blank = "," + " " * (pincode.end - pincode.start - 1)
        shown = shown[: pincode.start] + blank + shown[pincode.end :]
    parts = _keep_neighbours(read(shown))
    keys = {word.key for part in parts for word in _words(shown, part.start, part.end)}
    has_house = bool(keys & (_HOUSES | _AREAS)) and any(
        key[:1].isdigit() or _mixed(key) for key in keys
    )
    if expecting and not (parts or landmarks):
        landmarks += _bare_landmark(shown)
    if not (expecting or pincode or has_house or landmarks):
        return None, text
    if not (parts or pincode or landmarks):
        return None, text
    if not (expecting or parts or pincode) and not any(
        _is_a_place(_words(shown, start, end)) for start, end in landmarks
    ):
        # "Manager kitta pesanum" and "main doctor ke paas gaya tha"
        return None, text

    def joined(spans: list[tuple[int, int]]) -> str | None:
        return ", ".join(re.sub(r"\s+", " ", shown[a:b]) for a, b in spans) or None

    draft = AddressDraft(
        line1=joined([(part.start, part.end) for part in parts]),
        landmark=joined(landmarks),
        pincode=pincode.digits if pincode else None,
    )
    rest = list(shown)
    for a, b in [*landmarks, *markers, *((part.start, part.end) for part in parts)]:
        rest[a:b] = "," * (b - a)
    return draft, "".join(rest)


def _read_piece(
    words: list[_Word],
    number: int,
    landmarks: list[tuple[int, int]],
    markers: list[tuple[int, int]],
    *,
    inside: bool,
) -> list[_Part]:
    def around(a: int, b: int) -> list[_Part]:
        before = _line_parts(_without_pointers(words[:a]), number, inside=inside)
        return before + _line_parts(words[b:], number, inside=inside or bool(before))

    for i in range(len(words)):
        size = _marker_at(words, i, _BACK_MARKERS)
        found = _landmark_before(words[:i], inside=inside) if size and i else None
        if not found and i and (last := _marker_at(words, i, _SIDES_LAST)) == len(words) - i:
            found = _landmark_before(words[:i], inside=inside)
            is_whole = inside and found == (0, i) and not _is_certain(words[:i])
            if found and not (is_whole or _is_a_place(words[found[0] : found[1]])):
                found = None
            size = last
        if found and words[i - 1].key in _AREAS and (there := _what_is_there(words, i + size)):
            a, b = there
            landmarks.append((words[a].start, words[b - 1].end))
            markers.append((words[i].start, words[i + size - 1].end))
            return _line_parts(_without_pointers(words[:i]), number, inside=inside)
        if found:
            a, b = found
            landmarks.append((words[a].start, words[b - 1].end))
            after = i + size
            following = [word.key for word in words[after : after + 2]]
            if len(following) == 2 and following[0] in _OF and following[1] in _AREAS:
                # "Masjid ke paas wali gali" describes the street and does not name it.
                after += 2
            markers.append((words[i].start, words[after - 1].end))
            return around(a, after)
        size = _marker_at(words, i, _FRONT_MARKERS)
        found = _landmark_after(words[i + size :]) if size else None
        if found:
            a, b = i + size + found[0], i + size + found[1]
            landmarks.append((words[a].start, words[b - 1].end))
            markers.append((words[i].start, words[i + size - 1].end))
            return around(i, b)
        size = _marker_at(words, i, _SIDES_FIRST)
        longer = 0
        if (
            not size
            and (after := _marker_at(words, i, _BEFORE_AND_AFTER))
            and (inside or _is_certain(words[:i]))
        ):
            size, longer = after, 1
        found = _landmark_after(words[i + size :]) if size else None
        if (
            found
            and found[1] - found[0] > longer
            and _is_a_place(words[i + size + found[0] : i + size + found[1]])
        ):
            a, b = i + size + found[0], i + size + found[1]
            landmarks.append((words[a].start, words[b - 1].end))
            markers.append((words[i].start, words[i + size - 1].end))
            return around(i, b)
    return _line_parts(words, number, inside=inside)


def _without_pointers(words: list[_Word]) -> list[_Word]:
    """In "VOC Street, this is near State Bank" the "this is" is no part of the street."""
    end = len(words)
    while end and words[end - 1].key in _POINTERS:
        end -= 1
    return words[:end]


def _what_is_there(words: list[_Word], start: int) -> tuple[int, int] | None:
    """ "Nehru Street pakkathula | ration kadai irukku": find "ration kadai"."""
    end = next((i for i in range(start, len(words)) if words[i].key in _THERE_IS), None)
    if end is None or end == start or words[end + 1 :]:
        return None
    return (start, end) if all(_is_place_word(words, i) for i in range(start, end)) else None


def _is_a_place(words: list[_Word]) -> bool:
    return any(word.key in _PLACES or word.key == "stop" for word in words)


def _bare_landmark(shown: str) -> list[tuple[int, int]]:
    """The answer "Ganesh temple" has no marker, but it names a kind of place."""
    found = []
    for start, end in _pieces(shown):
        words = _words(shown, start, end)
        if _runs(words) == [(0, len(words))] and any(word.key in _PLACES for word in words):
            found.append((words[0].start, words[-1].end))
    return found[:1]


def _keep_neighbours(parts: list[_Part]) -> list[_Part]:
    """Keep "Shanti Bhavan" only when it stands next to a clear part of an address."""
    kept = {i for i, part in enumerate(parts) if part.certain}
    kept |= {
        i
        for i, (part, following) in enumerate(pairwise(parts))
        if part.leads and following.certain and following.piece == part.piece + 1
    }
    for step, order in ((1, range(len(parts))), (-1, range(len(parts) - 1, -1, -1))):
        previous = None
        for i in order:
            part = parts[i]
            if i not in kept and previous is not None and _belong(parts[previous], part, step):
                kept.add(i)
            if i in kept:
                previous = i
    return [part for i, part in enumerate(parts) if i in kept]


def _belong(kept: _Part, part: _Part, step: int) -> bool:
    """True if only a comma stands between the two. `step` is 1 if `part` comes later."""
    if abs(kept.piece - part.piece) != 1:
        return False
    if step == 1:
        return part.alone or (part.joins_previous and kept.ends)
    return part.alone or ((part.joins_next or part.leads) and kept.starts)


def parse_address(text: str, expecting: bool) -> AddressDraft | None:
    """Return the address parts in the message, or None. `expecting`: we asked for one."""
    return split_address(text, expecting)[0]


# --- what may never leave this server --------------------------------------------------

_HARMLESS_NUMBER = re.compile(
    r"(?<!\w)\d{1,2} ?(?:%|percent|din|days?|dino|naal|baar|times?|minutes?|mins?|ghante|hours?"
    r"|दिन|बार|घंटे|நாள்|மணி நேரம்)(?!\w)"
)
_SPOKEN_DIGITS = _folded(
    """zero one two three four five six seven eight nine shunya ek teen char chaar paanch panch
    chhe saat aath nau double triple शून्य एक दो तीन चार पांच छह सात आठ नौ
    ஒன்று இரண்டு மூன்று நான்கு ஐந்து ஆறு ஏழு எட்டு ஒன்பது"""
)
_CITIES = _folded(
    """mumbai delhi bengaluru bangalore chennai hyderabad kolkata pune lucknow kanpur jaipur
    ahmedabad surat noida gurgaon gurugram patna bhopal indore nagpur coimbatore madurai
    मुंबई दिल्ली लखनऊ पटना कानपुर சென்னை மதுரை கோயம்புத்தூர்"""
)
_ALWAYS_LOCAL = (
    (_AREAS | _HOUSES | _PLACES | _LANDMARK_LABELS | _PIN_WORDS | _MOVED | _CITIES)
    - _folded("ghar घर வீடு hotel mall")
)  # fmt: skip
_IN = _folded("in at from near me mein mai pe par में पर पे")
_BEFORE_PLACE = _folded("in at from near")


def must_stay_local(text: str, expecting: bool) -> bool:
    """True if the text may hold an address, so it must never reach an outside service."""
    if expecting or parse_address(text, expecting=False) is not None:
        return True
    folded = _HARMLESS_NUMBER.sub(" ", without_times(fold(text)))
    if any(char.isdigit() for char in folded):
        return True
    words = split_words(folded)
    if not _ALWAYS_LOCAL.isdisjoint(words):
        return True
    if sum(word in _SPOKEN_DIGITS for word in words) >= 4:
        return True
    markers = (*_FRONT_MARKERS, *_BACK_MARKERS)
    if any(tuple(words[i : i + n]) in markers for i in range(len(words)) for n in (1, 2, 3)):
        return True
    return any(_names_a_place(words, i) for i in range(len(words)))


def _names_a_place(words: list[str], i: int) -> bool:
    """True for an unknown word in the position of a place, as in "main X mein hoon"."""
    word = words[i]
    if len(word) < 4 or meaning_of(word) is not None:
        return False
    before = words[i - 1] if i else ""
    after = words[i + 1] if i + 1 < len(words) else ""
    if before in _BEFORE_PLACE or (after in _IN and after not in _BEFORE_PLACE):
        return True
    return word.endswith(("ில்", "ிலே", "ுல"))
