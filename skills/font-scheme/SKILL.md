---
name: font-scheme
description: Choose and pair open-source typefaces, design a type scale, verify font licensing and loading, or create a type specimen for web, print, apps or slides. Use when typography is a requested deliverable. Skip incidental styling in general UI or layout work.
metadata:
  version: "0.1.1"
---

# Open-source font scheme

Start with the brief. Keep the user's medium, layout, brand constraints and
named faces. Change only the typography in scope.

- For selection and licensing, consult [font selection](references/font-selection.md).
- For roles, sizing, loading and fallbacks, consult [the type system](references/type-system.md).
- For a new visual direction, see [styles](references/styles.md).
- For medium-specific checks and specimen examples, see [other formats](references/other-formats.md).

## Core rules

1. **Choose for the content.** Start with the requested face or shortlist open families with appropriate coverage, legibility and tone.
2. **Verify the selected build.** Record the source, version, licence, intended use, weights and writing systems. Different releases can carry different licences.
3. **Preserve the requested face.** If the source, rights or coverage are unclear, explain the gap. Offer named alternatives and use one only when the brief allows substitution.
4. **Roles first, sizes second.** Each piece of text has exactly one role: display, heading, body, label, caption, code or figure. Size, line height and tracking come from the role, not from feel, element by element.
5. **Two or three faces at most.** One display, one text (often the same family), plus one mono for labels and code when there is mono work to do. Do not set labels in the display face.
6. **Give CJK its own stack.** Add a fallback that can show the characters (`PingFang SC`, `Noto Sans SC`, `Source Han Sans`), and set CJK line height and tracking separately. A mono stack with no CJK face turns Chinese into boxes.
7. **Verify the rendered type.** Check family, weight, style and representative glyphs in the final format. Treat missing or substituted faces as unverified.
8. **Ground colour follows the reading task.** Paper or ink, chosen for the face and the reading task. A brand colour is data about the brand; do not flood the page with it just because the brand uses it.
9. **Only show characters the face really contains.** A specimen covers case, accents, figures, punctuation and the writing systems it supports. If a script is not in the face, switch to an open face that has it and say so; do not let a fallback stand in. Write each language its own content instead of translating one passage several times.

## Workflow

1. Identify the audience, languages, dimensions and existing type roles. Use an existing direction when supplied.
2. Choose the faces and fallbacks. Check the actual files and how they will be delivered.
3. Set size, line height and tracking by role. Adapt the scale to each medium and viewing distance. Use specimen layouts only for specimens.
4. For HTML, run `scripts/render.sh out.html out.png <width>` and review any warnings. Inspect the rendered fonts in the browser for mixed scripts, missing glyphs and synthetic weights. A successful load alone cannot prove glyph coverage.
5. For slides, documents or print, render the actual deliverable in its target application. Inspect wrapping, clipping, font substitution and legibility at the intended size.
6. Report the sources and licences checked, which outputs were rendered and which faces or exports remain unverified.

## Delivery checks

- Match any credit line to the selected build. Include required notices with redistributed files.
- Check web layouts at 390px and 1280px, keyboard focus and body text contrast of at least 4.5:1.
- Check that labels clear rules, diacritics fit and each script uses the intended glyphs.
- If a specimen includes colour proportions, verify they reflect usage and total 100%.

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
