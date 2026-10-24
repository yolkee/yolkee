# Yolkee's design language

Yolkee should feel calm, warm and obvious. Someone glances at a screen and knows what it says and what to tap.
These rules are for everyone who changes the app, people and AIs alike. A change that breaks one doesn't ship.

## 1. One glance

- **Every screen answers one question, and the answer is the biggest thing on it.** Home: what's going on now.
  Local AI: which model to use on this Mac. Money: how much went out this month.
- **One primary button per screen or sheet.** Everything else is a row, a small pill button or under **More**.
- **Chat first.** People open Yolkee to talk to it. On the phone the message field is always at the very bottom
  of the chat screen, with the tabs riding just above it as one dock; the chat tab there opens the history. Every
  other screen is a helper you visit and come back from.
- **Empty means absent.** A section with nothing to show isn't drawn: no "Nothing here yet" filler, no empty card.

## 2. Few words

- **A row is a name and one fact.** The fact is at most nine words: `1.6 GB`, `Needs 32 GB`, `Due Fri, Oct 24`.
- **No paragraphs in the app.** No "how this works", no "why we chose", no feature tours. Those go in the docs.
  If a screen needs a sentence to be understood, change the screen.
- **Numbers over words.** `Passed 5/8 tests`, not "did fairly well in our tests".
- **Buttons say the action in one or two words, in Title Case:** Install, Use, Not Now, Turn Off.
- **Headlines and labels have no full stop.** English only, plain words, no jargon (no "MLX", "quantized", "MoE").

## 3. Type and space

| Role | Size | Weight |
|---|---|---|
| Eyebrow (date, kind) | 12.5, uppercase, tracked | 600, secondary colour |
| Screen or card title | 24–29 (Today: 27) | 700, rounded font |
| Section header | 18–21 | 700 |
| Row title | 16–17 | 400–600, one bold thing per row |
| Row fact, captions | 12.5–13.5 | 400, secondary colour |
| Big number (temperature, total) | 28–36 | 300–400, rounded font |

- 16 px side gutters on phones, 8 px rhythm, rows at least 56 px tall.
- Cards: radius 18 (rows, tiles) to 26 (the Today card), the shared soft shadow, no borders.

## 4. Colour means something

- **Tint** (the colour the person picked) is for actions and the selected thing. Nothing decorative uses it.
- **Kinds have fixed colours**, the same everywhere: reply blue `#0a84ff`, meeting purple `#bf5af2`, bill orange
  `#ff9f0a`, charge red `#ff453a`, package brown `#a2845e`, trip teal `#30b0c7`, people green `#34c759`.
- **Status:** green ready, orange careful, red stop. A greyed row means "not for this Mac / not now".
- Text on a colour keeps 4.5:1 contrast: dark text on light skies, white on dark ones.

## 5. The one picture: the Today card

Home opens on the sky where the person is. It is the only decorative image in the app, and it carries
information: the time of day (dawn, morning, day, golden hour, dusk, night, from sunrise and sunset there) and
the weather (clear, cloudy, rain, snow, fog, storm). Everything else in the app stays flat and quiet so this
reads at a glance.

## 6. Motion

Subtle and purposeful: a sheet slides, a row fades in, rain falls slowly on the Today card. Loops at most a
second or two, nothing that blinks, and `prefers-reduced-motion` turns it all off.

## 7. Before you ship a screen

- Read it as a stranger in three seconds. Is the answer the biggest thing? Is there one obvious tap?
- Count the words. Could any line be a number, a fact, or nothing?
- Look at it in light and dark, at 375 px wide and on the Mac.
- Add a test in `tests/ui/` that renders it and checks the rules that matter there (see `localtiers.js`: no line
  over nine words, a word budget for the sheet, no Install button where a model can't run).
