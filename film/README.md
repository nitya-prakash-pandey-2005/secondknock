# The film

Under two and a half minutes, from the first knock to the second. Everything here is source: the
finished file is not in the repository.

```bash
python film/voice_free.py <folder of the voice model>   # the voices, about a minute
bash film/make.sh                                       # sound, pictures, one file
bash film/media.sh                                      # the moving pictures of the main README
```

It needs Python with `numpy` and `imageio-ffmpeg`, Node 22 or newer, and Chrome. To only look at the
scenes, open `film/film.html` in a browser after the first run. A click starts it again, and
`film.html#61.5` shows one moment.

| File | What it is |
|---|---|
| `script.json` | Every spoken line, and every moment that picture and sound share. Lengths come from the voice, so a new take moves everything with it |
| `sound.py` | Times, music, sounds, captions. Each note and each knock is calculated, no sample is used |
| `film.html`, `film.css`, `film.js` | The scenes, as a function of time. The same second always gives the same picture |
| `render.mjs` | One picture for each frame, into ffmpeg |
| `voice_free.py` | The narrator and the customer, with the open voice model Kokoro on your own computer |
| `voice_sarvam.py` | The same lines with Indian voices of Sarvam, which costs a few rupees. It prints the price and waits for `--yes` |
| `media.sh`, `sheet.py` | Pictures for the README, and a contact sheet to check the scenes |

## What is real in it

- **The Hindi voice in the call** is the product's own recording, the same files that a customer hears.
- **The chats** are word for word from conversations on the live demo on 25 December 2026. Greetings
  were not shortened, but the lock screen cuts off the end, as a phone does. In the scene with the
  pincode, the last message leaves out "Kripya Haan likhein".
- **The desk** is a picture of the live site on 26 December, of the same conversation. Two names on it are
  changed to fit the story: the customer's demo name to Meera, and the demo shop's to Demo Store.
- **The numbers** are from `backend/evals/reports`, commit `95c9ff5`. "35 of 100" is from the client's brief.
- **Invented:** Meera, the agent, the address, and the times in the old way. The narrator and the
  customer in the call are computer voices.

Fonts: Anton, Hanken Grotesk and Noto Sans Devanagari, all under the SIL Open Font License.
