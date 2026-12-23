---
name: font-scheme
description: Design an open-source font scheme for one piece of work, in any style and for any medium (poster, web page, app, slide deck, social card, document, cover). Starts from typefaces that large companies ship in their own products and release under an open licence - IBM Plex, Inter, Geist, Mona Sans, Roboto, Noto, Source Sans and Source Han, Fira, Red Hat, JetBrains Mono, Cascadia Code - so commercial use, embedding and web serving are settled before any design happens. Covers licence and source verification, display/text/mono pairing, a size system built on roles, loading and fallback stacks, and specimen sheets. Use when the user mentions font selection, font pairing, a type specimen, a brand typeface, open-source fonts, a font poster, a type scale or a typographic style, or asks for a piece of work built around a typeface. Not responsible for interface or page structure beyond type.
metadata:
  version: "0.1.1"
---

# Open-source font scheme

This skill designs the type for one piece of work: which open-source faces, how they pair, how the sizes are organised, how they load, and how that is verified. Any style, any medium. It is not whole-page UI design: use other tools for components and page structure, and this one for type decisions. There is no default style, and no template that belongs to one style.

The shortlist starts with faces that a large company ships in its own products and releases under an open licence: IBM Plex, Inter, Geist, Mona Sans, Roboto, Noto, Source Sans and Source Han, Fira, Red Hat, JetBrains Mono, Cascadia Code, Intel One Mono, Public Sans. They are drawn for product use at scale, maintained and versioned in public, and released under SIL OFL 1.1 or Apache 2.0, so commercial use, embedding and self-hosting are settled before the design starts. The catalogue, and the look-alikes that are not open, are in [references/font-selection.md](references/font-selection.md).

Read [references/font-selection.md](references/font-selection.md) before picking faces. Read [references/type-system.md](references/type-system.md) before setting sizes and roles. Read [references/styles.md](references/styles.md) to pick a style direction; the directions rank equally, pick by content and face, with none assumed. Read [references/other-formats.md](references/other-formats.md) when the canvas is not a single specimen page.

## Core rules

1. **Pick a face a large company ships, under an open licence.** Start from the catalogue in `references/font-selection.md`: a face shipped in a real product has the weights, the hinting and the script coverage that product work needs, and an open licence means commercial use, embedding and self-hosting need no permission. Go outside the catalogue only for a stated reason, and verify the licence the same way.
2. **Verify the face before designing with it.** Check the licence (usually SIL OFL 1.1), the official source, and whether it has the weights and writing systems the work needs. A specimen that cannot load its own face is a factual error.
3. **Never quietly substitute a look-alike.** If the real face cannot load, say so and stop, or switch to a face you name and justify. "Free for commercial use" under a vendor's own agreement is not the same as open: read it before accepting it.
4. **Roles first, sizes second.** Each piece of text has exactly one role: display, heading, body, label, caption, code or figure. Size, line height and tracking come from the role, not from feel, element by element.
5. **Two or three faces at most.** One display, one text (often the same family), plus one mono for labels and code when there is mono work to do. Do not set labels in the display face.
6. **Give CJK its own stack.** Add a fallback that can show the characters (`PingFang SC`, `Noto Sans SC`, `Source Han Sans`), and set CJK line height and tracking separately. A mono stack with no CJK face turns Chinese into boxes.
7. **Verify it actually loaded.** Confirm `document.fonts.status === 'loaded'` before a screenshot or delivery. A fallback face in the rendered image is a defect.
8. **Ground colour follows the reading task.** Paper or ink, chosen for the face and the reading task. A brand colour is data about the brand; do not flood the page with it just because the brand uses it.
9. **Only show characters the face really contains.** A specimen covers case, accents, figures, punctuation and the writing systems it supports. If a script is not in the face, switch to an open face that has it and say so; do not let a fallback stand in. Write each language its own content instead of translating one passage several times.

## Workflow

1. **Brief.** Medium, canvas size, readers, languages (Latin only, CJK, mixed), tone, and brand constraints.
2. **Pick a style direction**, per `references/styles.md`. If the user named a face, keep it and pick a direction that suits it.
3. **Pick faces**, per `references/font-selection.md`: start from the catalogue, then licence, source, weights, variable axes, CJK coverage, pairing.
4. **Set the type system**, per `references/type-system.md`: roles, size scale, line height, tracking, fallbacks.
5. **Build the artifacts.** Put the roles and sizes on the target canvas in the chosen style. A poster, a web page and a slide deck follow the same rules at different sizes (see `references/other-formats.md`). Do not drop in a ready-made layout and call it a style.
6. **Render and look.** `scripts/render.sh out.html out.png <width>`, then read the image. Confirm the display face rendered, labels do not collide with rules, and CJK is not boxes.
7. **Report** which artifacts were render-checked, which are HTML only, and which faces were verified against their official source.

## Hard output rules

- The licence line must match the real licence. Credit the face's source, not a template.
- If a colour palette is shown, the shares must reflect real usage and add to 100. A palette records the brand, is optional, and is not part of the font scheme.
- Web output: check 390px and 1280px, keyboard focus, and body contrast of at least 4.5:1.
- Across the artifacts of one piece of work, keep the size and spacing scale identical.

## Verification

- Render at the target width and read the image, not only the HTML.
- Confirm the web fonts loaded; `render.sh` warns when they did not.
- Confirm CJK labels show characters, not boxes.
- If there is a palette, confirm the shares add to 100.

<!-- BEGIN SHARED: continuous-improvement -->
## Continuous improvement

Finish the task first. Skip feedback in unattended runs or when the user
requires an exact output format. Collect no telemetry.

Only raise a reproducible problem in this skill or a verified improvement
that would help others. Skip trivial edits and project-specific preferences.
For suspected vulnerabilities, suggest private reporting and stop.

Briefly explain the evidence and proposed change. Ask once for explicit
permission to open a pull request for a tested fix or an issue for an
unresolved problem at https://github.com/zydo/skills.
Respect a refusal. Permission for the task does not cover a contribution.

Only after approval, verify the destination and check the latest code,
existing reports and contribution rules. Stop if already addressed.
Test fixes in an isolated checkout. Share only minimal, sanitized examples.
Exclude secrets, private code, local paths and conversation history.
If the destination, scope or submission type changes, obtain fresh approval.
<!-- END SHARED: continuous-improvement -->
