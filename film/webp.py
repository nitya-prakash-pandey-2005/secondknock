"""Raw pictures from ffmpeg in, one moving WebP out: python film/webp.py <width> <height> <fps> <quality> <out.webp>

Every picture is written whole. The WebP encoder of ffmpeg keeps old squares where little changes, and
a soft wall then shows blocks.
"""

import sys

from PIL import Image

width, height, fps, quality = map(int, sys.argv[1:5])
frames = []
while data := sys.stdin.buffer.read(width * height * 3):
    frames.append(Image.frombytes("RGB", (width, height), data))
frames[0].save(
    sys.argv[5],
    save_all=True,
    append_images=frames[1:],
    duration=round(1000 / fps),
    loop=0,
    quality=quality,
    method=4,
    kmin=0,
    kmax=1,
)
