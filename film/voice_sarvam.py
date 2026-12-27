"""The narrator and the customer of the film, spoken by Sarvam. Paid, so it asks first.

    python film/voice_sarvam.py                     what is missing, and what it would cost
    python film/voice_sarvam.py --yes               make it (needs SARVAM_API_KEY)
    python film/voice_sarvam.py --yes --only door1  one line again
    python film/voice_sarvam.py --try a,b,c --yes   the first line by several speakers, to choose

Only the film's own script is sent. A line that is ready and unchanged is not paid for twice.
"""

import argparse
import base64
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
VOICE = HERE / "build" / "voice"
TAKES = VOICE / "takes.json"
URL = "https://api.sarvam.ai/text-to-speech"


def ask(text: str, language: str, speaker: str, model: str, pace: float) -> bytes:
    body = {
        "text": text,
        "language_code": language,
        "speaker": speaker,
        "model": model,
        "pace": pace,
        "speech_sample_rate": 48000,
        "output_audio_codec": "wav",
    }
    request = urllib.request.Request(
        URL,
        json.dumps(body).encode(),
        {"api-subscription-key": os.environ["SARVAM_API_KEY"], "Content-Type": "application/json"},
    )
    try:
        # URL is the fixed https address above.
        # nosemgrep
        with urllib.request.urlopen(request, timeout=90) as answer:
            return base64.b64decode(json.load(answer)["audios"][0])
    except urllib.error.HTTPError as error:
        sys.exit(f"Sarvam said {error.code}: {error.read()[:300].decode(errors='replace')}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--only", default="")
    parser.add_argument("--try", dest="tries", default="")
    parser.add_argument("--speaker", default="sarang_en_narration")
    parser.add_argument("--customer", default="neha")
    parser.add_argument("--model", default="bulbul:v4-flash")
    parser.add_argument("--pace", type=float, default=1.0)
    parser.add_argument("--rupees", type=float, default=2.0, help="for 1,000 letters, without tax")
    args = parser.parse_args()

    VOICE.mkdir(parents=True, exist_ok=True)
    script = json.loads((HERE / "script.json").read_text(encoding="utf-8"))
    lines = [line for scene in script["scenes"] for line in scene["lines"] if "clip" not in line]
    done = json.loads(TAKES.read_text(encoding="utf-8")) if TAKES.exists() else {}
    if args.tries:
        text = " ".join(line.get("tts", line["say"]) for line in lines[:2])
        jobs = [(f"try-{name}", text, "en-IN", name, args.model) for name in args.tries.split(",")]
    else:
        jobs = [
            (
                line["id"],
                line.get("tts", line["say"]),
                line.get("lang", "en-IN"),
                args.customer if line.get("who") == "customer" else args.speaker,
                "bulbul:v3" if line.get("who") == "customer" else args.model,
            )
            for line in lines
            if not args.only or line["id"] in args.only.split(",")
        ]
    marks = {
        job[0]: hashlib.sha256(repr((job[1:], args.pace)).encode()).hexdigest() for job in jobs
    }
    jobs = [job for job in jobs if args.only or done.get(job[0]) != marks[job[0]]]

    letters = sum(len(job[1]) for job in jobs)
    print(
        f"{len(jobs)} lines, {letters} letters, about Rs {letters * args.rupees / 1000 * 1.18:.2f} with tax"
    )
    if not args.yes:
        return
    for name, text, language, speaker, model in jobs:
        (VOICE / f"{name}.wav").write_bytes(ask(text, language, speaker, model, args.pace))
        done[name] = marks[name]
        TAKES.write_text(json.dumps(done, indent=1), encoding="utf-8")
        print(name, speaker)


if __name__ == "__main__":
    main()
