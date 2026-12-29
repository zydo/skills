# Font selection

## 1. Shortlist candidates

Use the catalogue as a starting point. Record the actual source, build
identifier and accompanying licence for each font file in the project.
Check the terms for the intended use and distribution.

| Family | Shipped by | Where it runs | Licence | Source |
| --- | --- | --- | --- | --- |
| IBM Plex Sans / Serif / Mono / Condensed, and Sans JP, KR, SC, TC, Arabic, Devanagari, Thai, Hebrew | IBM | IBM's own products and sites | SIL OFL 1.1 | github.com/IBM/plex |
| Inter / Inter Tight | Rasmus Andersson | the de-facto product-UI face across the industry | SIL OFL 1.1 | github.com/rsms/inter |
| Geist / Geist Mono | Vercel | Vercel's site and dashboard | SIL OFL 1.1 | github.com/vercel/geist-font |
| Mona Sans / Hubot Sans | GitHub | GitHub's brand and product | SIL OFL 1.1 | github.com/github/mona-sans |
| Roboto (older repository) | Google | Android | Apache 2.0 | [googlefonts/roboto](https://raw.githubusercontent.com/googlefonts/roboto/main/LICENSE) |
| Roboto, Mono, Serif and Condensed | Google | Google Fonts | SIL OFL 1.1 | [Roboto](https://raw.githubusercontent.com/google/fonts/main/ofl/roboto/OFL.txt), [Mono](https://raw.githubusercontent.com/google/fonts/main/ofl/robotomono/OFL.txt), [Serif](https://raw.githubusercontent.com/google/fonts/main/ofl/robotoserif/OFL.txt), [Condensed](https://raw.githubusercontent.com/google/fonts/main/ofl/robotocondensed/OFL.txt) |
| Roboto Flex | Google | Variable font | SIL OFL 1.1 | [Roboto Flex](https://raw.githubusercontent.com/googlefonts/roboto-flex/main/OFL.txt) |
| Google Sans | Google | Google Fonts | SIL OFL 1.1 | [Google Sans](https://raw.githubusercontent.com/google/fonts/main/ofl/googlesans/OFL.txt) |
| Noto Sans / Serif, and the per-script and CJK cuts | Google | pan-Unicode coverage on Android and ChromeOS | SIL OFL 1.1 | notofonts.github.io |
| Source Sans 3 / Source Serif 4 / Source Code Pro | Adobe | Adobe's open type programme | SIL OFL 1.1, Reserved Font Name "Source" | github.com/adobe-fonts |
| Source Han Sans / Serif, same fonts as Noto Sans / Serif CJK | Adobe with Google | the default open CJK face | SIL OFL 1.1, Reserved Font Name "Source" | github.com/adobe-fonts/source-han-sans |
| Fira Sans / Mono / Code | Mozilla with Telefónica | Firefox OS, then developer tooling everywhere | SIL OFL 1.1 | github.com/mozilla/Fira |
| Red Hat Display / Text / Mono | Red Hat | Red Hat's brand | SIL OFL 1.1 | github.com/RedHatOfficial/RedHatFont |
| JetBrains Mono | JetBrains | the IDE default | SIL OFL 1.1 | github.com/JetBrains/JetBrainsMono |
| Cascadia Code / Mono | Microsoft | Windows Terminal, and widely in editors | SIL OFL 1.1, Reserved Font Name | github.com/microsoft/cascadia-code |
| Intel One Mono | Intel | Intel's developer material | SIL OFL 1.1 | github.com/intel/intel-one-mono |
| Public Sans | US General Services Administration | US federal government sites | SIL OFL 1.1 fork of Libre Franklin, GSA's changes CC0 | github.com/uswds/public-sans |
| Atkinson Hyperlegible | Braille Institute | low-vision reading | SIL OFL 1.1 | Google Fonts |

One caveat inside the list: **Ubuntu / Ubuntu Sans / Ubuntu Mono** ship under Canonical's own Ubuntu Font Licence 1.0, not the OFL. It is a libre licence, but it is a different document with its own naming and embedding clauses. Read it before reaching for it, or pick an OFL face instead.

## 2. Check similarly named and vendor fonts

Google Sans and Product Sans are different families. The linked Google Sans
licence describes that distribution only. Check Product Sans separately.
Likewise, a system installation or free download of a brand face does not
establish redistribution rights. Verify the actual terms for the selected
file. When a named face is unavailable, flag the gap and propose an open
alternative. Preserve the requested face unless substitution is allowed.

**"Free for commercial use" is not open.** MiSans from Xiaomi and HarmonyOS Sans from Huawei ship under the vendor's own agreement, not the OFL: royalty-free but revocable, with attribution and redistribution conditions attached. Accepting one is a deliberate decision after reading the agreement, never a default. For CJK the open default is Source Han / Noto CJK.

**The OFL has small print too, and it is short.** A modified build must be renamed if the family carries a Reserved Font Name; the font may not be sold on its own; and the licence travels with any file redistributed, so a self-hosted woff2 ships the licence file beside it.

## 3. Licence

- Prefer SIL Open Font License 1.1, Apache 2.0, or another permissive open licence. Record the exact name and version.
- Check the licence covers the intended use: commercial products, embedding in an app, redistribution as a web font, and the Reserved Font Name clause.
- If the licence is unclear, or this is a commercial face with a free tier, stop and say so. Do not guess.

## 4. Official source

The file delivered or loaded has to come from the official source:

- **Google Fonts**: the family CSS from `fonts.googleapis.com`, requesting only the weights and axes used.
- **Vendor CSS or woff2**: from the foundry's own site or repository (IBM Plex, Mozilla, Vercel Geist). In production prefer a self-hosted woff2, so the type does not depend on a third-party CDN staying up.
- **Source repository**: the upstream repository holding the font files and the licence. The credit line names its path.

No random mirrors, and no face reconstructed by eye from a screenshot.

## 5. Weights and variable axes

- Find out whether the family is static (one file per weight) or variable (one file across a range, e.g. `100..900`). A variable font is smaller across several weights and reaches weights the static files do not have.
- List the weights the design actually uses before loading. Loading more wastes bytes; loading fewer forces faux bold.
- Record the other axes (width, optical size, slant) and whether the design uses them.

## 6. Writing systems and language coverage

- Latin: check the characters needed, including figures, punctuation and accented letters.
- CJK: many Latin-first families have no Han characters at all. Arrange an explicit fallback (`PingFang SC`, `Noto Sans SC`, `Source Han Sans`) and check its licence the same way.
- Mixed setting: check that the Latin and CJK faces have comparable x-height and weight; if they are far apart, give the mixed line a deliberate size difference.
- Figures: for tables, check the face has tabular figures.

## 7. Fitness for the role

Decide what each face is for before picking it:

| Role | What to look for | Usual choice |
| --- | --- | --- |
| Display | character at large sizes; distinctive letterforms | grotesque, high-contrast serif, geometric sans |
| Text | readable at 14-18px; open apertures; still solid when small | a text sans or serif, often the same family as the display face |
| Mono | metadata, labels, code; fixed width; 0 and 1 clearly apart | the matching mono from the same foundry wherever possible |

## 8. Pairing

- The same family for display and text is the safest pairing; the contrast comes from weight and size.
- When two families are right, it is because they do different jobs: a display serif against a neutral sans, or a grotesque against a humanist text face. Pair on structural contrast (serif against sans, geometric against humanist), not on similarity.
- Three is the ceiling. The mono counts as the third only when it has work to do: labels, code, figures.
- Check the pairing at real sizes: set one heading, one paragraph, one label, and look at them together.

## 9. Features worth naming

When describing a face, name specific letterforms that can be checked in the specimen:

- whether `G` has a spur; whether `a` is double-storey or single-storey;
- whether zero is slashed, dotted or plain;
- whether the tail of `l` or `t` is curved or straight;
- terminal shapes (flat, angled, round) and stroke contrast.

Words like "clean" and "modern" say nothing about a face.

## 10. Record the facts

Keep a short record per face: name, foundry, licence and version, source URL or repository path, the file or CSS address, the weights used, the axes, the CJK fallback, and the letterform features that were checked. Include the record in the report. Place any required notices with the files and use visible credits where the brief calls for them.
