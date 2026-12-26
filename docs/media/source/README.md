# The pictures of the README

| Picture | Made from | Made with |
|---|---|---|
| `logo-light.svg`, `logo-dark.svg` | The mark is `frontend/public/favicon.svg`. The name is set in Hanken Grotesk and turned into outlines | Drawn once |
| `problem-*.png`, `path-*.png` | `pictures.html`, which you can open in a browser: `pictures.html?problem&dark` | `pictures.mjs` |
| `social.png`, `apple-touch-icon.png`, `icon-192.png`, `icon-512.png` in `frontend/public` | The same page, and the mark. Messengers show the first one for a link to the site, phones put the others on the home screen | `pictures.mjs` |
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

A door that is also a chat bubble. The tick in it is made of two knocks: the first one is pale, the
second one lands. Keep the tail at the lower left, leave the width of one stroke free around it, and do
not put it on a busy picture. The colours are `#008d57` to `#005533`, `#a1d1b4` and `#ffb224`.
