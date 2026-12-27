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
  "$(at door 0 1.2)" "$(at door k4 0.7)"  "$(at door slip -0.3)" "$(at door stamp 1.0)" \
  "$(at second title -0.2)" "$(at second title 0.9)"  "$(at chat me -0.2)" "$(at chat me 1.3)" \
  "$(at chat card -0.4)" "$(at chat card 1.3)"  "$(at chat yes 0.3)" "$(at chat ok 1.4)" \
  "$(at home open -0.4)" "$(at home take 1.9)"
clip "$media/one-booking.webp" 12 "$(at one 0 0.4)" "$(at one end -0.4)"
"$FFMPEG" -v error -y -ss "$(at door stamp 1.4)" -i "$film" -frames:v 1 -q:v 2 build/thumbnail.jpg
