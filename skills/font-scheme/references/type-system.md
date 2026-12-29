# Type system

The type system turns the chosen pairing into rules: what role each piece of text plays, and at what size, line height and tracking that role is set. Write it once and reuse it for every artifact of the same piece of work.

## Roles

| Role | Used for | Notes |
| --- | --- | --- |
| Display | the largest heading or name on a screen or slide | one per screen; may be set tight |
| Heading | section and card headings | two to four steps below display |
| Body | continuous reading | reading size; never below 14px on screen |
| Label | short metadata, tags, scale marks | caps with tracking, or sentence case in the mono |
| Caption | notes, sources, footers | smaller than body, lighter in colour |
| Code / figures | code, data, table numbers | the mono; tabular figures in tables |

Every piece of text has exactly one role. If a role cannot be named for it, it should not be there.

## Size scale

Pick a ratio, derive the steps, then round to the grid in use. Common choices:

- Minor third (1.2): dense interfaces and documents.
- Major third (1.25): most posters and web pages.
- Perfect fourth (1.333): slides and large headlines.

Example, a 1000px-wide poster at ratio 1.333 with 16px body: display 112px, heading 56px, subheading 42px, body 16px, label 11px. Adjust the numbers per medium and keep the steps proportional.

On web and in apps use `clamp()`, so display and headings scale with the viewport while body stays readable:

```css
--size-display: clamp(40px, 7vw, 112px);
--size-heading: clamp(28px, 3.2vw, 56px);
--size-body: 16px; /* 17-18px for long reading */
```

## Line height

- Display: 0.95-1.05. Large Latin display faces take tight leading.
- Heading: 1.1-1.25.
- Latin body: 1.5-1.65, with a measure of 45-75 characters.
- CJK body: 1.6-1.85. Han characters are square and need more leading than Latin.
- Mixed Latin and CJK lines: take the larger value.

## Tracking

- Latin display: slightly negative, roughly -0.01em to -0.04em, more negative as the size grows. Check that letters are not touching.
- Latin body: 0.
- Caps labels: positive, roughly 0.08em to 0.2em. Pull back a little as the label gets longer.
- CJK: keep 0. Do not apply negative tracking to Han characters, and do not carry caps-label tracking over to a CJK label.

## Weight

- Two or three weights per piece of work. Most designs need a regular, a medium or semibold for emphasis, and a bold for display.
- Weight only carries hierarchy when the sizes are close. Use size first, weight second.

## Colour and contrast

- Body text at least 4.5:1 against its ground. Large display text at least 3:1.
- Light text (captions, labels) still needs 4.5:1 when it is at body size.
- Do not mark a role by colour alone; pair it with size, weight or case.

## Fallback stacks

Write a stack per role, and include the CJK fallback:

```css
--font-display: 'Family Name', system-ui, sans-serif;
--font-text: 'Family Name', 'PingFang SC', 'Noto Sans SC', system-ui, sans-serif;
--font-mono: 'Family Mono', ui-monospace, 'SF Mono', Menlo, 'PingFang SC', monospace;
```

The CJK face goes after the Latin face, so Latin uses the designed face and Han characters fall to the CJK face.

## Loading

- Load only the weights and axes the design uses.
- Use `font-display: swap`, so text stays visible while the face loads.
- In production self-host woff2 where the licence allows it; otherwise preconnect to the CDN.
- For each required family, style and weight, call `document.fonts.load` with
  representative text. Require a matching loaded face for each webfont.
  `document.fonts.status` can read `loaded` after a failed download.
- `scripts/render.sh` checks the first family of visible text nodes before
  capture. Treat warnings as unverified previews. Inspect rendered glyphs
  and actual fonts in browser tools, including mixed scripts, fallback runs,
  generated content and system fonts.

## Rhythm

One spacing scale per piece of work, for example 8, 12, 16, 24, 32, 48, 64. Section gaps and padding come off the scale, never from an arbitrary value. Rhythm is what makes separate artifacts look like one family.
