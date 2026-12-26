#!/usr/bin/env bash
# The moving pictures of the README, cut out of the finished film, and the picture for YouTube.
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
  local out=$1 fps=$2 filter="" n=0; shift 2
  while (($#)); do filter+="[0:v]trim=$1:$2,setpts=PTS-STARTPTS[p$n];"; n=$((n + 1)); shift 2; done
  # -g 1 writes every picture whole. Otherwise edges tear where little changes.
  local all=""; for ((k = 0; k < n; k++)); do all+="[p$k]"; done
  filter+="${all}concat=n=$n,fps=$fps,scale=1000:-1:flags=lanczos"
  "$FFMPEG" -v error -y -i "$film" -filter_complex "$filter" -an -c:v libwebp_anim -g 1 -quality 74 -compression_level 5 -loop 0 "$out"
  ls -la "$out"
}
clip "$media/hero.webp" 12 \
  "$(at door 0 0.3)" "$(at door k2 0.7)"  "$(at door no -0.1)" "$(at door end -0.1)" \
  "$(at second k1 -0.1)" "$(at second note 1.2)"  "$(at chat me -0.3)" "$(at chat me 1.1)" \
  "$(at chat echo -0.3)" "$(at chat echo 1.5)"  "$(at chat yes -0.2)" "$(at chat end -0.1)" \
  "$(at home k3 -0.1)" "$(at home end -0.1)"
clip "$media/one-booking.webp" 12 "$(at one 0 0.1)" "$(at one end -0.1)"
"$FFMPEG" -v error -y -ss "$(at door end -0.3)" -i "$film" -frames:v 1 -q:v 2 build/thumbnail.jpg
