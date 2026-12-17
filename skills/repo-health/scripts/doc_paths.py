#!/usr/bin/env python3
"""Report doc paths, links and anchors in Markdown that do not resolve.

Usage: doc_paths.py [REPO_ROOT] [--since REV]   (default: current directory)

Scans every tracked *.md and *.mdx file (git ls-files, falling back to a walk
that skips hidden and vendored directories) for two kinds of reference.

Code spans that look like file or directory paths, resolved relative to the
doc's own directory, each directory above it, and the repo root (a doc nested
in a package or skill names paths from that package's root). A bare file name
(no slash) found nowhere in the tree is reported once per doc, with every
line it appears on: these are mostly files the program creates at run time
(see false-positives FP8), so they follow that doc's slash paths.

Links: inline links and images, reference definitions, and `href`/`src`
attributes of HTML tags. Relative targets resolve from the doc's directory
and `/`-rooted ones from the repo root, as on a Git host. A target without an
extension also matches `<target>.md`, `<target>/index.md` or
`<target>/README.md`, and `x.html` matches `x.md`, as docs-site generators
build them. A `#fragment` into a Markdown file must match one of its heading
anchors (GitHub's slug rules, with `-1`, `-2` for repeated headings), an
explicit `{#id}`, or an HTML `id`/`name` attribute.

Prints `doc:line: message` for each reference that does not resolve. With
`--since REV`, keeps only references in docs changed since REV, to paths
deleted or renamed since REV, or (for anchors) into docs changed since REV.
Read-only; exits 0 whether or not anything is found.

Heuristic: candidates are hints, not findings. URLs, globs, placeholders,
absolute paths and routes, dotted identifiers and bare words are skipped in
code spans. Fenced code blocks are skipped by both checks, and inline code
spans by the link check, because those are usually commands or example
output. Links that leave the scanned root are not checked.
"""


import glob
import os
import re
import subprocess
import sys
from urllib.parse import unquote

from _scope import Scope, parse_args

USAGE = "usage: doc_paths.py [REPO_ROOT] [--since REV]"

SKIP_DIRS = {"node_modules", "vendor", "dist", "build", "target", "__pycache__", "venv"}
CODE_SPAN = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
# Reject anything with spaces, URL schemes, globs, placeholders, variables,
# option flags, absolute or home paths (routes and machine paths).
BAD = re.compile(r"[\s*?<>{}$|=…]|://|^-|^~|^@|^/|\.\.\.")
# File extensions common enough that `name.ext` is almost always a file and
# not a dotted identifier such as `module.attr` or `table.column`.
FILE_EXTS = {
    "c", "cc", "cfg", "cjs", "conf", "cpp", "cs", "css", "csv", "env", "go",
    "gradle", "h", "hpp", "html", "ini", "java", "js", "json", "jsx", "kt",
    "lock", "md", "mjs", "php", "proto", "py", "rb", "rs", "scss", "sh", "sql",
    "svg", "swift", "tf", "toml", "ts", "tsx", "txt", "xml", "yaml", "yml",
}


def has_file_ext(token):
    name = token.rstrip("/").rsplit("/", 1)[-1]
    stem, dot, ext = name.rpartition(".")
    return bool(dot and stem and ext.lower() in FILE_EXTS)


def tracked_markdown(root):
    try:
        out = subprocess.run(
            ["git", "-C", root, "ls-files", "-z", "--", "*.md", "*.mdx", "*.markdown"],
            capture_output=True, check=True, timeout=60,
        ).stdout.decode()
        files = [f for f in out.split("\0") if f]
        if files:
            return files
    except (OSError, subprocess.SubprocessError):
        pass
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
        for name in filenames:
            if name.endswith((".md", ".mdx", ".markdown")):
                found.append(os.path.relpath(os.path.join(dirpath, name), root))
    return found


def looks_like_path(token):
    token = token.strip().rstrip(".,;:")
    if not token or BAD.search(token):
        return None
    # Strip a trailing :line or :line:col reference.
    token = re.sub(r":\d+(:\d+)?$", "", token)
    # Strip a symbol suffix like path.py::name.
    token = token.split("::", 1)[0]
    if "/" in token:
        # `host.tld/x` is a registry or domain reference, not a repo path.
        head = token.split("/", 1)[0]
        if "." in head and head not in (".", ".."):
            return None
        # `org/image:tag` is a container image reference.
        if re.search(r":[\w.-]+$", token.rsplit("/", 1)[-1]):
            return None
        return token
    return token if has_file_ext(token) else None


def missing(path, doc_dir, root):
    """True when `path` plausibly names a repo location that does not exist."""
    bases = [doc_dir]
    while os.path.abspath(bases[-1]) != os.path.abspath(root) and os.path.dirname(bases[-1]) != bases[-1]:
        bases.append(os.path.dirname(bases[-1]))
    if os.path.abspath(bases[-1]) != os.path.abspath(root):
        bases.append(root)
    if any(os.path.exists(os.path.join(b, path)) for b in bases):
        return False
    if "/" not in path:
        # A bare file name may live anywhere in the tree.
        return not basename_exists(root, path)
    # `dir/README` style shorthand for `dir/README.md` or similar.
    if any(glob.glob(glob.escape(os.path.join(b, path.rstrip("/"))) + ".*") for b in bases):
        return False
    # Only report slash paths whose first segment is a real directory: that
    # is a claim about the repo. Otherwise it is likely an identifier
    # (`owner/name`) or an example of external data layout. This misses
    # docs that name a directory that was deleted outright; check those by
    # hand when a top-level directory was removed.
    head = path.split("/", 1)[0]
    return any(os.path.isdir(os.path.join(b, head)) for b in bases)



# Links: `[text](dest "title")`, `![alt](<dest>)`, `[ref]: dest`, and HTML
# `href="..."` / `src="..."`.
INLINE_LINK = re.compile(r"!?\[(?:[^\[\]]|\[[^\]]*\])*\]\(\s*(<[^>\n]*>|[^)\s]+)(?:\s+[\"'(][^)]*)?\)")
REF_DEF = re.compile(r"^\s{0,3}\[(?!\^)[^\]]+\]:\s*(<[^>\n]*>|\S+)")
HTML_ATTR = re.compile(r"""<[a-zA-Z][^>]*?\s(?:href|src)\s*=\s*["']([^"']+)["']""")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:|^//")
MD_EXTS = (".md", ".mdx", ".markdown")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
SETEXT = re.compile(r"^\s{0,3}(=+|-+)\s*$")
EXPLICIT_ID = re.compile(r"\{\s*#([^\s}]+)[^}]*\}\s*$")
HTML_ID = re.compile(r"""<[a-zA-Z][^>]*?\s(?:id|name)\s*=\s*["']([^"']+)["']""")


def link_targets(line):
    text = CODE_SPAN.sub("", line)
    for pattern in (INLINE_LINK, REF_DEF, HTML_ATTR):
        for match in pattern.finditer(text):
            dest = match.group(1).strip()
            if dest.startswith("<") and dest.endswith(">"):
                dest = dest[1:-1].strip()
            yield dest


def slug(text):
    """GitHub-style heading anchor (before duplicate suffixes)."""
    text = EXPLICIT_ID.sub("", text)
    # HTML tags are markup outside code spans and literal text inside them.
    parts = re.split(r"(`[^`]*`)", text)
    text = "".join(p if p.startswith("`") else re.sub(r"<[^>]+>", "", p) for p in parts)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("`", "").replace("*", "").strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


_anchors = {}


def anchors(path):
    """Every anchor a Markdown file defines, lower-cased."""
    if path in _anchors:
        return _anchors[path]
    found, seen = set(), {}
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            lines = fh.read().splitlines()
    except OSError:
        lines = []
    in_fence = False
    prev = ""
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            prev = ""
            continue
        if in_fence:
            continue
        heading = None
        m = HEADING.match(line)
        if m:
            heading = m.group(2)
        elif SETEXT.match(line) and prev.strip() and not prev.lstrip().startswith(("-", "*", "|", ">")):
            heading = prev.strip()
        if heading is not None:
            explicit = EXPLICIT_ID.search(heading)
            if explicit:
                found.add(explicit.group(1).lower())
            base = slug(heading)
            n = seen.get(base, 0)
            seen[base] = n + 1
            found.add(base if n == 0 else f"{base}-{n}")
        for m in HTML_ID.finditer(line):
            found.add(m.group(1).lower())
        prev = line
    _anchors[path] = found
    return found


def resolve_link(dest, doc_path, root):
    """Return (status, target): status is 'ok', 'skip', 'missing' or 'anchor'."""
    if not dest or SCHEME.match(dest):
        return "skip", None
    path, _, frag = dest.partition("#")
    path = unquote(path.split("?", 1)[0])
    frag = unquote(frag)
    if not path:
        target = doc_path
    else:
        base = root if path.startswith("/") else os.path.dirname(doc_path)
        target = os.path.normpath(os.path.join(base, path.lstrip("/")))
        if os.path.relpath(target, root).startswith(".."):
            return "skip", None
        if not os.path.exists(target):
            stem, ext = os.path.splitext(target)
            options = [stem + e for e in MD_EXTS] if ext == ".html" else []
            if not ext:
                options += [target + e for e in MD_EXTS]
                options += [os.path.join(target, n) for n in ("index.md", "README.md")]
            target = next((o for o in options if os.path.exists(o)), None)
            if target is None:
                return "missing", None
    if frag and target.endswith(MD_EXTS) and os.path.isfile(target):
        if re.fullmatch(r"L\d+(-L\d+)?", frag):
            return "ok", target
        if frag.lower() not in anchors(target):
            return "anchor", target
    return "ok", target


def main():
    root, since = parse_args(sys.argv[1:], USAGE)
    scope = Scope(root, since)
    for doc in sorted(tracked_markdown(root)):
        doc_path = os.path.join(root, doc)
        doc_dir = os.path.dirname(doc_path)
        try:
            with open(doc_path, encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except OSError:
            continue
        in_doc = scope.touches(doc)
        in_fence = False
        bare = {}
        for lineno, line in enumerate(lines, 1):
            if line.lstrip().startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for match in CODE_SPAN.finditer(line):
                path = looks_like_path(match.group(1))
                if path and missing(path, doc_dir, root) and (in_doc or scope.lost(path)):
                    if "/" in path:
                        print(f"{doc}:{lineno}: path `{path}` not found")
                    else:
                        bare.setdefault(path, []).append(lineno)
            for dest in link_targets(line):
                status, target = resolve_link(dest, doc_path, root)
                if status == "missing":
                    rel = os.path.relpath(
                        os.path.normpath(os.path.join(
                            root if dest.startswith("/") else doc_dir,
                            unquote(dest.split("#", 1)[0].split("?", 1)[0]).lstrip("/"))),
                        root)
                    if in_doc or scope.lost(rel):
                        print(f"{doc}:{lineno}: link `{dest}` target not found")
                elif status == "anchor":
                    rel = os.path.relpath(target, root)
                    if in_doc or scope.touches(rel):
                        where = "this doc" if target == doc_path else rel
                        print(f"{doc}:{lineno}: link `{dest}` anchor not found in {where}")
        for name, linenos in bare.items():
            # Usually a runtime output or an example file name.
            more = f" (also lines {', '.join(map(str, linenos[1:]))})" if len(linenos) > 1 else ""
            print(f"{doc}:{linenos[0]}: bare name `{name}` not found anywhere{more}")
    return 0


_basenames = None


def basename_exists(root, name):
    global _basenames
    if _basenames is None:
        _basenames = set()
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d != ".git" and d not in SKIP_DIRS]
            _basenames.update(filenames)
            _basenames.update(dirnames)
    return name in _basenames


if __name__ == "__main__":
    sys.exit(main())
