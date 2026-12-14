# Other media

What carries over to any medium is the type system itself: roles, size scale, line height and tracking, fallback stacks, and verified loading. The stylistic handling comes from whichever direction was chosen in `styles.md`; no direction brings ready-made components with it. Change the canvas, keep the roles.

## Web

- Width: content column 1200px at most, 24px side margins on phones. Sizes via `clamp()`: display `clamp(40px, 7vw, 112px)`, section heading `clamp(28px, 3vw, 50px)`, body 16-18px.
- Make the first screen one composition in the chosen style: face name, licence, one display line. Do not add a hero image the product does not need.
- Give every band a heading in the heading role, and keep the same spacing scale.
- If there is a dark area, ground and ink are still chosen for the reading task; do not drop in a fixed dark panel.
- Motion under 160ms, colour and opacity only. Respect `prefers-reduced-motion`.
- Accessibility: body at least 4.5:1, focus ring in the accent colour, real `<a>` for links, inputs with associated labels. The layout is flat and the contrast comes from the marks, so check it before delivery.
- Fonts: load from the vendor's official CDN with `display=swap` and a system fallback. Preconnect to `fonts.gstatic.com`. Self-host when the vendor offers woff2; the font is an asset, not a CDN link that can disappear.

## Slides (PPT / Keynote / Google Slides)

- Canvas 1920x1080 (or 1280x720). Margins 96px / 64px. One idea per slide.
- Layouts:
  - **Cover** - index line, brand, the 96-120px display name, description, one rule.
  - **Specimen** - a frame with `Aa` and three glyph cells, run full width.
  - **Weights** - four weight rows, each with a mono marker on the left.
  - **Palette** - a proportion bar with hex and role under each segment. Optional; a palette is not part of the font scheme.
  - **Quote / metric** - one 120px figure, a 12px mono label, and nothing else.
- Keep a footer on every slide: licence left, source right. Size it in the caption or label role.
- When exporting a real `.pptx`, set the face by family name; the audience may not have it installed, so embed the fonts (PowerPoint: File > Options > Save > Embed fonts) or export the slides as images. Google Slides only has the faces in its own library, so when the face is missing, self-host the poster as an image.

## Social cards

- 1200x630 (link previews) or 1080x1350 (portrait). Compress to three blocks: header (index and licence), brand and face name, glyph cells. Code blocks and long recommendations do not survive this size; cut them.
- For a 1080-wide export, the minimum size is 24px. A 9px label that works on a poster is unreadable here.

## Documents and covers

- A4/A3 at 96dpi for screen, 300dpi for print. Margins 12-18mm. The cover takes a display line; section dividers use the heading role at 14px.
- Export Markdown / README headers at 1600px wide and keep the header rule. GitHub renders them on both light and dark grounds, so use the paper mode with an opaque background, not transparency.

## Export

Rasterise the HTML with `scripts/render.sh` (agent-browser). Pass the canvas width the artifact was designed at: 1000 for a poster, 1920 for a slide, 1080 or 1200 for a social card. Rendering a 1920px slide in a 1000px viewport cuts off the right side, and the crop reads as a layout error rather than a wrong export width.

A full-page viewport at 2x comes back tiled by the compositor. The script captures in short slices and stitches them, so it never delivers a collage. Without `magick` it falls back to a full page at 1x and says so on stderr.

PDF: print to PDF at the target page size. Turn off background printing only when the ground colour is purely a mark. Keep the source HTML for each artifact, so a later change can be reproduced.
