"""One picture with many: python film/sheet.py <folder of jpg files> <out.jpg> [columns]"""

import sys
from pathlib import Path

from PIL import Image

WIDTH, HEIGHT = 640, 360

folder, out = Path(sys.argv[1]), Path(sys.argv[2])
columns = int(sys.argv[3]) if len(sys.argv) > 3 else 4
files = sorted(folder.glob("*.jpg"))
rows = -(-len(files) // columns)
sheet = Image.new("RGB", (min(columns, len(files)) * WIDTH, rows * HEIGHT))
for n, file in enumerate(files):
    with Image.open(file) as picture:
        small = picture.convert("RGB").resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    sheet.paste(small, (n % columns * WIDTH, n // columns * HEIGHT))
sheet.save(out, quality=88)
print(len(files), "pictures:", ", ".join(file.stem for file in files))
