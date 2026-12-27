#!/usr/bin/env bash
# The whole film: sound, then the pictures in parts, then one file.
#   bash film/make.sh              makes film/build/secondknock-film.mp4
#   WORKERS=2 bash film/make.sh    two browsers side by side, about 1 GB of memory each
#   PASSES=4 bash film/make.sh     a quick look: every picture is the mean of 4 passes, not of 10
#   MINUTES=5 bash film/make.sh   stops after that time; the next run goes on, so other work gets its turn
# A part that is ready stays, so a stopped run goes on where it was. A change of the script, the
# pictures or the voice makes all parts again.
# Needs Python with numpy and imageio-ffmpeg, Node 22 or newer, and Chrome.
set -euo pipefail
cd "$(dirname "$0")"
export FFMPEG="${FFMPEG:-$(python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')}"
mkdir -p build
python sound.py
export PASSES="${PASSES:-10}" SCALE="${SCALE:-1}"
version=$({ cat build/timing.js film.html film.css film.js places.js world.js fonts/hanken-grotesk-800.json render.mjs shots/desk.jpg shots/*/frames.json; echo "$PASSES $SCALE"; } | sha1sum | cut -c1-10)
parts="build/parts-$version"
mkdir -p "$parts"
frames=$(node -e 'globalThis.window={};require("vm").runInThisContext(require("fs").readFileSync("build/timing.js","utf8"));console.log(Math.round(window.TIMING.length*24))')
size=240
for ((from = 0; from < frames; from += size)); do
  to=$((from + size < frames ? from + size : frames))
  part=$(printf '%s/%05d' "$parts" "$from")
  [ -f "$part.mp4" ] && continue
  ((SECONDS < ${MINUTES:-600} * 60)) || { echo "Time is up at picture $from of $frames. Run it again to go on."; wait; exit 0; }
  while (($(jobs -rp | wc -l) >= ${WORKERS:-1})); do wait -n; done
  { node render.mjs part "$from" "$to" "$part.tmp.mp4" && mv "$part.tmp.mp4" "$part.mp4"; } &
done
wait
for file in "$parts"/?????.mp4; do echo "file '$(basename "$parts")/$(basename "$file")'"; done > build/parts.txt
[ "$(wc -l < build/parts.txt)" -eq $(((frames + size - 1) / size)) ] || { echo "Some parts are missing. Run it again." >&2; exit 1; }
# The pictures of a browser use all values from 0 to 255. Video players expect the smaller range of TV.
"$FFMPEG" -v error -y -f concat -safe 0 -i build/parts.txt -i build/mix.wav -map 0:v -map 1:a \
  -vf "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p" \
  -color_range tv -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:v libx264 -preset fast -rc-lookahead 16 -crf 20 -maxrate 10M -bufsize 20M -threads 2 -af "loudnorm=I=-14:TP=-1.5:LRA=11" -ar 48000 -c:a aac -b:a 192k -movflags +faststart -shortest build/secondknock-film.mp4
ls -la build/secondknock-film.mp4
