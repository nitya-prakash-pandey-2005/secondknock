"""Makes the pictures of the app in the README, out of the screens that
frontend/e2e/pictures.spec.ts takes in the light and in the dark theme.

    pip install pillow
    python docs/media/source/screens.py <folder of the screens>

`looks.webp` shows both themes on a computer and on phones. The four `screen-*` pictures get the
same shape, a thin line around them and round corners.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

MEDIA = Path(__file__).resolve().parents[1]
THEMES = {
    "light": ("", "#cbd8d0"),
    "dark": ("-dark", "#30483a"),
}  # end of the file name, line
WIDTH, HEIGHT, RADIUS, SHARP = 1000, 750, 22, 4

# The screen, and where the picture begins: left, top, width. The height follows from the shape.
CUTS = {
    "desk": ("busy-desk", 478, 62, 938),
    "receipt": ("receipt-whole", 100, 60, 1130),
    "metrics": ("metrics", 118, 222, 1298),
    "settings": ("settings-admin", 118, 12, 1254),
}

STAGE = (1640, 1000)
WINDOW = (150, 14, 1340)  # left, top, width
PHONE = (390, 828)  # What lies under the chat is left out.
PHONES = {"landing": ("light", 24, 318, 300), "try-booked": ("dark", 1316, 318, 300)}


def rounded(size: tuple[int, int], radius: int, width: int = 0) -> Image.Image:
    """A shape with round corners, or only its edge if it has a width."""
    mask = Image.new("L", (size[0] * SHARP, size[1] * SHARP), 0)
    box = (0, 0, size[0] * SHARP - 1, size[1] * SHARP - 1)
    pen = {"outline": 255, "width": width * SHARP} if width else {"fill": 255}
    ImageDraw.Draw(mask).rounded_rectangle(box, radius * SHARP, **pen)
    return mask.resize(size, Image.Resampling.LANCZOS)


def screen(folder: Path, name: str, size: int, theme: str) -> Image.Image:
    with Image.open(folder / f"w3-{name}-{size}{THEMES[theme][0]}.png") as whole:
        return whole.convert("RGB")


def cut(whole: Image.Image, left: int, top: int, width: int, line: str) -> Image.Image:
    box = (left, top, left + width, top + round(width * HEIGHT / WIDTH))
    part = whole.crop(box).resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    part.paste(Image.new("RGB", part.size, line), (0, 0), rounded(part.size, RADIUS, 2))
    part.putalpha(rounded(part.size, RADIUS))
    return part


def put(stage: Image.Image, picture: Image.Image, at: tuple[int, int], radius: int) -> None:
    """The picture on the stage, with round corners and a soft shadow under it."""
    mask = rounded(picture.size, radius)
    shadow = Image.new("L", stage.size, 0)
    shadow.paste(mask.point(lambda v: v * 0.42), (at[0], at[1] + 16))
    shadow = shadow.filter(ImageFilter.GaussianBlur(20))
    stage.alpha_composite(
        Image.merge("RGBA", [Image.new("L", stage.size, c) for c in (4, 24, 14)] + [shadow])
    )
    top = picture.convert("RGBA")
    top.putalpha(mask)
    stage.alpha_composite(top, at)


def looks(folder: Path) -> Image.Image:
    stage = Image.new("RGBA", STAGE, (0, 0, 0, 0))
    left, top, width = WINDOW
    size = (width, round(width * 900 / 1440))
    light, dark = (
        screen(folder, "busy-desk", 1440, theme)
        .crop((0, 0, 1440, 900))
        .resize(size, Image.Resampling.LANCZOS)
        for theme in ("light", "dark")
    )
    # Light on the left and dark on the right of a slanted line.
    high, low = width * 0.60, width * 0.44
    side = Image.new("L", (size[0] * SHARP, size[1] * SHARP), 0)
    edge = [(high, 0), (width, 0), (width, size[1]), (low, size[1])]
    ImageDraw.Draw(side).polygon([(x * SHARP, y * SHARP) for x, y in edge], fill=255)
    light.paste(dark, (0, 0), side.resize(size, Image.Resampling.LANCZOS))
    put(stage, light, (left, top), 24)
    for name, (theme, x, y, wide) in PHONES.items():
        tall = round(wide * PHONE[1] / PHONE[0])
        inside = screen(folder, name, PHONE[0], theme).crop((0, 0, *PHONE))
        case = Image.new("RGB", (wide + 18, tall + 18), "#05170d")
        inside = inside.resize((wide, tall), Image.Resampling.LANCZOS)
        case.paste(inside, (9, 9), rounded(inside.size, 34))
        put(stage, case, (x - 9, y - 9), 43)
    return stage


if __name__ == "__main__":
    source = Path(sys.argv[1])
    for name, (page, *place) in CUTS.items():
        for theme, (_, line) in THEMES.items():
            out = MEDIA / f"screen-{name}-{theme}.webp"
            cut(screen(source, page, 1440, theme), *place, line).save(out, quality=90, method=6)
            print(out.name, f"{out.stat().st_size / 1e3:.0f} kB")
    out = MEDIA / "looks.webp"
    looks(source).save(out, quality=90, method=6)
    print(out.name, f"{out.stat().st_size / 1e3:.0f} kB")
