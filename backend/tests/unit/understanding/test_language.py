import pytest

from secondknock.contracts import Language
from secondknock.understanding.language import detect_language


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("Please come tomorrow evening", Language.EN),
        ("Sorry sir, it is 400021", Language.EN),
        ("Yes, that is correct", Language.EN),
        ("sounds good", Language.EN),
        ("5 pm is fine", Language.EN),
        ("kal shaam ko bhej do", Language.HINGLISH),
        ("Sorry, 400021 hai", Language.HINGLISH),
        ("evening mein aana please", Language.HINGLISH),
        ("haan", Language.HINGLISH),
        ("कल शाम को", Language.HI),
        ("कल delivery कर दो please", Language.HI),
        ("நாளை மாலை வாருங்கள்", Language.TA),
        ("முகவரி தவறு. 12A, Lake View Road", Language.TA),
        ("naalaikku kaalaila vaanga", Language.TA),
        ("parcel venum", Language.TA),
    ],
)
def test_language_and_script(text: str, language: Language) -> None:
    assert detect_language(text) is language


@pytest.mark.parametrize("text", ["STOP", "ok", "OK 👍", "400021", "", "???", "yes", "cancel"])
def test_text_that_says_nothing_about_language(text: str) -> None:
    assert detect_language(text) is None
