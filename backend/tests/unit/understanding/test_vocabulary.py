from secondknock.understanding import vocabulary
from secondknock.understanding.words import fold


def test_no_spelling_has_two_meanings() -> None:
    """A word listed twice would silently use whichever line comes first."""
    seen: dict[str, str] = {}
    twice = []
    for source in (vocabulary.ENGLISH, vocabulary.HINDI, vocabulary.TAMIL):
        for line in source.strip().splitlines():
            meaning, _, spellings = line.partition(":")
            for word in fold(spellings).split():
                if seen.setdefault(word, meaning) != meaning:
                    twice.append((word, seen[word], meaning))
    assert twice == []
