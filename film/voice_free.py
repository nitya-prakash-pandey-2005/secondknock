"""The voices of the film, free and on your own computer, with the open model Kokoro (Apache 2.0).

    pip install kokoro-onnx soundfile
    python film/voice_free.py <folder with kokoro-v1.0.onnx and voices-v1.0.bin> [--narrator af_heart]

The two files are on https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1
Hindi words in the narration are written in their own script, and are then spoken as Hindi.
"""

import argparse
import json
import re
from pathlib import Path

import numpy as np
import soundfile
from kokoro_onnx import Kokoro
from kokoro_onnx.tokenizer import Tokenizer

HERE = Path(__file__).resolve().parent
CUSTOMER = "hf_alpha"
HINDI = re.compile(r"([\u0900-\u097F][\u0900-\u097F\s।,?!]*)")


def phonemes(tokenizer: Tokenizer, text: str) -> str:
    pieces = [piece.strip() for piece in HINDI.split(text) if piece.strip()]
    return " ".join(
        tokenizer.phonemize(piece.replace("।", "."), "hi" if HINDI.match(piece) else "en-us")
        for piece in pieces
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("--narrator", default="af_heart")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--only", help="ids of lines, with commas between them")
    parser.add_argument("--to", type=Path, default=HERE / "build" / "voice")
    options = parser.parse_args()
    options.to.mkdir(parents=True, exist_ok=True)
    kokoro = Kokoro(str(options.model / "kokoro-v1.0.onnx"), str(options.model / "voices-v1.0.bin"))
    tokenizer = Tokenizer()
    script = json.loads((HERE / "script.json").read_text(encoding="utf-8"))
    for line in (line for scene in script["scenes"] for line in scene["lines"]):
        if "clip" in line or (options.only and line["id"] not in options.only.split(",")):
            continue
        spoken = phonemes(tokenizer, line.get("tts") or line["say"])
        voice = CUSTOMER if line.get("who") == "customer" else options.narrator
        sound, rate = kokoro.create(spoken, voice=voice, speed=options.speed, is_phonemes=True)
        soundfile.write(options.to / f"{line['id']}.wav", np.asarray(sound), rate)
        print(f"{line['id']:8} {voice:10} {len(sound) / rate:5.2f} s  {spoken}")


if __name__ == "__main__":
    main()
