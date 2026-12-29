# Typography across media

Preserve the existing layout, content, aspect ratio, accessibility features
and delivery format. Keep the type roles recognisable across media and adapt
sizes, line lengths and spacing to the real viewing distance. Use the
specimen examples below only when the typeface itself is the subject.

## Web and apps

- Check wrapping at narrow and wide widths, enlarged text, keyboard focus
  and body contrast. Verify the actual fonts used after loading and during
  fallback. Check every writing system in the content.
- Use the project's asset strategy. When permitted, self-host the required
  WOFF2 files. For remote fonts, request only the weights and axes in use.
  Keep a system fallback and check that a swap does not clip or shift text.
- For a specimen page, try a face name, a display line and licence details
  above the first set of samples. A starting display size could be
  `clamp(40px, 7vw, 112px)` with body text at 16–18px.

## Slides

- Keep the deck's master, canvas and footer conventions. Use actual family
  names in editable text. Check font availability on the receiving system.
  Embed only if allowed and supported. Preserve editable originals when
  supplying a fixed-layout preview.
- A specimen deck might show a large family name on the cover, a glyph
  comparison, then one line per weight. Put source and licence information
  on the specimen or a credits slide where appropriate.
- Render the deck in the target application and inspect each slide for
  substituted fonts, overflow and clipping. Check exported slides as well.

## Social cards

Check the requested crop at feed size. A type specimen can pair the face
name with a short sample and a few distinctive glyphs. For a 1080px-wide
card, start labels around 24px and adjust after viewing a scaled preview.

## Documents and covers

Check page breaks, heading hierarchy and line spacing in the editable
document and any print or PDF export. Verify the page size and inspect
embedded fonts and selectable text where relevant. For README graphics,
check both light and dark backgrounds.

## HTML previews

Run `scripts/render.sh input.html out.png <width>` at the intended CSS
width. The script opens a temporary browser session, checks visible webfont
requests and closes that session on exit. It stitches short slices with
`magick` or captures a single 1x image without it. Check seams and fixed
elements on tall pages. A warning about missing fonts makes the PNG an
unverified preview. Check the native deliverable separately.
