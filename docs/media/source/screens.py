"""Cuts the four pictures of the README out of the screens that frontend/e2e/pictures.spec.ts makes.

    pip install pillow
    python docs/media/source/screens.py <folder of the screens>

All four get the same shape, a thin line around them and round corners.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

MEDIA = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT, RADIUS, SHARP = 1000, 750, 22, 4
LINE = "#cbd5e6"

# The screen, and where the picture begins: left, top, width. The height follows from the shape.
CUTS = {
    "desk": ("busy-desk", 622, 60, 800),
    "receipt": ("receipt-whole", 258, 106, 981),
    "metrics": ("metrics", 261, 217, 1172),
    "settings": ("settings-admin", 261, 100, 1172),
}


def cut(screen: Path, left: int, top: int, width: int) -> Image.Image:
    box = (left, top, left + width, top + round(width * HEIGHT / WIDTH))
    with Image.open(screen) as whole:
        part = whole.convert("RGB").crop(box)
    part = part.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    big = (WIDTH * SHARP, HEIGHT * SHARP)
    edge = (SHARP, SHARP, big[0] - 1 - SHARP, big[1] - 1 - SHARP)
    shape, line = Image.new("L", big, 0), Image.new("L", big, 0)
    ImageDraw.Draw(shape).rounded_rectangle(edge, RADIUS * SHARP, fill=255)
    ImageDraw.Draw(line).rounded_rectangle(edge, RADIUS * SHARP, outline=255, width=2 * SHARP)
    small = [mask.resize(part.size, Image.Resampling.LANCZOS) for mask in (shape, line)]
    part.paste(Image.new("RGB", part.size, LINE), (0, 0), small[1])
    part.putalpha(small[0])
    return part


if __name__ == "__main__":
    for name, (screen, *place) in CUTS.items():
        out = MEDIA / f"screen-{name}.png"
        picture = cut(Path(sys.argv[1]) / f"w3-{screen}-1440.png", *place)
        picture.save(out, optimize=True)
        print(out.name, picture.size, f"{out.stat().st_size / 1e3:.0f} kB")
