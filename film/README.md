# The film

Three and a half minutes in 3D: a birthday present comes to a door, nobody is home, and the film follows
it until the door opens. Everything here is source: the finished file is not in the repository.

```bash
python film/voice_free.py <folder of the voice model>   # the voices, about a minute
bash film/make.sh                                       # sound, pictures, one file: about half an hour
bash film/media.sh                                      # the moving pictures of the main README
```

It needs Python with `numpy`, `pillow` and `imageio-ffmpeg`, Node 22 or newer, Chrome, and `npm ci` in
`frontend`. `PASSES=4 SCALE=0.5 bash film/make.sh` makes a quick, rougher one.

| File | What it is |
|---|---|
| `script.json` | Every spoken line, and every moment that picture and sound share. Lengths come from the voice, so a new take moves everything with it |
| `sound.py` | Times, music, sounds, captions. Each note and each knock is calculated, no sample is used |
| `world.js` | The camera with its lens, soft shadows, floors that reflect, light in dust, and the things: the gift, the van, the phones, the solid letters, the mark. three.js, no model file and no bought picture |
| `places.js` | The thirteen places, from the corridor to the last picture, each as a function of time |
| `film.js`, `film.html`, `film.css` | Joins the places, the recordings and the captions. The same second always gives the same picture |
| `render.mjs` | One picture for each frame, into ffmpeg. Each is the mean of 10, with the lens, the lamp and the time moved a little: that makes the soft shadows and the blur |
| `record.mjs`, `shots` | Films the live site for the phones and the desk, and what it filmed |
| `voice_free.py` | The narrator and the customer, with the open voice model Kokoro on your own computer |
| `voice_sarvam.py` | The same lines with Indian voices of Sarvam, which costs a few rupees. It prints the price and waits for `--yes` |
| `media.sh`, `webp.py`, `sheet.py` | The moving pictures of the main README, and a contact sheet to check the scenes |

## What is real in it

- **The chats** on the phones were recorded on the live site on 27 December 2026. `shots/*/words.txt`
  has every word. Two things are changed: the demo data names a real shop, and the film says "Demo Store".
  And the new mark of the product stands where the recordings show the old one.
- **The desk** is a picture of the live site on the same day, seen as a guest. It shows the booking that was
  recorded for the film, with its receipt.
- **The Hindi voice in the call** is the product's own recording, the same files that a customer hears.
- **The numbers** are from `backend/evals/reports`, commit `f72fb54`. "18 in 100", "up to 200 rupees", the
  forty people and "1 in 3" (35 of 100) are from the client's brief.
- **Drawn, not recorded:** the courier's record on the steel vault, the key in the glass tube, the vans and
  the hall of servers. They show what the tests check: a lost answer, a second try with the same key, and a
  program stopped before and after every step.
- **Invented:** the customer, the address, the present. The narrator and the customer in the call are
  computer voices. The courier is a sandbox, so nobody received a parcel.

Fonts: Hanken Grotesk, IBM Plex Mono, Kavivanar and Noto Sans Devanagari, all under the SIL Open Font
License.
