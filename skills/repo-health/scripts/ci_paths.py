#!/usr/bin/env python3
"""Report repo paths in CI config that match no tracked file.

Usage: ci_paths.py [REPO_ROOT] [--since REV]   (default: current directory)

Scans tracked CI files (.github/workflows, .buildkite, .gitlab-ci*, .circleci,
azure-pipelines*, .drone*, Jenkinsfile-adjacent YAML) for YAML list items
that are a single path-like token: change-detection filters such as
`paths:`, `source_file_dependencies:`, `changes:` and `only_if` lists. A path
counts as live when any tracked file equals it or starts with it (these
filters match by prefix) or matches it as a glob (`**/` may match zero
directories, as in GitHub Actions). Also checks the arguments of
`hashFiles(...)` in cache `key:` lines: a missing file there is skipped
silently, so the cache stops tracking it. Prints `file:line: message` for
each dead entry. With `--since REV`, keeps entries in CI files changed since
REV and entries naming a path deleted or renamed since REV. Read-only; exits
0 whether or not anything is found.

A dead filter entry is silent: the step simply stops triggering when the
file it meant changes. Copies of a step (per-platform mirrors) often miss
the rename the original got, so check every copy.
"""

import fnmatch
import os
import re
import subprocess
import sys

from _scope import Scope, parse_args

USAGE = "usage: ci_paths.py [REPO_ROOT] [--since REV]"
CI_PREFIXES = (".github/workflows/", ".buildkite/", ".circleci/", ".gitlab/")
CI_NAMES = re.compile(r"^(\.gitlab-ci|azure-pipelines|\.drone|bitbucket-pipelines)[^/]*\.ya?ml$")
ITEM = re.compile(r"""^\s*-\s+["']?(!?)([A-Za-z0-9_.*][A-Za-z0-9_./*-]*)["']?\s*(#.*)?$""")
HASH_KEY = re.compile(r"^\s*key:.*hashFiles\(")
HASH_ARGS = re.compile(r"hashFiles\(([^)]*)\)")
ROOT_FILE_EXTS = {"html", "json", "toml", "yaml", "yml", "ts", "tsx", "js",
                  "mjs", "cjs", "css", "lock", "md", "sh", "py"}


def tracked(root):
    try:
        out = subprocess.run(
            ["git", "-C", root, "ls-files", "-z"], capture_output=True, check=True, timeout=60
        ).stdout.decode()
    except (OSError, subprocess.SubprocessError):
        return None
    # Git still lists unstaged deletions; inspect the current working tree.
    return [f for f in out.split("\0") if f and os.path.lexists(os.path.join(root, f))]


def glob_live(path, files):
    # `**/` matches zero or more directories in GitHub Actions; fnmatch needs one.
    pats = {path, path.replace("**/", "")}
    return any(fnmatch.fnmatch(f, p) for f in files for p in pats)


def claims_repo_path(path, top):
    """Only tokens that claim a repo location: first segment is a real
    top-level entry, and it is a path, not a bare word."""
    head = path.split("/", 1)[0]
    if "/" not in path and "." not in path:
        return False
    # A whole top-level directory can be gone (moved out of the root); keep
    # slash paths that read as files or directories. Globs under a missing
    # root are build outputs (artifact paths), not filters.
    root_file = "/" not in path and path.rsplit(".", 1)[-1] in ROOT_FILE_EXTS
    return head in top or ("*" not in path and (
        root_file or path.endswith("/") or re.search(r"/[^/]+\.[A-Za-z0-9]+$", path)
    ))


def candidates(line):
    m = ITEM.match(line)
    if m:
        yield m.group(2), "path"
    if HASH_KEY.match(line):
        for args in HASH_ARGS.findall(line):
            for arg in re.findall(r"""'([^'!][^']*)'""", args):
                yield arg, "hashFiles path"


def main():
    root, since = parse_args(sys.argv[1:], USAGE)
    scope = Scope(root, since)
    files = tracked(root)
    if files is None:
        print("ci_paths.py: skipped: Git tracked paths are unavailable; inspect CI files manually", file=sys.stderr)
        return 0
    top = {f.split("/", 1)[0] for f in files}
    ci = [
        f for f in files
        if f.endswith((".yml", ".yaml"))
        and os.path.isfile(os.path.join(root, f))
        and (f.startswith(CI_PREFIXES) or CI_NAMES.match(f))
    ]
    for cfg in sorted(ci):
        in_cfg = scope.touches(cfg)
        with open(os.path.join(root, cfg), encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                for path, kind in candidates(line):
                    if not claims_repo_path(path, top):
                        continue
                    if "*" in path:
                        live = glob_live(path, files)
                    else:
                        live = any(f.startswith(path) for f in files)
                    if not live and (in_cfg or scope.lost(path.split("*", 1)[0])):
                        print(f"{cfg}:{lineno}: {kind} `{path}` matches no tracked file")
    return 0


if __name__ == "__main__":
    sys.exit(main())
