"""One picture with many: python film/sheet.py <folder of jpg files> <out.jpg> [columns]"""

import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

folder, out = Path(sys.argv[1]), sys.argv[2]
columns = int(sys.argv[3]) if len(sys.argv) > 3 else 4
files = sorted(folder.glob("*.jpg"))
command = [imageio_ffmpeg.get_ffmpeg_exe(), "-v", "error", "-y"]
for file in files:
    command += ["-i", str(file)]
scaled = "".join(f"[{n}]scale=640:-1[s{n}];" for n in range(len(files)))
places = "|".join(f"{n % columns * 640}_{n // columns * 360}" for n in range(len(files)))
joined = "".join(f"[s{n}]" for n in range(len(files)))
graph = f"{scaled}{joined}xstack=inputs={len(files)}:layout={places}:fill=black"
subprocess.run([*command, "-filter_complex", graph, "-frames:v", "1", "-q:v", "3", out], check=True)
print(len(files), "pictures:", ", ".join(file.stem for file in files))
