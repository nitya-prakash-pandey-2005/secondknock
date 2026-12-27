"""Makes the files of the mark from the PNG files of render.mjs.

python docs/media/source/logo/finish.py <folder of the PNG files>
"""

import base64
import io
import re
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
MEDIA = HERE.parents[1]
shots = Path(sys.argv[1])


def small(name: str, size: int | None = None, quality: int = 90) -> bytes:
    picture = Image.open(shots / f"{name}.png")
    if picture.mode == "RGBA" and picture.getchannel("A").getextrema()[0] == 255:
        picture = picture.convert("RGB")
    if size:
        picture = picture.resize((size, size), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    picture.save(out, "WEBP", quality=quality, method=6)
    return out.getvalue()


for name in ("logo-3d", "logo-3d-square"):
    (MEDIA / f"{name}.webp").write_bytes(small(name, quality=96))
for name in ("icon", "white", "green"):
    (HERE / f"{name}.webp").write_bytes(small(name, 800 if name != "icon" else None, 92))

# The header of the README: the mark stands upright beside the name, which stays as outlines.
TALL = 54.0
for theme, shot in (("light", "upright-green"), ("dark", "upright-white")):
    header = MEDIA / f"logo-{theme}.svg"
    before = header.read_text("utf8")
    name_shape = re.search(r'<path transform="translate\(63 43\)".*?/>', before, re.S)
    if not name_shape:
        raise SystemExit(f"{header} has no outlines of the name")
    mark = Image.open(shots / f"{shot}.png")
    mark = mark.crop(mark.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox())
    wide = TALL * mark.width / mark.height
    mark = mark.resize((round(wide * 5), round(TALL * 5)), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    mark.save(out, "WEBP", quality=92, method=6)
    data = base64.b64encode(out.getvalue()).decode()
    header.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="4 0 303 64" width="606" height="128" '
        'role="img" aria-label="SecondKnock"><title>SecondKnock</title>'
        f'<image x="{57 - wide:.2f}" y="5" width="{wide:.2f}" height="{TALL:g}" '
        f'href="data:image/webp;base64,{data}"/>{name_shape.group(0)}</svg>\n',
        "utf8",
        newline="\n",
    )
