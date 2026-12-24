"""The sound of one turn: 16-bit samples, 16,000 a second, one channel, lowest byte first.

The page sends the bare samples. We put the WAV header on ourselves, so nothing else that a
file could carry (names, places, a second channel) ever goes to the speech service.
It only lives in memory while it is recognised. Nothing here writes or logs it.
"""

import io
import sys
import wave
from array import array

RATE = 16_000
_BYTES_PER_SECOND = RATE * 2
LONGEST_SECONDS = 15
LONGEST_BYTES = LONGEST_SECONDS * _BYTES_PER_SECOND
# A "yes" takes about a third of a second.
SHORTEST_BYTES = _BYTES_PER_SECOND // 4
# About 1% of full scale. The page never sends anything so quiet, so we do not pay for it.
_QUIETEST_PEAK = 330


class BadAudio(ValueError):
    """Not the sound of one turn. The text says nothing about what it was."""


def milliseconds(pcm: bytes) -> int:
    return len(pcm) * 1000 // _BYTES_PER_SECOND


def check(pcm: bytes) -> None:
    """Raises BadAudio."""
    if len(pcm) % 2 or not SHORTEST_BYTES <= len(pcm) <= LONGEST_BYTES:
        raise BadAudio


def is_silence(pcm: bytes) -> bool:
    samples = array("h", pcm)
    if sys.byteorder == "big":
        samples.byteswap()
    return max(max(samples), -min(samples)) < _QUIETEST_PEAK


def as_wav(pcm: bytes) -> bytes:
    file = io.BytesIO()
    with wave.open(file, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(pcm)
    return file.getvalue()
