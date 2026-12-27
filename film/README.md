# The film

Two and a half minutes, from the first knock to the second, on one table under one lamp. Everything
here is source: the finished file is not in the repository.

```bash
python film/voice_free.py <folder of the voice model>   # the voices, about a minute
bash film/make.sh                                       # sound, pictures, one file: about 20 minutes
bash film/media.sh                                      # the moving pictures of the main README
```

It needs Python with `numpy`, `pillow` and `imageio-ffmpeg`, Node 22 or newer, Chrome, and `npm ci` in
`frontend`. `PASSES=4 SCALE=0.5 bash film/make.sh` makes a quick, rougher one.

| File | What it is |
|---|---|
| `script.json` | Every spoken line, and every moment that picture and sound share. Lengths come from the voice, so a new take moves everything with it |
| `sound.py` | Times, music, sounds, captions. Each note and each knock is calculated, no sample is used |
| `table.js` | The table: paper, ink, stamps, twine, parcels, a door, a phone, the lamp and the camera. three.js, no model file |
| `film.js`, `film.html`, `film.css` | The scenes, as a function of time. The same second always gives the same picture |
| `render.mjs` | One picture for each frame, into ffmpeg. Each is the mean of 16, with the lens, the lamp and the time moved a little: that makes the soft shadows and the blur |
| `record.mjs`, `shots` | Films the live site for the phones and the tablet, and what it filmed |
| `voice_free.py` | The narrator and the customer, with the open voice model Kokoro on your own computer |
| `voice_sarvam.py` | The same lines with Indian voices of Sarvam, which costs a few rupees. It prints the price and waits for `--yes` |
| `media.sh`, `webp.py`, `sheet.py` | The moving pictures of the main README, and a contact sheet to check the scenes |

## What is real in it

- **The chats** on the phones were recorded on the live site on 27 December 2026. `shots/*/words.txt`
  has every word. One thing is changed: the demo data names a real shop, and the film says "Demo Store".
- **The desk** is a picture of the live site on the same day, seen as a guest. It shows the booking that was
  recorded for the film, with its receipt.
- **The Hindi voice in the call** is the product's own recording, the same files that a customer hears.
- **The numbers** are from `backend/evals/reports`, commit `f72fb54`. "35 of 100" is from the client's brief.
- **Drawn, not recorded:** the courier's record book, the slips and the stamps. They show what the tests
  check: a lost answer, a second try with the same key, and a program stopped before and after every step.
- **Invented:** the customer, the address, the spreadsheet and its calls. The narrator and the
  customer in the call are computer voices. The courier is a sandbox, so nobody received a parcel.

Fonts: Anton, Hanken Grotesk, IBM Plex Mono, Kalam, Kavivanar and Noto Sans Devanagari, all under the
SIL Open Font License.
