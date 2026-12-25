# The pictures of the README

| Picture | Made from | Made with |
|---|---|---|
| `logo-light.svg`, `logo-dark.svg` | The mark is `frontend/public/favicon.svg`. The name is set in Hanken Grotesk and turned into outlines | Drawn once |
| `problem-*.png`, `path-*.png` | `pictures.html`, which you can open in a browser: `pictures.html?problem&dark` | `pictures.mjs` |
| `customer.gif`, `desk.gif` | A real conversation and the same parcel at the desk, filmed in the app. The server in `SITE` gave every answer | `walk.mjs`, then `walk.py` |
| `screen-*.png` | The app with the sample data of its browser tests | `frontend/e2e/pictures.spec.ts`, then cut to size |
| `hero.gif`, `one-booking.gif` | The film | `film/media.sh`, see [film/README.md](../../../film/README.md) |

```bash
docker compose -f compose.dev.yaml run --rm web sh -c "npm ci && node ../docs/media/source/pictures.mjs"

docker compose -f compose.dev.yaml run --rm -e SITE=https://your.server -e FRAMES=/repo/walk web \
  sh -c "npm ci && node ../docs/media/source/walk.mjs"
python docs/media/source/walk.py walk
```

**Not touched up.** `walk.py` puts a frame and a caption around the recording and cuts pauses longer
than 1.3 seconds. The orange dot at the desk is added, because a recording has no mouse pointer.

## The logo

A door that is also a chat bubble. The tick in it is made of two knocks: the first one is pale, the
second one lands. Keep the tail at the lower left, leave the width of one stroke free around it, and do
not put it on a busy picture. The colours are `#3b74ff` to `#1740b8`, `#a9c3ff` and `#ffb224`.
