# font-scheme

Choose typefaces, pair them and set a legible scale for a poster, website,
app, slide deck, social card or document. Keep the layout and medium of
the brief. Use the [catalogue](references/font-selection.md) to find
candidates and verify the exact build, licence, weights and writing systems
before using a face.

Agent instructions live in [SKILL.md](SKILL.md), with selection, sizing, style
and per-medium guidance in [references/](references/).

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
- suggesting an open alternative when the requested brand face is unavailable.

It is not whole-page UI design: components and page structure belong to
other tools.

## Examples

Each sheet shows one writing system in six styles: Swiss print, editorial,
technical, humanist, brutalist and playful. Editorial and humanist use a serif
where the script has one, the others a sans. Each script has its own text, not
a translation. A sheet proves only the characters it shows, not full coverage.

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

- `agent-browser` for HTML previews in a temporary session. The script uses
  `magick` to stitch slices and falls back to a full page at 1x without it.
- Network access only for fonts hosted remotely.

## Limits

`scripts/render.sh` checks that declared web fonts load for visible text. A
warning means the preview is unverified. System fonts, fallback glyphs and
exported slides or PDFs still need a visual check.
