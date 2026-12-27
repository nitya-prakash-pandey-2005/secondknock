# The pictures of the README

| Picture | Made from | Made with |
|---|---|---|
| `logo-3d.webp`, `logo-3d-square.webp`, and the pictures in `logo/` | The mark, `frontend/public/favicon.svg`, pushed out into three solid pieces by three.js. Light is followed from the lens through every reflection | `logo/render.mjs`, then `logo/finish.py` |
| `logo-light.svg`, `logo-dark.svg` | The mark in 3D. The name is set in Hanken Grotesk and turned into outlines | The same |
| `problem-*.png`, `path-*.png` | `pictures.html`, which you can open in a browser: `pictures.html?problem&dark` | `pictures.mjs` |
| `social.png`, `apple-touch-icon.png`, `icon-192.png`, `icon-512.png` in `frontend/public` | The same page, and the mark in 3D. Messengers show the first one for a link to the site, phones put the others on the home screen | `pictures.mjs` |
| `customer.gif` | A conversation in the app, filmed on 26 December 2026 with `compose.demo.yaml`. The server in `SITE` gave every answer. The courier was the stand-in, because the client's sandbox refused every write at that time | `frontend/e2e/walk.spec.ts`, then `walk.py` |
| `desk.gif` | The app with the sample data of its browser tests. A desk with real demo parcels would show what strangers wrote | The same |
| `looks.webp`, `screen-*.webp` | The app with the sample data of its browser tests, in both themes | `frontend/e2e/pictures.spec.ts`, then `screens.py` |
| `hero.webp`, `one-booking.webp` | The film | `film/media.sh`, see [film/README.md](../../../film/README.md) |

```bash
docker compose -f compose.dev.yaml run --rm web sh -c "npm ci && node ../docs/media/source/pictures.mjs"

docker compose -f compose.dev.yaml run --rm -e SITE=https://your.server -e FRAMES=/repo/walk web \
  sh -c "npm ci && npm run build && npx playwright test walk --project=desktop --workers=1"
python docs/media/source/walk.py walk

docker compose -f compose.dev.yaml run --rm -e PICTURES=/repo/screens web sh -c "npm ci && npm run build &&
  THEME=light npx playwright test pictures --workers=1 && THEME=dark npx playwright test pictures --workers=1"
python docs/media/source/screens.py screens
```

**Not touched up.** `walk.py` puts a frame and a caption around the recording and cuts pauses longer
than 1.3 seconds. The orange dot at the desk is added, because a recording has no mouse pointer.

## The logo

<img src="../logo-3d.webp" width="560" alt="The mark in 3D: two white door frames around a marigold parcel, on dark green">

Two equal door frames, the first visit and the second, close around one parcel. Together they are an S.
The second frame is the first one turned by half a circle.

- **Grid.** 64 units, bars of 12, gaps of 4, a parcel of 16. One pixel is 4 units at 16 pixels, so the
  smallest icon is sharp.
- **Colours.** Frames `#00663f` on light and `#f2f8f4` on dark. The parcel is always `#ffb224`. In one
  colour the mark still works, because the gaps separate the pieces.
- **Space.** Leave 8 units free around it. Do not tilt the flat mark, round its corners, or put
  it on a busy picture.
- **Flat or 3D.** Flat in the browser tab and in the app. In 3D the frames are 10 units deep and the parcel
  is a cube of 16. The 3D pictures are for sizes from 48 pixels.

```bash
cd frontend && npm ci && cd ..
node docs/media/source/logo/render.mjs mark          # about 10 minutes on the graphics card of a laptop
python docs/media/source/logo/finish.py mark
```
