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
14 × 6 = 84. There is no default style, and no template belonging to one of
them.

The six images for one writing system use the same characters and change
only the cut of the face and the layout. Between writing systems nothing is
a translation of anything. Editorial and humanist use that script's own
serif; Swiss print, technical, brutalist and playful use the sans. Where no
playful cut contains these characters, no rounded face from another script
stands in for it - playful then lives in size, weight and ground colour
alone.

The footers name the face, the style and the licence in Latin letters, so
the grid stays legible to readers of other scripts. These faces carry each
script's everyday repertoire, not all of Unicode; Google Fonts slices by the
characters a page uses, so a screenshot proves only the lines it shows.

### Latin

IBM Plex Sans / Serif. Everyday Latin, accents included.

![Latin - Swiss print](assets/demos/latin-swiss.png)

![Latin - Editorial](assets/demos/latin-editorial.png)

![Latin - Technical](assets/demos/latin-technical.png)

![Latin - Humanist](assets/demos/latin-humanist.png)

![Latin - Brutalist](assets/demos/latin-brutalist.png)

![Latin - Playful](assets/demos/latin-playful.png)

### Greek

The same IBM Plex; Greek is in the family and gets its own line.

![Greek - Swiss print](assets/demos/greek-swiss.png)

![Greek - Editorial](assets/demos/greek-editorial.png)

![Greek - Technical](assets/demos/greek-technical.png)

![Greek - Humanist](assets/demos/greek-humanist.png)

![Greek - Brutalist](assets/demos/greek-brutalist.png)

![Greek - Playful](assets/demos/greek-playful.png)

### Cyrillic

IBM Plex Sans / Serif. Russian sentences and the alphabet.

![Cyrillic - Swiss print](assets/demos/cyrillic-swiss.png)

![Cyrillic - Editorial](assets/demos/cyrillic-editorial.png)

![Cyrillic - Technical](assets/demos/cyrillic-technical.png)

![Cyrillic - Humanist](assets/demos/cyrillic-humanist.png)

![Cyrillic - Brutalist](assets/demos/cyrillic-brutalist.png)

![Cyrillic - Playful](assets/demos/cyrillic-playful.png)

### Han

Noto Sans SC for the sans, Noto Serif SC for the serif. The traditional line
comes from the matching TC faces, not from a fallback.

![Han - Swiss print](assets/demos/han-swiss.png)

![Han - Editorial](assets/demos/han-editorial.png)

![Han - Technical](assets/demos/han-technical.png)

![Han - Humanist](assets/demos/han-humanist.png)

![Han - Brutalist](assets/demos/han-brutalist.png)

![Han - Playful](assets/demos/han-playful.png)

### Japanese

IBM Plex Sans JP for the sans, Noto Serif JP for the serif. Hiragana,
katakana, small kana, kanji.

![Japanese - Swiss print](assets/demos/japanese-swiss.png)

![Japanese - Editorial](assets/demos/japanese-editorial.png)

![Japanese - Technical](assets/demos/japanese-technical.png)

![Japanese - Humanist](assets/demos/japanese-humanist.png)

![Japanese - Brutalist](assets/demos/japanese-brutalist.png)

![Japanese - Playful](assets/demos/japanese-playful.png)

### Korean

IBM Plex Sans KR for the sans, Noto Serif KR for the serif. Jamo and
syllables.

![Korean - Swiss print](assets/demos/korean-swiss.png)

![Korean - Editorial](assets/demos/korean-editorial.png)

![Korean - Technical](assets/demos/korean-technical.png)

![Korean - Humanist](assets/demos/korean-humanist.png)

![Korean - Brutalist](assets/demos/korean-brutalist.png)

![Korean - Playful](assets/demos/korean-playful.png)

### Arabic

IBM Plex Sans Arabic for the sans, Noto Naskh Arabic for the serif. Right to
left, with joined letterforms.

![Arabic - Swiss print](assets/demos/arabic-swiss.png)

![Arabic - Editorial](assets/demos/arabic-editorial.png)

![Arabic - Technical](assets/demos/arabic-technical.png)

![Arabic - Humanist](assets/demos/arabic-humanist.png)

![Arabic - Brutalist](assets/demos/arabic-brutalist.png)

![Arabic - Playful](assets/demos/arabic-playful.png)

### Devanagari

IBM Plex Sans Devanagari for the sans, Noto Serif Devanagari for the serif.

![Devanagari - Swiss print](assets/demos/devanagari-swiss.png)

![Devanagari - Editorial](assets/demos/devanagari-editorial.png)

![Devanagari - Technical](assets/demos/devanagari-technical.png)

![Devanagari - Humanist](assets/demos/devanagari-humanist.png)

![Devanagari - Brutalist](assets/demos/devanagari-brutalist.png)

![Devanagari - Playful](assets/demos/devanagari-playful.png)

### Bengali

Noto Sans / Serif Bengali. Plex does not cover this script.

![Bengali - Swiss print](assets/demos/bengali-swiss.png)

![Bengali - Editorial](assets/demos/bengali-editorial.png)

![Bengali - Technical](assets/demos/bengali-technical.png)

![Bengali - Humanist](assets/demos/bengali-humanist.png)

![Bengali - Brutalist](assets/demos/bengali-brutalist.png)

![Bengali - Playful](assets/demos/bengali-playful.png)

### Gujarati

Noto Sans / Serif Gujarati.

![Gujarati - Swiss print](assets/demos/gujarati-swiss.png)

![Gujarati - Editorial](assets/demos/gujarati-editorial.png)

![Gujarati - Technical](assets/demos/gujarati-technical.png)

![Gujarati - Humanist](assets/demos/gujarati-humanist.png)

![Gujarati - Brutalist](assets/demos/gujarati-brutalist.png)

![Gujarati - Playful](assets/demos/gujarati-playful.png)

### Gurmukhi

Punjabi. Noto Sans / Serif Gurmukhi.

![Gurmukhi - Swiss print](assets/demos/gurmukhi-swiss.png)

![Gurmukhi - Editorial](assets/demos/gurmukhi-editorial.png)

![Gurmukhi - Technical](assets/demos/gurmukhi-technical.png)

![Gurmukhi - Humanist](assets/demos/gurmukhi-humanist.png)

![Gurmukhi - Brutalist](assets/demos/gurmukhi-brutalist.png)

![Gurmukhi - Playful](assets/demos/gurmukhi-playful.png)

### Tamil

Noto Sans / Serif Tamil.

![Tamil - Swiss print](assets/demos/tamil-swiss.png)

![Tamil - Editorial](assets/demos/tamil-editorial.png)

![Tamil - Technical](assets/demos/tamil-technical.png)

![Tamil - Humanist](assets/demos/tamil-humanist.png)

![Tamil - Brutalist](assets/demos/tamil-brutalist.png)

![Tamil - Playful](assets/demos/tamil-playful.png)

### Telugu

Noto Sans / Serif Telugu.

![Telugu - Swiss print](assets/demos/telugu-swiss.png)

![Telugu - Editorial](assets/demos/telugu-editorial.png)

![Telugu - Technical](assets/demos/telugu-technical.png)

![Telugu - Humanist](assets/demos/telugu-humanist.png)

![Telugu - Brutalist](assets/demos/telugu-brutalist.png)

![Telugu - Playful](assets/demos/telugu-playful.png)

### Thai

IBM Plex Sans Thai for the sans, Noto Serif Thai for the serif. Tone marks
included.

![Thai - Swiss print](assets/demos/thai-swiss.png)

![Thai - Editorial](assets/demos/thai-editorial.png)

![Thai - Technical](assets/demos/thai-technical.png)

![Thai - Humanist](assets/demos/thai-humanist.png)

![Thai - Brutalist](assets/demos/thai-brutalist.png)

![Thai - Playful](assets/demos/thai-playful.png)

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
