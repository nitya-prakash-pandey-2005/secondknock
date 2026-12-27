"""Times, voice, music, sounds and captions of the film, all from script.json.

    python film/sound.py

Writes build/timing.js for the pictures, build/mix.wav and build/captions.srt. Every note and
every sound is calculated here, so nobody else holds rights to them.
"""

import json
import re
import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np

HERE = Path(__file__).parent
BUILD = HERE / "build"
CLIPS = HERE.parent / "frontend/src/voice/clips"
RATE = 48_000
rng = np.random.default_rng(302)


# --- Times ---------------------------------------------------------------------------------


def load(path: Path, start: float = 0, end: float | None = None) -> np.ndarray:
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-i", str(path)]
    command += ["-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"]
    sound = np.frombuffer(
        subprocess.run(command, capture_output=True, check=True).stdout, np.float32
    )
    return sound[int(start * RATE) : int(end * RATE) if end else None].copy()


def trimmed(sound: np.ndarray, floor: float = 0.012) -> np.ndarray:
    """Without the silence before and after, and with soft edges."""
    loud = np.flatnonzero(np.abs(sound) > floor)
    sound = sound[max(loud[0] - 900, 0) : loud[-1] + 2400].copy()
    edge = min(400, len(sound) // 2)
    sound[:edge] *= np.linspace(0, 1, edge)
    sound[-edge:] *= np.linspace(1, 0, edge)
    return sound


def even(sound: np.ndarray, level: float = 0.115) -> np.ndarray:
    """All voices equally loud, measured where somebody speaks."""
    blocks = sound[: len(sound) // 480 * 480].reshape(-1, 480)
    power = np.sqrt((blocks**2).mean(1))
    return sound * (level / power[power > power.max() * 0.15].mean())


def spoken(line: dict) -> np.ndarray | None:
    if clips := line.get("clip"):
        parts = []
        for name in clips:
            end = line.get("lastTo") if name == clips[-1] and "lastTo" in line else line.get("to")
            parts += [
                trimmed(load(CLIPS / name, line.get("from", 0), end)),
                np.zeros(int(0.07 * RATE), np.float32),
            ]
        return even(np.concatenate(parts))
    file = BUILD / "voice" / f"{line['id']}.wav"
    return even(trimmed(load(file)), 0.115 * line.get("gain", 1)) if file.exists() else None


def timetable(script: dict) -> tuple[list[dict], dict[str, np.ndarray], float]:
    beat, at, scenes, voices = script["beat"], 0.0, [], {}
    for scene in script["scenes"]:
        now, lines = scene["lead"], []
        for line in scene["lines"]:
            sound = spoken(line)
            length = line["draft"] if sound is None else len(sound) / RATE
            if sound is not None:
                voices[line["id"]] = sound
            now += line.get("gap", 0)
            shown = line.get("text", line["say"])
            lines.append(
                {"id": line["id"], "from": now, "to": now + length, "text": shown}
                | {k: line[k] for k in ("who", "sub") if k in line}
            )
            now += length
        # Every cut falls on a beat.
        length = np.ceil((now + scene["tail"]) / beat - 1e-6) * beat
        ends = {l["id"]: (l["from"], l["to"]) for l in lines}
        cues = {name: moment(cue, ends) for name, cue in scene["cues"].items()}
        scenes.append(
            {
                "id": scene["id"],
                "mood": scene["mood"],
                "at": at,
                "length": length,
                "cues": cues,
                "lines": lines,
            }
        )
        at += length
    return scenes, voices, at


def moment(cue: str | float, ends: dict[str, tuple[float, float]]) -> float:
    """0.5, "old2+0.1" after the start of a line, or "old2$-0.1" before its end."""
    if not isinstance(cue, str):
        return cue
    line, end, offset = re.fullmatch(r"(\w+)(\$?)([+-][\d.]+)", cue).groups()
    return ends[line][bool(end)] + float(offset)


# --- Instruments ---------------------------------------------------------------------------


def clock(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * RATE)) / RATE


def hz(note: int) -> float:
    return 440 * 2 ** ((note - 69) / 12)


def band(sound: np.ndarray, low: float, high: float) -> np.ndarray:
    freq = np.fft.rfftfreq(len(sound), 1 / RATE)
    keep = 1 / (1 + (freq / high) ** 6) * (1 - 1 / (1 + (freq / low) ** 6))
    return np.fft.irfft(np.fft.rfft(sound) * keep, len(sound))


def noise(seconds: float, low: float, high: float) -> np.ndarray:
    return band(rng.standard_normal(int(seconds * RATE)), low, high)


def pluck(note: int, seconds: float = 1.6, bright: float = 1.0) -> np.ndarray:
    """A struck string, like a santoor: two strings, slightly apart."""
    t, out = clock(seconds), 0
    for detune in (1, 1.0022):
        for k in range(1, 12):
            f = hz(note) * detune * k * (1 + 0.00018 * k * k)
            if f < 12_000:
                out = (
                    out
                    + np.sin(2 * np.pi * f * t + k)
                    * np.exp(-t * (2.2 + 1.5 * k))
                    * bright ** (k - 1)
                    / k**0.9
                )
    return out * np.minimum(t / 0.002, 1) * 0.3


def bass(note: int, seconds: float) -> np.ndarray:
    t = clock(seconds)
    tone = np.sin(2 * np.pi * hz(note) * t) + 0.35 * np.sin(4 * np.pi * hz(note) * t)
    return (
        np.tanh(1.5 * tone)
        * np.minimum(t / 0.006, 1)
        * np.minimum((seconds - t) / 0.08, 1)
        * np.exp(-t * 0.9)
    )


def pad(notes: list[int], seconds: float, bright: float = 0.55) -> np.ndarray:
    t, out = clock(seconds), 0
    for note in notes:
        for detune in (0.996, 1, 1.005):
            for k in range(1, 7):
                out = out + np.sin(2 * np.pi * hz(note) * detune * k * t + note * k) * bright**k / k
    fade = min(0.7, seconds / 3)
    return out * np.minimum(t / fade, 1) * np.minimum((seconds - t) / fade, 1) / len(notes)


def drum(low: float = 48, high: float = 150, decay: float = 9, seconds: float = 0.6) -> np.ndarray:
    t = clock(seconds)
    phase = 2 * np.pi * (low * t + (high - low) / 28 * (1 - np.exp(-28 * t)))
    return np.sin(phase) * np.exp(-decay * t) + 0.12 * noise(seconds, 900, 5000) * np.exp(-90 * t)


def tabla(pitch: float = 330) -> np.ndarray:
    t = clock(0.45)
    tones = zip((1, 2, 3.01, 4.02), (1, 0.6, 0.35, 0.15), (9, 12, 17, 26), strict=True)
    return sum(
        a * np.sin(2 * np.pi * pitch * k * t) * np.exp(-d * t) for k, a, d in tones
    ) * np.minimum(t / 0.001, 1)


def shaker() -> np.ndarray:
    t = clock(0.09)
    return noise(0.09, 5000, 14_000) * np.exp(-55 * t) * np.minimum(t / 0.004, 1)


def knock(weight: float = 1.0) -> np.ndarray:
    """Knuckles on a wooden door."""
    t = clock(0.5)
    modes = ((96, 1, 17), (173, 0.8, 24), (311, 0.55, 34), (560, 0.35, 52), (1240, 0.18, 95))
    body = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-d * t) for f, a, d in modes)
    return weight * (body + 0.35 * noise(0.5, 500, 4500) * np.exp(-150 * t))


def stamp() -> np.ndarray:
    t = clock(0.5)
    return 1.1 * drum(42, 120, 13, 0.5) + 0.5 * noise(0.5, 200, 2600) * np.exp(-42 * t)


def impact(seconds: float = 2.6) -> np.ndarray:
    t = clock(seconds)
    return drum(32, 96, 2.0, seconds) + 0.25 * noise(seconds, 60, 900) * np.exp(-3.2 * t)


def whoosh(seconds: float = 0.5, high: float = 5200) -> np.ndarray:
    t = clock(seconds)
    return noise(seconds, 300, high) * np.sin(np.pi * t / seconds) ** 3


def pop(pitch: float = 620) -> np.ndarray:
    t = clock(0.14)
    return np.sin(2 * np.pi * (pitch * t + 900 * t * t)) * np.exp(-32 * t)


def bell(note: int = 81, seconds: float = 1.8) -> np.ndarray:
    t = clock(seconds)
    tones = ((1, 1, 2.4), (2.76, 0.5, 4), (5.4, 0.22, 7))
    return sum(a * np.sin(2 * np.pi * hz(note) * k * t) * np.exp(-d * t) for k, a, d in tones)


def ring() -> np.ndarray:
    """One ring of a telephone: two tones, switched twenty times a second."""
    t = clock(1.0)
    tone = np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 480 * t)
    return (
        tone
        * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 20 * t)))
        * np.minimum(t / 0.02, 1)
        * np.minimum((1 - t) / 0.05, 1)
    )


def paper(size: float = 1.0) -> np.ndarray:
    """A card lands on a wooden table: air, then the flat of the paper, then the wood."""
    t = clock(0.4)
    flat = noise(0.4, 700, 6500) * np.exp(-38 * t / size)
    return 0.55 * flat + 0.5 * drum(70, 170, 26, 0.4) * size


def pen(seconds: float) -> np.ndarray:
    """A marker on paper."""
    t = clock(seconds)
    return (
        noise(seconds, 1600, 7500)
        * (0.55 + 0.45 * np.sin(2 * np.pi * 7 * t))
        * np.sin(np.pi * t / seconds) ** 0.5
    )


def buzz() -> np.ndarray:
    """A phone that shakes on wood."""
    t = clock(0.2)
    return np.sign(np.sin(2 * np.pi * 148 * t)) * np.sin(np.pi * t / 0.2) * 0.6 + 0.4 * noise(
        0.2, 120, 900
    )


def switch() -> np.ndarray:
    t = clock(0.08)
    return noise(0.08, 1200, 8000) * np.exp(-110 * t) + 0.6 * np.sin(2 * np.pi * 900 * t) * np.exp(
        -90 * t
    )


def fade_in(seconds: float) -> np.ndarray:
    return clock(seconds) / seconds


def tick() -> np.ndarray:
    return noise(0.04, 2200, 9000) * np.exp(-150 * clock(0.04))


# --- Mix -----------------------------------------------------------------------------------


class Track:
    def __init__(self, seconds: float):
        self.sound = np.zeros((int((seconds + 4) * RATE), 2))

    def add(self, at: float, sound: np.ndarray, gain: float = 1.0, side: float = 0.0) -> None:
        first = int(at * RATE)
        sound = sound[: len(self.sound) - first]
        self.sound[first : first + len(sound), 0] += sound * gain * min(1, 1 - side)
        self.sound[first : first + len(sound), 1] += sound * gain * min(1, 1 + side)

    def room(self, amount: float, seconds: float = 1.7) -> None:
        t = clock(seconds)
        size = 1 << int(np.ceil(np.log2(len(self.sound) + len(t))))
        for side in (0, 1):
            echo = noise(seconds, 220, 6500) * np.exp(-t * 6.9 / seconds) * np.minimum(t / 0.012, 1)
            echo /= np.sqrt((echo**2).sum())
            wet = np.fft.irfft(
                np.fft.rfft(self.sound[:, side], size) * np.fft.rfft(echo, size), size
            )
            self.sound[:, side] += amount * wet[: len(self.sound)]


MINOR = [(38, [62, 65, 69]), (34, [58, 62, 65]), (41, [60, 65, 69]), (36, [60, 64, 67])]
DARK = [(38, [62, 65, 69]), (38, [62, 65, 70]), (34, [58, 62, 65]), (33, [57, 61, 64])]
MAJOR = [(38, [62, 66, 69]), (43, [62, 67, 71]), (35, [62, 66, 71]), (33, [61, 64, 69])]
RIFF = [0, None, 1, 2, None, 1, 3, None]


def music(scenes: list[dict], beat: float, seconds: float) -> tuple[Track, Track]:
    tones, beats = Track(seconds), Track(seconds)
    bar = 4 * beat
    for scene in scenes:
        mood, start, length = scene["mood"], scene["at"], scene["length"]
        chords = (
            MAJOR
            if mood == "bright"
            else DARK
            if mood in ("still", "tense", "low", "cut")
            else MINOR
        )
        for n in range(int(np.ceil(length / bar))):
            at, rest = start + n * bar, min(bar, length - n * bar)
            root, notes = chords[n % 4]
            if mood in ("silent",):
                tones.add(at, pad([50], rest, 0.3), 0.02)
                continue
            tones.add(
                at, pad([root + 12, *notes], rest + 0.3, 0.42 if mood != "bright" else 0.5), 0.055
            )
            count = int(round(rest / beat))
            for b in range(count):
                here = at + b * beat
                if mood == "tense":
                    for half in (0, 1):
                        tones.add(
                            here + half * beat / 2,
                            pluck(root + 12 + (7 if (b + half) % 3 == 2 else 0), 0.5, 0.6),
                            0.16,
                            0.2,
                        )
                    beats.add(here, tick(), 0.35, 0.3 if b % 2 else -0.3)
                elif mood == "low":
                    if b == 0:
                        beats.add(here, drum(36, 90, 4, 1.2), 0.5)
                    tones.add(
                        here, pluck(notes[b % 3] + 12, 1.4, 0.5), 0.07, 0.3 if b % 2 else -0.3
                    )
                elif mood in ("groove", "build", "bright", "hit"):
                    if mood == "hit" and here < start + scene["cues"]["title"] - 0.05:
                        continue
                    power = 0.75 if mood == "groove" else 0.95
                    if b in (0, 2):
                        beats.add(here, drum(), 0.55 * power)
                        tones.add(here, bass(root, beat * 0.9), 0.17 * power)
                    if b == 1 or (b == 3 and mood != "groove"):
                        beats.add(here, tabla(392), 0.12 * power, 0.25)
                    # The knock of the title, as an instrument: twice, at the end of each bar.
                    if b == 3:
                        beats.add(here, knock(), 0.3 * power, -0.2)
                        beats.add(here + beat / 2, knock(), 0.36 * power, -0.2)
                    for half in (0, 1):
                        beats.add(here + half * beat / 2, shaker(), 0.05 * (1 + half), 0.4)
                        step = RIFF[(b * 2 + half) % 8]
                        if step is not None:
                            note = [*notes, notes[0] + 12][step] + 12
                            tones.add(
                                here + half * beat / 2,
                                pluck(note, 1.3, 0.8),
                                0.085 * power,
                                -0.35 if half else 0.35,
                            )
                elif mood == "stabs" and b == 0:
                    beats.add(here, drum(), 0.4)
    return tones, beats


def effects(scenes: list[dict], seconds: float) -> Track:
    out = Track(seconds)
    for scene in scenes:
        at, c = scene["at"], {k: scene["at"] + v for k, v in scene["cues"].items()}
        end = at + scene["length"]
        name = scene["id"]
        for n in range(1, 7):
            if (k := f"k{n}") in c:
                out.add(c[k], knock(), 0.8 if n % 2 else 1.0, 0.12)
        # The camera leaves for the next place on the table.
        if name != "end":
            out.add(end - 0.3, whoosh(0.55, 3200), 0.16)
        if name == "door":
            out.add(at, noise(scene["length"], 60, 420), 0.012)
            out.add(c["slip"], paper(), 0.7)
            out.add(c["stamp"], stamp(), 0.85)
            out.add(c["stamp"], impact(), 0.4)
            out.add(c["ask"], paper(), 0.6)
            out.add(c["ask"], bell(74, 2.4), 0.06)
        if name == "oldway":
            out.add(at + 0.35, paper(1.4), 0.7)
            out.add(c["row"], pen(0.6), 0.16)
            for n in range(2):
                out.add(c["ring1"] + n * 1.25, ring(), 0.035)
            for k in ("s1", "s2", "s3"):
                out.add(c[k], paper(), 0.6)
                out.add(c[k] + 0.16, stamp(), 0.62)
        if name == "hundred":
            for n in range(20):
                out.add(c["wave"] + n * 0.05, tick(), 0.18, (n % 5 - 2) / 5)
            for n in range(12):
                out.add(c["lit"] + n * 0.07, pop(420 + 30 * n), 0.05, (n % 5 - 2) / 5)
            out.add(c["lit"], impact(1.6), 0.35)
            out.add(c["back"], noise(end - c["back"], 90, 700) * fade_in(end - c["back"]), 0.09)
        if name == "second":
            out.add(c["title"], impact(), 0.8)
            out.add(c["title"], paper(1.3), 0.6)
            out.add(c["phone"], noise(0.5, 200, 1600) * np.exp(-7 * clock(0.5)), 0.12)
            for n in range(2):
                out.add(c["note"] + n * 0.24, buzz(), 0.1)
            out.add(c["note"], bell(86), 0.09)
        if name == "chat":
            for n in range(12):
                out.add(c["me"] + n * 0.11, tick(), 0.25, 0.1 * (n % 3 - 1))
            out.add(c["me"] + 1.4, pop(720), 0.2)
            out.add(c["echo"], pop(520), 0.2)
            out.add(c["card"], paper(), 0.6)
            for n in range(4):
                out.add(c["yes"] + n * 0.11, tick(), 0.25)
            out.add(c["yes"] + 0.5, pop(760), 0.2)
            out.add(c["ok"], stamp(), 0.75)
            out.add(c["ok"], bell(86), 0.09)
        if name == "langs":
            for n, k in enumerate(("p1", "p2", "p3", "p4")):
                out.add(c[k], paper(), 0.55, (n - 1.5) / 3)
                out.add(c[k], bell((74, 78, 81, 86)[n], 1.6), 0.05, (n - 1.5) / 3)
        if name == "one":
            for k in ("send", "again"):
                out.add(c[k], whoosh(0.7), 0.13)
            out.add(c["book"], pen(0.5), 0.14)
            out.add(c["lost"], noise(0.6, 900, 7000) * np.exp(-5 * clock(0.6)), 0.12, -0.3)
            out.add(c["twice"], stamp(), 0.7)
            out.add(c["proof"], stamp(), 0.6)
            out.add(c["proof"], bell(86), 0.09)
        if name == "call":
            for n in range(3):
                out.add(c["ring"] + n * 0.3, buzz(), 0.09)
            out.add(c["ring"], ring(), 0.03)
            out.add(c["up"], pop(400), 0.15)
            out.add(c["down"], pop(300), 0.15)
            out.add(c["up"], noise(c["down"] - c["up"], 1800, 5200), 0.004)
        if name == "pincode":
            out.add(at + 0.35, paper(1.3), 0.6)
            out.add(c["bad"], stamp(), 0.75)
            for n in range(6):
                out.add(c["flap"] + n * 0.13, paper(0.5), 0.3, (n - 2.5) / 4)
            out.add(c["ok"], stamp(), 0.6)
            out.add(c["ok"], bell(86), 0.09)
        if name == "rules":
            for k in ("refund", "stop", "mask"):
                out.add(c[k], paper(1.2), 0.65)
                out.add(c[k], impact(1.2), 0.45)
            out.add(c["no"], stamp(), 0.7)
            out.add(c["stop"] + 0.5, stamp(), 0.7)
            out.add(c["tape"], noise(0.35, 1200, 9000) * fade_in(0.35), 0.16)
            out.add(c["tape"] + 0.34, stamp(), 0.45)
        if name == "desk":
            out.add(c["in"], noise(0.6, 200, 1600) * np.exp(-6 * clock(0.6)), 0.12)
            out.add(c["take"], pop(560), 0.2)
            for k in ("agreed", "shows"):
                out.add(c[k], pen(0.55), 0.15)
            out.add(c["shows"] + 0.5, bell(86), 0.08)
        if name == "numbers":
            for k in ("a", "b", "c"):
                out.add(c[k], paper(1.2), 0.6)
                out.add(c[k], impact(1.4), 0.45)
            for n in range(24):
                out.add(c["a"] + n * 0.05, tick(), 0.12, (n % 5 - 2) / 5)
                out.add(c["b"] + n * 0.05, tick(), 0.12, (n % 5 - 2) / 5)
            out.add(c["both"], paper(), 0.5)
            out.add(c["zero"], stamp(), 0.85)
        if name == "crash":
            for n in range(9):
                here = c["cut"] + n * (c["cutEnd"] - c["cut"]) / 9
                out.add(here, switch(), 0.5, (n % 3 - 1) / 2)
                out.add(
                    here, noise(0.3, 90, 3000) * np.exp(-16 * clock(0.3)), 0.16, (n % 3 - 1) / 2
                )
                out.add(here + 0.17, switch(), 0.3, (n % 3 - 1) / 2)
            out.add(c["ok"], stamp(), 0.8)
            out.add(c["ok"], impact(1.6), 0.5)
            out.add(c["ok"], bell(86), 0.09)
        if name == "home":
            out.add(c["open"], noise(1.1, 300, 1400) * np.sin(np.pi * clock(1.1) / 1.1) ** 2, 0.03)
            for n, note in enumerate((74, 78, 81, 86, 90)):
                out.add(c["open"] + 0.35 + n * 0.09, bell(note, 2.4), 0.05, (n - 2) / 4)
        if name == "end":
            out.add(c["k2"], impact(3.0), 0.55)
            for k in ("line", "url"):
                out.add(c[k], paper(), 0.5)
            for n, note in enumerate((62, 66, 69, 74, 78)):
                out.add(end - 3.0 + n * 0.03, pluck(note, 3.4, 0.7), 0.13, (n - 2) / 5)
            out.add(end - 0.72, knock(), 0.8)
            out.add(end - 0.44, knock(), 1.0)
    return out


def smooth(level: np.ndarray, seconds: float) -> np.ndarray:
    size = int(seconds * RATE)
    total = np.cumsum(np.concatenate([np.zeros(size), level, np.zeros(size)]))
    return ((total[size:] - total[:-size]) / size)[size // 2 : size // 2 + len(level)]


def srt_time(at: float) -> str:
    ms = round(at * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def quiet_lines(scenes: list[dict], speech: np.ndarray, rest: np.ndarray) -> list[str]:
    """How far each line stands above everything else, where the ear listens for words."""
    found = []
    for scene in scenes:
        for line in scene["lines"]:
            part = slice(
                int((scene["at"] + line["from"]) * RATE), int((scene["at"] + line["to"]) * RATE)
            )
            voice, other = (
                np.sqrt((band(s[part, 0], 250, 5_000) ** 2).mean()) for s in (speech, rest)
            )
            found.append((20 * np.log10(max(voice, 1e-6) / max(other, 1e-6)), line["id"]))
    return [f"{db:.0f} dB {name}" for db, name in sorted(found)]


def main() -> None:
    script = json.loads((HERE / "script.json").read_text(encoding="utf-8"))
    scenes, voices, seconds = timetable(script)

    speech = Track(seconds)
    for scene in scenes:
        for line in scene["lines"]:
            if (sound := voices.get(line["id"])) is not None:
                speech.add(scene["at"] + line["from"], sound)
    tones, beats = music(scenes, script["beat"], seconds)
    sounds = effects(scenes, seconds)
    tones.room(0.5)
    sounds.room(0.22, 1.2)

    # The music makes room while somebody speaks.
    talking = np.minimum(smooth((np.abs(speech.sound[:, 0]) > 0.01).astype(float), 0.35) * 1.6, 1)[
        :, None
    ]
    mix = (tones.sound * 1.15 + beats.sound * 0.75) * (1 - 0.55 * talking) + sounds.sound * 0.62 * (
        1 - 0.25 * talking
    )
    under = quiet_lines(scenes, speech.sound * 1.25, mix)
    mix = np.tanh((mix + speech.sound * 1.25) * 1.15)
    mix = mix[: int(seconds * RATE)]
    mix *= 0.89 / np.abs(mix).max()
    tail = np.linspace(1, 0, int(0.25 * RATE))[:, None]
    mix[-len(tail) :] *= tail
    with wave.open(str(BUILD / "mix.wav"), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((mix * 32767).astype("<i2").tobytes())

    # How loud the call is, thirty times a second, for the wave on the screen.
    call = next(s for s in scenes if s["id"] == "call")
    first = int(call["at"] * RATE)
    part = np.abs(speech.sound[first : first + int(call["length"] * RATE), 0])
    step = RATE // 60
    loud = part[: len(part) // step * step].reshape(-1, step).max(1)
    timing = {
        "length": seconds,
        "scenes": scenes,
        "wave": [round(float(x), 3) for x in loud / loud.max()],
    }
    (BUILD / "timing.js").write_text(
        f"window.TIMING = {json.dumps(timing, ensure_ascii=False)};\n", encoding="utf-8"
    )

    lines = [
        (s["at"] + l["from"], s["at"] + l["to"], l.get("sub", l["text"]))
        for s in scenes
        for l in s["lines"]
    ]
    text = [
        f"{n}\n{srt_time(a)} --> {srt_time(b + 0.25)}\n{t}\n"
        for n, (a, b, t) in enumerate(lines, 1)
    ]
    (BUILD / "captions.srt").write_text("\n".join(text), encoding="utf-8")
    print(
        f"{seconds:.1f} seconds. The voice above the rest, the closest lines first: {', '.join(under[:8])}"
    )
    for s in scenes:
        print(f"{s['at']:6.1f} {s['length']:5.1f} {s['id']}")


if __name__ == "__main__":
    main()
