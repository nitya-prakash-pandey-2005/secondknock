"""Make the audio files of the sentences that are said in a call. Run by hand, and paid.

    python -m secondknock.voice.make_clips          what is missing, and what it would cost
    python -m secondknock.voice.make_clips --yes    make it (needs SARVAM_API_KEY)

    POST https://api.sarvam.ai/text-to-speech     https://docs.sarvam.ai/api-reference-docs/
        text-to-speech/convert, read 24 Dec 2026
    header  api-subscription-key
    json    text, language_code, model=bulbul:v3, speaker, ...
    answer  {"request_id": ..., "audios": ["<base64>"]}

It can be stopped and started again: the list is written after each file, and what is on it is
not paid for twice. The text of each file is on the list, so a changed sentence is a missing one.
Only `every_part` is sent: approved sentences and calendar words, nothing about a customer.

Sarvam allows this output in a product, also when it was made with free credits:
https://docs.sarvam.ai/api/getting-started/commercial-licensing.md, read 24 Dec 2026.
"""

import argparse
import base64
import binascii
import hashlib
import json
import os
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from decimal import Decimal
from pathlib import Path

import httpx

from secondknock.contracts import Language
from secondknock.replies.speech import every_part, voice_of

URL = "https://api.sarvam.ai/text-to-speech"
MODEL = "bulbul:v3"
SPEAKER = "priya"
# https://docs.sarvam.ai/api-reference-docs/getting-started/pricing, read 24 Dec 2026. Without GST.
INR_PER_1000_LETTERS = Decimal("3.00")
FOLDER = Path(__file__).parents[4] / "frontend" / "src" / "voice" / "clips"
VOICES = tuple(dict.fromkeys(voice_of(language) for language in Language))

_CODES = {Language.EN: "en-IN", Language.HI: "hi-IN", Language.TA: "ta-IN"}
# As a bare digit, nobody could understand these two (heard on 25 Dec 2026).
_SPELLED = {("hi", "1"): "एक", ("hi", "3"): "तीन"}
_LIST = "clips.json"
_TRIES = 4
_WAIT_SECONDS = 15
_ANSWER_SECONDS = 60


@dataclass(frozen=True, slots=True)
class Clip:
    language: str
    text: str
    file: str
    model: str
    speaker: str


class ClipError(Exception):
    """The message is for the person at the keyboard."""


def wanted() -> list[Clip]:
    return [_clip(voice, text) for voice in VOICES for text in every_part(voice)]


def made(folder: Path) -> list[Clip]:
    """What is on the list and really there."""
    entries = json.loads((folder / _LIST).read_text(encoding="utf-8"))
    return [clip for clip in (Clip(**entry) for entry in entries) if (folder / clip.file).is_file()]


def price(clips: Sequence[Clip]) -> Decimal:
    letters = sum(len(clip.text) for clip in clips)
    return (letters * INR_PER_1000_LETTERS / 1000).quantize(Decimal("0.01"))


def make(
    folder: Path,
    key: str,
    client: httpx.Client,
    *,
    say: Callable[[str], object] = print,
    wait: Callable[[float], object] = time.sleep,
) -> None:
    clips = wanted()
    done = [clip for clip in made(folder) if clip in clips]
    for number, clip in enumerate(missing := [clip for clip in clips if clip not in done], 1):
        sound = _speak(clip, key, client, wait)
        (folder / clip.file).write_bytes(sound)
        done.append(clip)
        _write_list(folder, done)
        say(f"{number} of {len(missing)}: {clip.language}, {len(sound) // 1000 + 1} kB")
    _write_list(folder, sorted(done, key=clips.index))
    for old in {file.name for file in folder.glob("*.mp3")} - {clip.file for clip in done}:
        (folder / old).unlink()


def _clip(voice: Language, text: str) -> Clip:
    name = hashlib.sha256(f"{MODEL}\n{SPEAKER}\n{voice}\n{text}".encode()).hexdigest()[:16]
    return Clip(voice.value, text, f"{name}.mp3", MODEL, SPEAKER)


def _speak(clip: Clip, key: str, client: httpx.Client, wait: Callable[[float], object]) -> bytes:
    body = {
        "text": _SPELLED.get((clip.language, clip.text), clip.text),
        "language_code": _CODES[Language(clip.language)],
        "model": clip.model,
        "speaker": clip.speaker,
        "output_audio_codec": "mp3",
        "speech_sample_rate": 24_000,
        # Days of the month are written as numbers, and Hindi sentences have English words.
        "enable_preprocessing": True,
    }
    problem = ""
    for attempt in range(_TRIES):
        if attempt:
            wait(_WAIT_SECONDS)
        try:
            answer = client.post(URL, headers={"api-subscription-key": key}, json=body)
        except httpx.TransportError as error:
            problem = type(error).__name__
            continue
        if answer.status_code == 200:
            return _sound(answer)
        problem = f"status {answer.status_code}"
        if answer.status_code != 429 and answer.status_code < 500:
            break
    raise ClipError(f"The speech service did not make a file: {problem}. Run this again later.")


def _sound(answer: httpx.Response) -> bytes:
    try:
        (encoded,) = answer.json()["audios"]
        sound = base64.b64decode(encoded, validate=True)
    except (ValueError, KeyError, TypeError, binascii.Error):
        raise ClipError("The speech service answered in a shape that we do not know.") from None
    is_mp3 = sound[:3] == b"ID3" or (len(sound) > 1 and sound[0] == 0xFF and sound[1] >= 0xE0)
    if not is_mp3:
        raise ClipError("The speech service sent something that is not an MP3 file.")
    return sound


def _write_list(folder: Path, clips: Sequence[Clip]) -> None:
    text = json.dumps([asdict(clip) for clip in clips], ensure_ascii=False, indent=2)
    (folder / _LIST).write_text(text + "\n", encoding="utf-8")


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make the audio files for calls.")
    parser.add_argument("--yes", action="store_true", help="really make them, which costs money")
    parser.add_argument("--folder", type=Path, default=FOLDER)
    options = parser.parse_args(arguments)
    done = made(options.folder)
    missing = [clip for clip in wanted() if clip not in done]
    letters = sum(len(clip.text) for clip in missing)
    print(f"{len(missing)} files are missing: {letters} letters, about Rs {price(missing)}.")
    if not options.yes:
        print("Nothing was made. Add --yes to make them.")
        return 0
    key = os.environ.get("SARVAM_API_KEY", "")
    if not key:
        print("SARVAM_API_KEY is not set.", file=sys.stderr)
        return 1
    try:
        with httpx.Client(timeout=_ANSWER_SECONDS, trust_env=False) as client:
            make(options.folder, key, client)
    except ClipError as error:
        print(error, file=sys.stderr)
        return 1
    print("All files are there.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
