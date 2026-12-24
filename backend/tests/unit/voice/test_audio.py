"""The sound of one turn, before we pay for it."""

import io
import wave

import pytest
from speech_support import tone

from secondknock.voice.audio import BadAudio, as_wav, check, is_silence, milliseconds


def test_the_service_gets_a_plain_wav_file() -> None:
    pcm = tone(0.5)
    with wave.open(io.BytesIO(as_wav(pcm))) as file:
        assert (file.getnchannels(), file.getsampwidth(), file.getframerate()) == (1, 2, 16_000)
        assert file.readframes(file.getnframes()) == pcm


@pytest.mark.parametrize("seconds", [0.25, 1, 15])
def test_a_turn_of_a_usual_length_is_fine(seconds: float) -> None:
    check(tone(seconds))
    assert milliseconds(tone(seconds)) == seconds * 1000


@pytest.mark.parametrize("pcm", [b"", tone(0.2), tone(15.01), tone(1) + b"\0"])
def test_nothing_else_is_taken(pcm: bytes) -> None:
    with pytest.raises(BadAudio):
        check(pcm)


def test_silence_is_recognised_without_paying() -> None:
    assert is_silence(bytes(16_000))
    assert is_silence(tone(1, level=0.005))
    assert not is_silence(tone(1, level=0.05))
    # The lowest sample has no positive counterpart.
    assert not is_silence(b"\x00\x80" * 8_000)
