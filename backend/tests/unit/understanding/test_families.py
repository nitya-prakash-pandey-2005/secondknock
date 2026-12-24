"""Groups of words that point to one wish, and times that are written as they sound."""

import pytest

from secondknock.understanding.families import CANCEL, CHEAPER, HUMAN, MONEY, Family, time_by_sound


def test_a_family_knows_other_spellings_and_scripts() -> None:
    assert HUMAN.is_in(["मैनेजर", "से", "बात"])
    assert HUMAN.is_in(["மேனேஜர்", "கிட்ட"])
    assert MONEY.is_in(["डिलीवरी", "चार्ज"])
    assert CHEAPER.is_in(["konjam", "kuraichu", "kudunga"])


def test_words_with_an_underscore_must_follow_each_other() -> None:
    assert CANCEL.is_in(["ab", "wapas", "le", "jao"])
    assert not CANCEL.is_in(["wapas", "aa", "gaya", "hu"])


def test_a_star_stands_for_any_ending() -> None:
    family = Family(tamil="korai*")
    assert "koraichu" in family
    assert "kora" not in family


@pytest.mark.parametrize(
    ("word", "tamil", "meaning"),
    [
        ("dophr", False, "afternoon"),
        ("saayndram", True, "evening"),
        ("மழை", True, None),
        ("mazhai", True, None),
        ("ramesh", False, None),
        ("naala", True, None),
    ],
)
def test_a_time_by_its_sound(word: str, tamil: bool, meaning: str | None) -> None:
    assert time_by_sound(word, tamil) == meaning
