#!/usr/bin/env python3
"""Report code-formatted paths in Markdown docs that do not exist in the tree.

Usage: doc_paths.py [REPO_ROOT]   (default: current directory)

Scans every tracked *.md and *.mdx file (git ls-files, falling back to a walk that
skips hidden and vendored directories) for inline code spans that look like
file or directory paths, and resolves each one relative to the doc's own
directory, each directory above it, and the repo root (a doc nested in a
package or skill names paths from that package's root). Prints
`doc:line: message` for each path found in none of them. A bare file name
(no slash) found nowhere in the tree is reported once per doc, with every
line it appears on: these are mostly files the program creates at run time
(see false-positives FP8), so they follow that doc's slash paths. Read-only;
exits 0 whether or not anything is found.

Heuristic: candidates are hints, not findings. URLs, globs, placeholders,
absolute paths and routes, dotted identifiers and bare words are skipped; a
path inside a fenced code block is ignored because those are usually
commands or example output.
"""

import glob
import os
import re
import subprocess
import sys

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


def main():
    root = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    for doc in sorted(tracked_markdown(root)):
        doc_dir = os.path.dirname(os.path.join(root, doc))
        try:
            with open(os.path.join(root, doc), encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()
        except OSError:
            continue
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
                if path and missing(path, doc_dir, root):
                    if "/" in path:
                        print(f"{doc}:{lineno}: path `{path}` not found")
                    else:
                        bare.setdefault(path, []).append(lineno)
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
