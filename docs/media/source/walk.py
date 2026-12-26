"""Makes the two moving pictures of the README from the recordings of frontend/e2e/walk.spec.ts.

    pip install pillow fonttools brotli
    python docs/media/source/walk.py <folder of the recordings>

Nothing in the recordings is changed. Pauses longer than PAUSE seconds are cut, because waiting for
a server is not interesting to look at.
"""

import json
import re
import sys
from io import BytesIO
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageColor, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
FONT = ROOT / "film" / "fonts" / "hanken-grotesk-latin-wght-normal.woff2"
INK, WHITE, SOFT, AMBER, LINE = "#00160a", "#ffffff", "#7e9a88", "#ffb224", "#183b29"
PAUSE, SHORTEST, LAST = 1.3, 0.08, 2.6
# The status colours of the app. They are small, and counting loses them.
KEEP = [
    *("bg", "surface", "surface-2", "ink", "frame", "accent-soft"),
    *("good", "good-strong", "good-soft", "good-line"),  # booked
    *("watch", "watch-soft", "watch-line"),  # waits
    *("alert", "alert-soft"),  # needs a person
]
SHARP = 3  # drawn larger and made smaller again, for smooth edges

CUSTOMER = [
    ("Nobody was home.", "One message goes out, in the customer's language."),
    ("They answer as they talk.", "“Send it tomorrow morning”, in Hinglish."),
    (
        "It checks, and waits for a yes.",
        "Tomorrow is a Sunday without deliveries, so it offers Monday.",
    ),
    ("One yes, one booking.", "And the courier's record shows it."),
]
DESK = [
    "The desk: every failed delivery, and what became of it",
    "One click: the whole conversation beside the courier's record",
    "The receipt: whose words, which yes, what the courier confirmed",
    "Not sure? A person takes over, and acts with the same proof",
]


def kept_colours() -> list[str]:
    """The values of KEEP in the light theme, which comes first in the file."""
    tokens = (ROOT / "frontend" / "src" / "styles" / "tokens.css").read_text("utf-8")
    return [re.search(rf"--{name}: (#[0-9a-f]{{6}});", tokens)[1] for name in KEEP]


def font(size: float, weight: int) -> ImageFont.FreeTypeFont:
    file = BytesIO()
    static = instancer.instantiateVariableFont(TTFont(FONT), {"wght": weight})
    static.flavor = None  # Pillow reads plain fonts, not WOFF2
    static.save(file)
    file.seek(0)
    return ImageFont.truetype(file, round(size * SHARP))


def moments(folder: Path) -> list[tuple[Path, int, float]]:
    """Each picture with its step and how long to show it, in seconds."""
    frames = json.loads((folder / "frames.json").read_text("utf-8"))
    kept: list[tuple[Path, int, float]] = []
    for frame, after in zip(frames, [*frames[1:], None], strict=True):
        lasts = min(after["at"] - frame["at"], PAUSE) if after else LAST
        if kept and kept[-1][2] < SHORTEST and kept[-1][1] == frame["step"]:
            lasts += kept.pop()[2]
        kept.append((folder / frame["file"], frame["step"], lasts))
    return kept


def rounded(size: tuple[int, int], radius: int) -> Image.Image:
    mask = Image.new("L", (size[0] * SHARP, size[1] * SHARP), 0)
    box = (0, 0, size[0] * SHARP - 1, size[1] * SHARP - 1)
    ImageDraw.Draw(mask).rounded_rectangle(box, radius * SHARP, fill=255)
    return mask.resize(size, Image.Resampling.LANCZOS)


def wrapped(draw: ImageDraw.ImageDraw, text: str, face: ImageFont.FreeTypeFont, width: int) -> str:
    lines = [""]
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        if draw.textlength(longer, font=face) <= width * SHARP:
            lines[-1] = longer
        else:
            lines.append(word)
    return "\n".join(lines)


def customer_stage(step: int, faces: tuple[ImageFont.FreeTypeFont, ...]) -> Image.Image:
    big, small = faces
    stage = Image.new("RGB", (860 * SHARP, 680 * SHARP), INK)
    draw = ImageDraw.Draw(stage)
    y = 104
    for number, (title, text) in enumerate(CUSTOMER):
        now = number == step
        colour = WHITE if now else SOFT if number < step else "#4d6b59"
        draw.rounded_rectangle(
            [v * SHARP for v in (48, y + 4, 53, y + 96)],
            3 * SHARP,
            fill=AMBER if now else LINE,
        )
        draw.text((76 * SHARP, y * SHARP), title, font=big, fill=colour)
        body = wrapped(draw, text, small, 350)
        place = (76 * SHARP, (y + 42) * SHARP)
        draw.multiline_text(place, body, font=small, fill=colour, spacing=5 * SHARP)
        y += 124
    draw.rounded_rectangle([v * SHARP for v in (487, 18, 813, 662)], 40 * SHARP, fill="#020d06")
    draw.rounded_rectangle(
        [v * SHARP for v in (487, 18, 813, 662)],
        40 * SHARP,
        outline="#2f543f",
        width=2 * SHARP,
    )
    return stage.resize((860, 680), Image.Resampling.LANCZOS)


def desk_stage(step: int, faces: tuple[ImageFont.FreeTypeFont, ...]) -> Image.Image:
    stage = Image.new("RGB", (860 * SHARP, 590 * SHARP), INK)
    draw = ImageDraw.Draw(stage)
    draw.text((28 * SHARP, 19 * SHARP), DESK[step], font=faces[0], fill=WHITE)
    for number in range(len(DESK)):
        x = 760 + number * 20
        colour = AMBER if number == step else LINE
        draw.ellipse([v * SHARP for v in (x, 29, x + 9, 38)], fill=colour)
    return stage.resize((860, 590), Image.Resampling.LANCZOS)


def colours_of(pictures: list[Image.Image]) -> Image.Image:
    """The colours of one step, from a few of its pictures. A GIF has room for 256 at a time."""
    few = [pictures[round(n * (len(pictures) - 1) / 5)] for n in range(6)]
    sheet = Image.new("RGB", (few[0].width, few[0].height * len(few)))
    for number, picture in enumerate(few):
        sheet.paste(picture, (0, number * picture.height))
    # A small label must keep its colour, so rare colours count for more than their size.
    seen = sheet.getcolors(sheet.width * sheet.height) or []
    dots = [colour for count, colour in seen for _ in range(max(1, round(count**0.4)))]
    swatch = Image.new("RGB", (512, len(dots) // 512 + 1), INK)
    swatch.putdata(dots)
    found = swatch.quantize(256 - len(KEEP), Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    table = (found.getpalette() or [])[: 3 * (256 - len(KEEP))]
    kept = [part for colour in kept_colours() for part in ImageColor.getrgb(colour)]
    found.putpalette([*table, *kept])
    return found


def make(
    folder: Path,
    out: Path,
    stage,
    faces,
    size: tuple[int, int],
    at: tuple[int, int],
    radius: int,
) -> None:
    mask, stages = rounded(size, radius), {}
    pictures, steps, times = [], [], []
    for file, step, lasts in moments(folder):
        if step not in stages:
            stages[step] = stage(step, faces)
        with Image.open(file) as screen:
            picture = stages[step].copy()
            picture.paste(screen.convert("RGB").resize(size, Image.Resampling.LANCZOS), at, mask)
        if pictures and picture.tobytes() == pictures[-1].tobytes():
            times[-1] += lasts
            continue
        pictures.append(picture)
        steps.append(step)
        times.append(lasts)
    colours = {
        step: colours_of([p for p, n in zip(pictures, steps, strict=True) if n == step])
        for step in stages
    }
    flat = [
        picture.quantize(palette=colours[step], dither=Image.Dither.NONE)
        for picture, step in zip(pictures, steps, strict=True)
    ]
    ends = [round(sum(times[: n + 1]) * 100) * 10 for n in range(len(times))]
    lengths = [max(20, end - start) for start, end in zip([0, *ends], ends, strict=False)]
    flat[0].save(
        out,
        save_all=True,
        append_images=flat[1:],
        duration=lengths,
        loop=0,
        optimize=False,
    )
    print(
        out.name,
        len(flat),
        "pictures",
        f"{sum(lengths) / 1000:.1f} s",
        f"{out.stat().st_size / 1e6:.2f} MB",
    )


if __name__ == "__main__":
    source, media = Path(sys.argv[1]), ROOT / "docs" / "media"
    big, small, line = font(26, 750), font(18, 500), font(20, 650)
    films = {
        "customer": (customer_stage, (big, small), (306, 629), (497, 25), 32),
        "desk": (desk_stage, (line,), (836, 512), (12, 66), 12),
    }
    for name, options in films.items():
        # A recording that broke off has no list of its pictures. The film we have stays.
        if (source / name / "frames.json").exists():
            make(source / name, media / f"{name}.gif", *options)
        else:
            print(name, "was not recorded")
