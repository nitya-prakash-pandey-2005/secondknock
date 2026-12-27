# Changing the look

The look is meant to be changed often, so each decision lives in one place.

| To change                                                 | Edit                                                                                       |
| --------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| Colours, gradients, shadows, corners, spacing, fonts      | `src/styles/tokens.css`. Every page and both 3D pictures follow.                           |
| Buttons, labels, cards, fields, chat bubbles              | `src/ui/ui.css`. See them all at `/dev/components` on the dev server.                      |
| The dark panel, strips of numbers, bars                   | `src/ui/charts.css`, on the same page. One dark panel per page: it holds the main picture. |
| What becomes of the failed deliveries (Live desk)         | `src/pages/desk/flowShape.ts` (sizes), `FlowPicture.tsx` and `overview.css` (look)         |
| The logo                                                  | `public/favicon.svg` and the same shapes in `src/app/Brand.tsx`; `--mark` in `tokens.css`  |
| Menu and page frame                                       | `src/app/shell.css`: a rail on a desktop, a floating bar on a phone                        |
| The places in the menu, and the one with the round button | `src/app/nav.ts`                                                                           |
| Round coloured icons                                      | `src/ui/Disc.tsx`, with the `--hue-*` gradients in `tokens.css`                            |
| One part of the home page                                 | Its own component in `src/pages/landing/`, and the block with its name in `landing.css`    |
| The map and its example chat                              | `journey/scene.ts` (3D), `journey/story.ts` (texts and timing)                             |
| The parcel                                                | `record/parcel.ts`                                                                         |

`src/styles/styles.test.ts` fails if a staff page uses a colour of its own, a setting that does
not exist, or a text that is hard to read on its background in one of the two themes. The home page
may have a few extra colours for its pictures.

## Light and dark

`tokens.css` has two blocks: `:root` is the light theme, and `:root[data-theme="dark"]` changes the
colours for the dark one. Components know nothing about themes. They use names such as `--surface`
and `--text`, so a new page works in both without extra work.

`public/theme.js` runs before the page is drawn, so nobody sees a flash of the other theme. A first
visit is always light. Whoever presses the button for the dark theme gets that one again next time.
The 3D scenes read their colours from the same tokens and are built again when the theme changes.

To give a client their own colours, change `--accent`, `--frame`, `--grad-knock` and the `--hue-*`
gradients in both blocks, then run the tests.

## Still pictures

After changing a 3D scene or a colour in it, make the still pictures again. People see them before
the animation loads, or instead of it on slow devices and with reduced motion:

    npm run dev
    node scripts/still-picture.mjs http://localhost:5173

It draws the map in both themes, and the parcel.

Rules that tests check: the browser downloads the 3D code late, letters are never cut off, every
page fits a 390 pixel phone, and there are no automatic accessibility findings.

The map of India comes from the DataMeet India community under CC BY 4.0. Keep the credit in the
footer of the home page, and keep the whole official border visible.
