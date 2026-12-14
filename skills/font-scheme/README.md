# font-scheme

Design a font scheme that can actually ship: selection, pairing, a size
system, loading and fallbacks, applied to any medium - poster, web page,
app, slide deck, social card, document cover.

The shortlist starts with typefaces that a large company ships in its own
products and releases under an open licence: IBM Plex (IBM), Inter, Geist
(Vercel), Mona Sans (GitHub), Roboto and Noto (Google), Source Sans and
Source Han (Adobe), Fira (Mozilla), Red Hat, JetBrains Mono, Cascadia Code
(Microsoft), Intel One Mono, Public Sans (US GSA). They are drawn for
product use at scale, maintained in public, and released under SIL OFL 1.1
or Apache 2.0, so commercial use, embedding and self-hosting are settled
before the design starts instead of after it. The catalogue, and the famous
faces that look open but are not, are in
[references/font-selection.md](references/font-selection.md).

This skill is about the **font scheme**, not about UI design as a whole. It
does not draw the full interface; it decides which face, how they pair, how
they are set, and how to be sure the face really loaded and really reads.
Any style, any medium, with no default style and no template belonging to
one of them.

The operational instructions for AI agents live in [SKILL.md](SKILL.md).
The rules for selection, sizing, style directions and each medium are in
[references/](references/), and the render script is in
[scripts/](scripts/).

## Install

```
npx skills add zydo/skills --skill font-scheme
```

or

```
gh skill install zydo/skills font-scheme
```

## Use it for

- picking and pairing open-source faces for a piece of work, with the
  licence and the official source established;
- a type scale and role system (display, heading, body, label, caption,
  mono) reused across every artifact of one piece of work;
- a specimen sheet, font poster or style showcase for a face;
- replacing a brand face that cannot be licensed with the nearest open one.

It is not whole-page UI design: components and page structure belong to
other tools.

## Examples

The examples are every combination of two axes: **writing system × style**,
14 × 6 = 84 pages, collected into one sheet per writing system. There is no
default style, and no template belonging to one of them.

The six panels of a sheet use the same characters and change only the cut of
the face and the layout. Between writing systems nothing is a translation of
anything. Editorial and humanist use that script's own serif; Swiss print,
technical, brutalist and playful use the sans. Where no playful cut contains
these characters, no rounded face from another script stands in for it -
playful then lives in size, weight and ground colour alone.

The footers name the face, the style and the licence in Latin letters, so
the grid stays legible to readers of other scripts. These faces carry each
script's everyday repertoire, not all of Unicode; Google Fonts slices by the
characters a page uses, so a screenshot proves only the lines it shows.

### Latin

IBM Plex Sans / Serif. Everyday Latin, accents included.

![Latin: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/latin.png)

### Greek

The same IBM Plex; Greek is in the family and gets its own line.

![Greek: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/greek.png)

### Cyrillic

IBM Plex Sans / Serif. Russian sentences and the alphabet.

![Cyrillic: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/cyrillic.png)

### Han

Noto Sans SC for the sans, Noto Serif SC for the serif. The traditional line
comes from the matching TC faces, not from a fallback.

![Han: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/han.png)

### Japanese

IBM Plex Sans JP for the sans, Noto Serif JP for the serif. Hiragana,
katakana, small kana, kanji.

![Japanese: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/japanese.png)

### Korean

IBM Plex Sans KR for the sans, Noto Serif KR for the serif. Jamo and
syllables.

![Korean: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/korean.png)

### Arabic

IBM Plex Sans Arabic for the sans, Noto Naskh Arabic for the serif. Right to
left, with joined letterforms.

![Arabic: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/arabic.png)

### Devanagari

IBM Plex Sans Devanagari for the sans, Noto Serif Devanagari for the serif.

![Devanagari: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/devanagari.png)

### Bengali

Noto Sans / Serif Bengali. Plex does not cover this script.

![Bengali: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/bengali.png)

### Gujarati

Noto Sans / Serif Gujarati.

![Gujarati: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/gujarati.png)

### Gurmukhi

Punjabi. Noto Sans / Serif Gurmukhi.

![Gurmukhi: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/gurmukhi.png)

### Tamil

Noto Sans / Serif Tamil.

![Tamil: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/tamil.png)

### Telugu

Noto Sans / Serif Telugu.

![Telugu: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/telugu.png)

### Thai

IBM Plex Sans Thai for the sans, Noto Serif Thai for the serif. Tone marks
included.

![Thai: swiss print, editorial, technical, humanist, brutalist, playful](assets/demos/thai.png)

## Requirements

- `agent-browser` for rendering. `magick` for stitching; without it the
  script falls back to a full page at 1x.
- Network access to Google Fonts or the vendor's font URLs.

## Checks

- Read the image and confirm the large type is the intended face, not a
  fallback.
- Chinese, Japanese, Korean and the other writing systems show their script,
  not boxes.
- Differences like simplified against traditional, kana, or jamo must come
  from a face that contains those characters, never from a fallback.
- For web, also check 390px and 1280px, keyboard focus, and body contrast of
  at least 4.5:1.
- The report says which artifacts were rendered and which are HTML only.
