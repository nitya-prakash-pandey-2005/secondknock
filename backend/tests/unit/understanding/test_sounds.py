"""One word, many spellings: the key must be the same, and two different words must keep apart."""

import pytest

from secondknock.understanding.sounds import hindi_key, is_shortened, tamil_key


@pytest.mark.parametrize(
    "spellings",
    [
        "theek thik teek thikk ठीक",
        "bhej bhejj भेज",
        "chahiye chahie chaahiye चाहिए",
        "achha accha acha achchha अच्छा",
        "rahunga rehunga रहूंगा",
        "karna करना",
        "subah subha सुबह",
        "nahi nahin nahii नहीं",
    ],
)
def test_the_spellings_of_a_hindi_word_share_a_key(spellings: str) -> None:
    assert len({hindi_key(word) for word in spellings.split()}) == 1


@pytest.mark.parametrize(
    "spellings",
    [
        "anuppunga anupunga anupungga அனுப்புங்க",
        "nandri nanri நன்றி",
        "vendaam vendam வேண்டாம்",
        "kudunga gudunga குடுங்க",
        "azhaikkavum alaikavum அழைக்கவும்",
        "saayangaalam sayangalam சாயங்காலம்",
    ],
)
def test_the_spellings_of_a_tamil_word_share_a_key(spellings: str) -> None:
    assert len({tamil_key(word) for word in spellings.split()}) == 1


@pytest.mark.parametrize("pair", ["ya yeh", "kal kaala", "do de", "ghar gaya", "haan nahi"])
def test_different_hindi_words_keep_apart(pair: str) -> None:
    first, second = pair.split()
    assert hindi_key(first) != hindi_key(second)


@pytest.mark.parametrize(
    ("typed", "word", "same"),
    [
        ("krdo", "kardo", True),
        ("thk", "tik", False),
        ("tk", "tik", True),
        ("kardo", "krdo", False),
        ("mt", "mat", True),
        ("k", "ko", False),
        ("krdu", "kardo", False),
    ],
)
def test_vowels_that_were_left_out(typed: str, word: str, same: bool) -> None:
    assert is_shortened(typed, word) is same
