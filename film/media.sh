#!/usr/bin/env bash
# The moving pictures of the README, cut out of the finished film, and the picture for YouTube.
# Needs Pillow.
#   bash film/media.sh
set -euo pipefail
cd "$(dirname "$0")"
FFMPEG="${FFMPEG:-$(python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')}"
film=build/secondknock-film.mp4 media=../docs/media
mkdir -p "$media"
# Seconds from the start of a scene, so that a new voice does not move the cuts.
at() { node -e 'globalThis.window={};require("vm").runInThisContext(require("fs").readFileSync("build/timing.js","utf8"));
  const [scene,cue,add]=process.argv.slice(1);const s=window.TIMING.scenes.find((x)=>x.id===scene);
  console.log((s.at+(cue==="end"?s.length:cue==="0"?0:s.cues[cue])+Number(add)).toFixed(3))' "$@"; }
clip() { # out, pictures a second, then from-to pairs. WebP, because a GIF shows stripes in soft colours.
  local out=$1 fps=$2 parts=() all="" n=0; shift 2
  # Each part is an input of its own, so that ffmpeg holds only one of them in memory.
  while (($#)); do parts+=(-ss "$1" -to "$2" -i "$film"); all+="[$n:v]"; n=$((n + 1)); shift 2; done
  "$FFMPEG" -v error -threads 1 "${parts[@]}" -an \
    -filter_complex "${all}concat=n=$n,fps=$fps,scale=960:540:flags=lanczos:in_color_matrix=bt709" -f rawvideo -pix_fmt rgb24 - |
    python webp.py 960 540 "$fps" "${QUALITY:-76}" "$out"
  ls -la "$out"
}
clip "$media/hero.webp" 12 \
  "$(at corridor k3 -0.6)" "$(at corridor k4 0.9)"  "$(at corridor dark -0.5)" "$(at corridor dark 0.7)" \
  "$(at city title -0.3)" "$(at city title 1.5)"  "$(at phone w1 -0.3)" "$(at phone w3 0.7)" \
  "$(at phone ok -0.3)" "$(at phone ok 1.3)"  "$(at machine two -0.3)" "$(at machine two 1.0)" \
  "$(at machine ok 0.2)" "$(at machine ok 1.5)"  "$(at morning open -0.2)" "$(at morning take 0.9)"
clip "$media/one-booking.webp" 12 "$(at machine key -0.4)" "$(at machine two 0.9)"  "$(at machine again -0.3)" "$(at machine ok 1.9)"
"$FFMPEG" -v error -y -ss "$(at corridor k1 1.6)" -i "$film" -frames:v 1 -q:v 2 build/thumbnail.jpg
