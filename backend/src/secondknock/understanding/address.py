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
    vadi tola basti peth pettai palayam kunj dham sadan bhavan bhawan niwas nivas illam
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


_HINDI_SIDES = """paas pass pas samne saamne samney saamney piche peeche pichhe peechhe pichey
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
    ("kitta",),
)
# Before the name, in "saamne Durga mandir hai" and "பக்கத்துல சிவன் கோவில் இருக்கு".
_SIDES_FIRST = (*_phrases(_HINDI_SIDES, "- me mein mai में hi ही"), *_phrases(_TAMIL_SIDES))
_LONGEST_MARKER = max(map(len, (*_FRONT_MARKERS, *_BACK_MARKERS)))
# Between the words of one name, in "Paud wali road" and "पानी की टंकी".
_OF = _folded("ka ki ke wala wali wale waali waale of का की के वाला वाली वाले")
_PIN_WORDS = _folded("pin pincode pinkod pinkode zip zipcode postal पिन पिनकोड பின் பின்கோடு")
_PIN_EXTRAS = _folded("code कोड கோடு no number is hai है का ka ye नंबर எண்") | {"was"}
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
_NEVER_A_PLACE = _folded("add put write")
# "Link Road" and "Station Road" are streets. "This road" and "wrong street" are talk.
_BEFORE_A_STREET = word_set(
    "call link gadget offtopic match order cash price good available fine want"
)
_STREETS = _folded("road rd street st lane marg nagar colony gali salai रोड मार्ग नगर कॉलोनी गली")
# "Sunday Market" is a place, not a day.
_MARKETS = word_set("market bazaar bazar mandi")
_MOVED = _folded(
    """shifted moved rehta rehti rehte reside residing staying stay live living village gaon
    रहता रहती रहते गांव குடியிருக்கிறேன் ஊர் kudi"""
)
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

# --- pieces of the message ------------------------------------------------------------

_BREAKS = re.compile(r"[,;\n|।॥:]|[.!?]+(?=\s|$)")
_SHORT_FORMS = _folded("no opp nr st rd dr apt bldg flr ext h sec mr mrs smt ft nagar") | {"h.no"}
_WORD = re.compile(r"\S+")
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
    # Nothing in its piece of the message was ordinary talk.
    alone: bool
    # "56" in "Now I stay at 56, Rose Villa": a house number may end the talk before a street.
    leads: bool = False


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
        if text[match.start()] == "." and (last in _SHORT_FORMS or len(last) == 1):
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


def _find_pincode(text: str, *, address_near: bool) -> _Pincode | None:
    """Return the pincode as typed, even with five digits, so the caller can explain."""
    candidates: list[_Pincode] = []
    refused: list[_Pincode] = []
    for match in _DIGITS.finditer(text):
        before = _words(
            text, max(text.rfind(",", 0, match.start()), match.start() - 40, 0), match.start()
        )[-4:]
        after = _words(text, match.end(), min(len(text), match.end() + 30))[:1]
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
        likely = len(digits) == 6 or (address_near and len(digits) in (5, 7) and not attached)
        if not labelled and not likely:
            continue
        if any(word.key in _NOT_PINCODES for word in before):
            continue
        found = _Pincode(start, match.end(), digits, labelled)
        denied_before = bool(before) and before[-1].key in ("not", "purana", "old")
        denied_after = (
            bool(after)
            and after[0].meaning in _WRONG
            and not set(text[match.end() : after[0].start]) & set(",.;")
        )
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
    if word.key in _HOUSES | _AREAS | _PLACES:
        # "ghar pe" is home. "ghar 14", "ghar number 14" and "Mehta House" are addresses.
        if word.meaning in _ANSWERS_LOCATED:
            named = word.key == "house" and before is not None and before.meaning is None
            return (
                named
                or following[:1].isdigit()
                or (following in _NUMBER_WORDS and _digit_soon(words, i))
            )
        return True
    if following in _MARKETS and (word.meaning or "").endswith("day"):
        return True
    if word.key in _NUMBER_WORDS or (word.key == "h" and following in _NUMBER_WORDS):
        return _digit_soon(words, i)
    if word.key in _NAME_STARTS and following in _AREAS | _MARKETS | {"gate"}:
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
        if word.key in _AREAS | _MARKETS | _NEW_CITIES:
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
        word.key in _PLACES | _AREAS
        or (word.meaning is None and not any(char.isdigit() for char in word.key))
        for word in (before, after)
    ) and any(word.key in _PLACES | _AREAS for word in (*words[i + 1 : i + 3], before))


def _digit_soon(words: list[_Word], i: int) -> bool:
    return any(word.key[:1].isdigit() or _mixed(word.key) for word in words[i + 1 : i + 3])


def _mixed(key: str) -> bool:
    """True for "b17" and "12a", but not for "14" or "2nd"."""
    return any(c.isdigit() for c in key) and not _ORDINAL_OR_NUMBER.fullmatch(key)


def _runs(words: list[_Word]) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for i in range(len(words)):
        if _is_place_word(words, i):
            if runs and runs[-1][1] == i:
                runs[-1] = (runs[-1][0], i + 1)
            else:
                runs.append((i, i + 1))
    return runs


def _is_certain(words: list[_Word]) -> bool:
    keys = {word.key for word in words}
    has_digit = any(any(c.isdigit() for c in key) for key in keys)
    if any(_mixed(key) for key in keys) and len(words) < 8:
        return True
    return bool(keys & _AREAS) or (has_digit and (bool(keys & _HOUSES) or len(words) > 1))


def _line_parts(words: list[_Word], piece: int, *, alone: bool = True) -> list[_Part]:
    runs = _runs(words)
    alone = alone and runs == [(0, len(words))]
    parts = []
    for a, b in runs:
        before = next((w.meaning for w in reversed(words[:a]) if w.meaning not in _JOINING), None)
        after = next((w.meaning for w in words[b:] if w.meaning not in _JOINING), None)
        if before in ("old", "not") or after in _WRONG:
            continue
        certain = _is_certain(words[a:b])
        leads = b == len(words) and a == b - 1 and _is_house_number(words, a)
        parts.append(_Part(words[a].start, words[b - 1].end, piece, certain, alone, leads))
    return parts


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


def _landmark_before(words: list[_Word]) -> tuple[int, int] | None:
    """In "Flat 5 MG Road City Mall | ke paas" find "City Mall"."""
    end = start = len(words)
    while start and _is_in_landmark(words, start - 1):
        start -= 1
    while start < end and words[start].key in _OF:
        start += 1
    if start == end:
        return None
    for i in range(end - 2, start - 1, -1):
        if words[i].key in _AREAS or words[i].key[:1].isdigit():
            return i + 1, end
    # Without a comma or street word, a house number means we cannot see the border.
    return None if _is_certain(words[start:end]) and _mixed(words[start].key) else (start, end)


def _is_in_landmark(words: list[_Word], i: int) -> bool:
    """Next to "ke paas" more words belong to a name: "bade peepal ke ped", "amma unavagam"."""
    word = words[i]
    if _is_place_word(words, i):
        return True
    named = i + 1 < len(words) and words[i + 1].meaning is None
    return named and (word.key in _OF | _NAME_STARTS or word.meaning in _AGES)


def _landmark_after(words: list[_Word]) -> tuple[int, int] | None:
    """In "near | SBI ATM please come" find "SBI ATM"."""
    start = 0
    while start < len(words) and words[start].key in _PIN_EXTRAS | {"the", "a", "my"}:
        start += 1
    end = start
    while end < len(words) and (
        _is_place_word(words, end) or (end > start and _is_in_landmark(words, end))
    ):
        end += 1
    if start == end and end + 1 < len(words) and words[end + 1].key in _PLACES:
        # "Near Dena bank": the name of a place may be a word that we know. A small word is none.
        end += 2 if words[end].meaning not in (None, FILLER) else 0
    if start < end < len(words) and words[end].key == "stop":
        # "near Lake View stop" names a bus stop. Left behind, it would read as STOP.
        end += 1
    return (start, end) if end > start else None


def split_address(text: str, expecting: bool) -> tuple[AddressDraft | None, str]:
    """Return the address and the message without it, so its words cannot be misread."""
    text = digits_in_figures(clean(text))
    shown = _PHONE.sub(lambda match: " " * len(match.group()), text)
    landmarks: list[tuple[int, int]] = []
    markers: list[tuple[int, int]] = []

    def read(shown: str) -> list[_Part]:
        landmarks.clear()
        markers.clear()
        parts: list[_Part] = []
        number = 0
        for start, end in _pieces(shown):
            count = len(landmarks)
            found = _read_piece(_words(shown, start, end), number, landmarks, markers)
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
) -> list[_Part]:
    for i in range(len(words)):
        size = _marker_at(words, i, _BACK_MARKERS)
        found = _landmark_before(words[:i]) if size and i else None
        if found:
            a, b = found
            landmarks.append((words[a].start, words[b - 1].end))
            after = i + size
            following = [word.key for word in words[after : after + 2]]
            if len(following) == 2 and following[0] in _OF and following[1] in _AREAS:
                # "Masjid ke paas wali gali" describes the street and does not name it.
                after += 2
            markers.append((words[i].start, words[after - 1].end))
            return _line_parts(words[:a], number) + _line_parts(words[after:], number)
        size = _marker_at(words, i, _FRONT_MARKERS)
        found = _landmark_after(words[i + size :]) if size else None
        if found:
            a, b = i + size + found[0], i + size + found[1]
            landmarks.append((words[a].start, words[b - 1].end))
            markers.append((words[i].start, words[i + size - 1].end))
            return _line_parts(words[:i], number) + _line_parts(words[b:], number)
        size = _marker_at(words, i, _SIDES_FIRST)
        found = _landmark_after(words[i + size :]) if size else None
        if found and _is_a_place(words[i + size + found[0] : i + size + found[1]]):
            a, b = i + size + found[0], i + size + found[1]
            landmarks.append((words[a].start, words[b - 1].end))
            markers.append((words[i].start, words[i + size - 1].end))
            return _line_parts(words[:i], number) + _line_parts(words[b:], number)
    return _line_parts(words, number)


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
    for order in (range(len(parts)), range(len(parts) - 1, -1, -1)):
        previous = None
        for i in order:
            part = parts[i]
            if (
                i not in kept
                and part.alone
                and previous is not None
                and abs(parts[previous].piece - part.piece) == 1
            ):
                kept.add(i)
            if i in kept:
                previous = i
    return [part for i, part in enumerate(parts) if i in kept]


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
