# Changing the look

The look is meant to be changed often, so each decision lives in one place.

| To change                                            | Edit                                                                                       |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Colours, gradients, shadows, corners, spacing, fonts | `src/styles/tokens.css`. Every page and both 3D pictures follow.                           |
| Buttons, labels, cards, fields, chat bubbles         | `src/ui/ui.css`. See them all at `/dev/components` on the dev server.                      |
| The dark panel, strips of numbers, bars              | `src/ui/charts.css`, on the same page. One dark panel per page: it holds the main picture. |
| What becomes of the failed deliveries (Live desk)    | `src/pages/desk/flowShape.ts` (sizes), `FlowPicture.tsx` and `overview.css` (look)         |
| The logo                                             | `public/favicon.svg` is the one source: the browser tab and every page use it              |
| Menu and page frame                                  | `src/app/shell.css`                                                                        |
| One part of the home page                            | Its own component in `src/pages/landing/`, and the block with its name in `landing.css`    |
| The map and its example chat                         | `journey/scene.ts` (3D), `journey/story.ts` (texts and timing)                             |
| The parcel                                           | `record/parcel.ts`                                                                         |

`src/styles/styles.test.ts` fails if a staff page uses a colour of its own, or a setting that does
not exist. The home page may have a few extra colours for its pictures.

After changing a 3D scene or a colour in it, make the still pictures again. People see them before
the animation loads, or instead of it on slow devices and with reduced motion:

    npm run dev
    node scripts/still-picture.mjs http://localhost:5173

Rules that tests check: the browser downloads the 3D code late, letters are never cut off, every
page fits a 390 pixel phone, and there are no automatic accessibility findings.

The map of India comes from the DataMeet India community under CC BY 4.0. Keep the credit in the
footer of the home page, and keep the whole official border visible.
