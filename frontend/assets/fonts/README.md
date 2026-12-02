# Fonts

| File | What it is |
| --- | --- |
| `Roboto-Regular.ttf`, `Roboto-Bold.ttf`, `Roboto-Black.ttf` | The body of the app, as they came (Roboto, Apache 2.0). |
| `Roboto-SmallCaps-Regular.ttf`, `Roboto-SmallCaps-Bold.ttf` | The label faces: the same Roboto with its small caps baked in. |

## Why the SmallCaps faces exist

Labels are painted in small capitals, not in capitals. Flet has no way to ask
for an OpenType feature — `ft.TextStyle` exposes `size`, `weight`, `color`,
`letter_spacing` and little else, no `font_features` — so `font-variant-caps`
is not an option here. The substitution is written into the font instead: every
lowercase letter points at its small-cap glyph (`smcp`), which is what a browser
does with `font-variant-caps: small-caps`.

Only `smcp`, never `c2sc`: a capital keeps its size and the rest of the word
rises to the small capitals, so `País de emisión` reads with a real `P`. With
`c2sc` too, every letter would end at the small-cap height and the label would
be a flat line of tiny capitals. The price is that text written in capitals
stays in capitals, which is why the labels arrive in sentence case.

The faces are a family of their own (`Roboto SmallCaps`), so the body keeps the
plain Roboto and nothing else changes. They carry no `GSUB` table: there is
nothing left to switch on.

## Rebuilding them

They are committed, so this only runs when a Roboto file is replaced. From
`frontend/`:

```sh
python -m tools.make_small_caps
```

The tool (`tools/make_small_caps.py`) keeps Latin-1 and the punctuation the app
uses and leaves each face at about 22 KB. It refuses to write a face whose
accented letters did not end up as small caps.

The arrows of the sort options (`Fecha ↑`, `Fecha ↓`) have no glyph in Roboto
at all, so they are painted in the fallback font, as they were before these
faces existed. `frontend/tests/test_small_caps_fonts.py` guards the rest: every
character of every catalogue has a glyph.
