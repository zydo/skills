#!/usr/bin/env python3
"""Compare the structure of sibling translated Markdown docs.

Usage: doc_translations.py [REPO_ROOT] [--since REV]   (default: current directory)

Groups docs that share a stem and differ by a language suffix
(`README.md`, `README.en.md`, `README_ZH.md`, `README.es-ES.md`, `guide.zh_CN.md`, ...).
The unsuffixed file is the primary; if there is none, the alphabetically
first variant is. For each translation, reports:
  - a different number of headings at any level,
  - a heading level sequence that diverges (first divergence only),
  - a table with a different row count (tables matched by order),
  - a different number of fenced code blocks.
Output is `file:line: message`. Read-only; exits 0 whether or not anything
is found. Structure only: same structure does not prove same content.
With `--since REV`, compares only groups with a member changed since REV.
"""

import os
import re
import sys
from collections import defaultdict

from _scope import Scope, parse_args

USAGE = "usage: doc_translations.py [REPO_ROOT] [--since REV]"

SKIP_DIRS = {"node_modules", "vendor", "dist", "build", "target", "__pycache__", "venv"}
LANG = re.compile(r"^(?P<stem>.+?)[._](?P<lang>[a-z]{2,3}(?:[-_][A-Za-z]{2,4})?)\.md$", re.IGNORECASE)


def markdown_files(root, scope):
    files = scope.files()
    if files is not None:
        return [f for f in files if f.endswith(".md")]
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
        found += [os.path.relpath(os.path.join(dirpath, n), root) for n in filenames if n.endswith(".md")]
    return found


def structure(path):
    headings, tables, fences = [], [], 0
    in_fence = False
    table = None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for lineno, line in enumerate(fh, 1):
            stripped = line.strip()
            if stripped.startswith(("```", "~~~")):
                if not in_fence:
                    fences += 1
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            m = re.match(r"^(#{1,6})\s+\S", line)
            if m:
                headings.append((len(m.group(1)), lineno, stripped))
            if stripped.startswith("|"):
                if table is None:
                    table = [lineno, 0]
                if not re.fullmatch(r"\|?[\s:|-]+\|?", stripped):
                    table[1] += 1
            elif table is not None:
                tables.append(tuple(table))
                table = None
    if table is not None:
        tables.append(tuple(table))
    return headings, tables, fences


def main():
    root, since = parse_args(sys.argv[1:], USAGE)
    scope = Scope(root, since)
    groups = defaultdict(dict)
    for f in markdown_files(root, scope):
        d, name = os.path.split(f)
        m = LANG.match(name)
        if m:
            groups[(d, m.group("stem"))][m.group("lang")] = f
        else:
            groups[(d, name[:-3])][""] = f
    for rel in sorted(scope.removed):
        directory, filename = os.path.split(rel)
        match = LANG.match(filename)
        if match and (directory, match["stem"]) in groups:
            print(f"{rel}:1: translation removed, check the remaining language variants")
    for key in sorted(groups):
        variants = groups[key]
        if len(variants) < 2 or not any(scope.touches(f) for f in variants.values()):
            continue
        primary_lang = "" if "" in variants else sorted(variants)[0]
        primary = variants[primary_lang]
        ph, pt, pf = structure(os.path.join(root, primary))
        for lang, other in sorted(variants.items()):
            if lang == primary_lang:
                continue
            oh, ot, of = structure(os.path.join(root, other))
            if len(oh) != len(ph):
                print(f"{other}:1: {len(oh)} headings vs {len(ph)} in {primary}")
            for (pl, pln, ptext), (ol, oln, otext) in zip(ph, oh):
                if pl != ol:
                    print(f"{other}:{oln}: heading level diverges here ('{otext}') "
                          f"vs {primary}:{pln} ('{ptext}')")
                    break
            if len(ot) != len(pt):
                print(f"{other}:1: {len(ot)} tables vs {len(pt)} in {primary}")
            for (pln, prows), (oln, orows) in zip(pt, ot):
                if prows != orows:
                    print(f"{other}:{oln}: table has {orows} rows vs {prows} in {primary}:{pln}")
            if of != pf:
                print(f"{other}:1: {of} code blocks vs {pf} in {primary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
