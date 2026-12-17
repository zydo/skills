#!/usr/bin/env python3
"""Compare environment variables the code reads with the ones it documents.

Usage: env_vars.py [REPO_ROOT] [--since REV]   (default: current directory)

Readers: literal names passed to the usual environment accessors in tracked
source files (Python `os.environ[...]`/`.get`/`os.getenv`, JS/TS
`process.env.X`/`import.meta.env.X`, Go `os.Getenv`/`os.LookupEnv`, Rust
`env::var`/`env!`/`option_env!`, Ruby `ENV[...]`/`ENV.fetch`, Java
`System.getenv`, PHP `getenv`/`$_ENV`, C# `GetEnvironmentVariable`, shell
`${X:-...}`/`${X:=...}`/`${X:?...}`/`${X-...}`).

Templates: env example files (`.env.example`, `.env.sample`,
`.env.template`, `*.env.example`, `env.example`, ...). Plumbing: compose
files, Dockerfiles, CI workflows and Kubernetes or Helm manifests, which set
or pass variables on. Docs: Markdown code spans holding an UPPER_SNAKE name.

Reports, as `file:line: message`:
  - a variable read outside tests that no template, plumbing file or doc
    mentions (reported at its first read);
  - a template entry that no source file, plumbing file or test reads (a
    quoted name anywhere in non-test source counts as a read, since names
    are often kept in constants);
  - a doc code span naming a variable with one of the project's own
    prefixes (a first segment shared by at least two variables the code
    reads) that nothing reads.
Common platform variables (HOME, PATH, CI, GITHUB_*, ...), test-only knobs
(names with a TEST segment) and names a shell script assigns itself are
ignored.
With `--since REV`, keeps findings in files changed since REV, and findings
whose variable appears in a line added or removed since REV.

Heuristic: names built at run time, read through settings classes that
derive names from fields (see false-positives FP2), or read by a third-party
library are invisible here; a variable can be documented under another
spelling. Verify every hit. Read-only; exits 0 whether or not anything is
found.
"""

import os
import re
import subprocess
import sys

from _scope import Scope, parse_args

USAGE = "usage: env_vars.py [REPO_ROOT] [--since REV]"

SKIP_DIRS = {"node_modules", "vendor", "dist", "build", "target", "__pycache__", "venv", ".venv"}
NAME = r"([A-Za-z_][A-Za-z0-9_]*)"
Q = r"""["']"""
READERS = {
    ".py": [
        rf"os\.environ\[\s*{Q}{NAME}{Q}\s*\]",
        rf"(?:os\.)?environ\.(?:get|pop|setdefault)\(\s*{Q}{NAME}{Q}",
        rf"os\.getenv\(\s*{Q}{NAME}{Q}",
    ],
    "js": [
        rf"process\.env\.{NAME}",
        rf"process\.env\[\s*{Q}{NAME}{Q}\s*\]",
        rf"import\.meta\.env\.{NAME}",
        rf"Deno\.env\.get\(\s*{Q}{NAME}{Q}",
        rf"Bun\.env\.{NAME}",
    ],
    ".go": [rf"os\.(?:Getenv|LookupEnv)\(\s*\"{NAME}\""],
    ".rs": [
        rf"env::var(?:_os)?\(\s*\"{NAME}\"",
        rf"(?:option_)?env!\(\s*\"{NAME}\"",
    ],
    ".rb": [rf"ENV\[\s*{Q}{NAME}{Q}\s*\]", rf"ENV\.fetch\(\s*{Q}{NAME}{Q}"],
    "jvm": [rf"System\.getenv\(\s*\"{NAME}\""],
    ".php": [rf"getenv\(\s*{Q}{NAME}{Q}", rf"\$_(?:ENV|SERVER)\[\s*{Q}{NAME}{Q}\s*\]"],
    ".cs": [rf"GetEnvironmentVariable\(\s*\"{NAME}\""],
    "sh": [r"\$\{([A-Z_][A-Z0-9_]*):?[-=?]"],
}
EXT_KIND = {
    ".py": ".py", ".go": ".go", ".rs": ".rs", ".rb": ".rb", ".php": ".php", ".cs": ".cs",
    ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js", ".ts": "js", ".tsx": "js",
    ".mts": "js", ".cts": "js", ".vue": "js", ".svelte": "js", ".astro": "js",
    ".java": "jvm", ".kt": "jvm", ".kts": "jvm", ".scala": "jvm", ".groovy": "jvm",
    ".sh": "sh", ".bash": "sh", ".zsh": "sh",
}
COMPILED = {k: [re.compile(p) for p in v] for k, v in READERS.items()}
TEMPLATE = re.compile(r"(^|/)(\.env[._-]?(example|sample|template|dist|defaults?)|[^/]*\.env\.(example|sample|template)|env\.(example|sample|template))$", re.I)
TEMPLATE_LINE = re.compile(r"^\s*#?\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=")
PLUMBING = re.compile(
    r"(^|/)((docker-)?compose[^/]*\.ya?ml|Dockerfile[^/]*|[^/]*\.Dockerfile|Containerfile|"
    r"\.github/workflows/[^/]+\.ya?ml|\.gitlab-ci[^/]*\.ya?ml|Procfile|fly\.toml|render\.yaml|"
    r"app\.json|vercel\.json|netlify\.toml|Makefile|justfile|[^/]*\.service|"
    r"(k8s|kubernetes|deploy|helm|charts|manifests)/.+\.(ya?ml|tpl))$"
)
UPPER = re.compile(r"\b([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+|[A-Z]{3,})\b")
DOC_SPAN = re.compile(r"`\$?\{?([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+)\}?(?:=[^`]*)?`")
TEST_PATH = re.compile(r"(^|/)(tests?|__tests__|spec|testdata|fixtures)(/|$)|(^|/)(test_[^/]*|[^/]*_test\.[a-z]+|[^/]*\.(test|spec)\.[a-z]+|conftest\.py)$")
PLATFORM = {
    "HOME", "PATH", "USER", "USERNAME", "LOGNAME", "PWD", "OLDPWD", "SHELL", "TERM", "TMPDIR",
    "TEMP", "TMP", "LANG", "LANGUAGE", "TZ", "HOSTNAME", "EDITOR", "VISUAL", "PAGER", "CI",
    "DEBUG", "NO_COLOR", "FORCE_COLOR", "COLUMNS", "LINES", "DISPLAY", "SSH_AUTH_SOCK",
    "NODE_ENV", "PYTHONPATH", "VIRTUAL_ENV", "GOPATH", "GOOS", "GOARCH", "CARGO_MANIFEST_DIR",
    "CARGO_PKG_VERSION", "CARGO_PKG_NAME", "OUT_DIR", "APPDATA", "LOCALAPPDATA", "USERPROFILE",
    "PROGRAMFILES", "SYSTEMROOT", "COMSPEC", "WINDIR", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
    "SUDO_USER", "UID", "IFS", "RANDOM", "SECONDS", "BASH_SOURCE", "PPID", "TMUX", "STY",
    "PATHEXT", "INVOCATION_ID", "NOTIFY_SOCKET", "CARGO_HOME", "CARGO_TARGET_DIR",
    "PYTHONUNBUFFERED", "PYTHONDONTWRITEBYTECODE",
}
PLATFORM_PREFIXES = ("LC_", "XDG_", "GITHUB_", "RUNNER_", "CARGO_PKG_", "npm_", "BASH_", "ZSH_",
                     "TERM_", "RUSTUP_", "HOMEBREW_", "SSH_", "WSL_")
# Shell names a script assigns itself are locals, not environment input.
SH_ASSIGN = re.compile(r"^\s*(?:(?:export|local|declare|readonly|typeset)(?:\s+-\w+)*\s+)?([A-Z_][A-Z0-9_]*)=|\b(?:read(?:\s+-\w+)*|for)\s+([A-Z_][A-Z0-9_]*)\b")
LITERAL = re.compile(r"""["']([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+)["']""")
TEST_KNOB = re.compile(r"(^|_)TESTS?(_|$)")


def tracked(root):
    try:
        out = subprocess.run(
            ["git", "-C", root, "ls-files", "-z"], capture_output=True, check=True, timeout=60
        ).stdout.decode("utf-8", "replace")
        return [f for f in out.split("\0") if f and os.path.isfile(os.path.join(root, f))]
    except (OSError, subprocess.SubprocessError):
        found = []
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in SKIP_DIRS]
            found += [os.path.relpath(os.path.join(dirpath, n), root) for n in filenames]
        return found


def platform(name):
    return name in PLATFORM or name.startswith(PLATFORM_PREFIXES) or bool(TEST_KNOB.search(name))


def read_lines(root, rel):
    try:
        with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
            return fh.read().splitlines()
    except OSError:
        return []


def changed_names(root, since):
    """Upper-case tokens on lines added or removed since `since`."""
    try:
        out = subprocess.run(
            ["git", "-C", root, "diff", "--relative", "-U0", since, "--"],
            capture_output=True, check=True, timeout=60,
        ).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return set()
    names = set()
    for line in out.splitlines():
        if line[:1] in "+-" and not line.startswith(("+++", "---")):
            names.update(UPPER.findall(line))
    return names


def main():
    root, since = parse_args(sys.argv[1:], USAGE)
    scope = Scope(root, since)
    diff_names = changed_names(root, since) if since else set()
    files = tracked(root)

    reads = {}        # name -> [(file, line)] outside tests
    test_reads = set()
    template = {}     # name -> [(file, line)]
    plumbing = set()  # names set or passed on by deploy and CI files
    in_docs = set()
    literals = set()  # quoted UPPER_SNAKE strings in non-test source (names held in constants)
    doc_spans = {}    # name -> [(file, line)]
    for rel in sorted(files):
        base = os.path.basename(rel)
        kind = EXT_KIND.get(os.path.splitext(rel)[1].lower())
        if TEMPLATE.search(rel):
            for no, line in enumerate(read_lines(root, rel), 1):
                m = TEMPLATE_LINE.match(line)
                if m:
                    template.setdefault(m.group(1), []).append((rel, no))
            continue
        if PLUMBING.search(rel):
            for line in read_lines(root, rel):
                plumbing.update(UPPER.findall(line))
            continue
        if base.lower().endswith((".md", ".mdx", ".markdown", ".rst", ".txt")):
            for no, line in enumerate(read_lines(root, rel), 1):
                in_docs.update(UPPER.findall(line))
                for name in DOC_SPAN.findall(line):
                    doc_spans.setdefault(name, []).append((rel, no))
            continue
        if kind is None:
            continue
        is_test = bool(TEST_PATH.search(rel))
        lines = read_lines(root, rel)
        local = set()
        if kind == "sh":
            for line in lines:
                for a, b in SH_ASSIGN.findall(line):
                    local.add(a or b)
        if not is_test:
            for line in lines:
                literals.update(LITERAL.findall(line))
        for no, line in enumerate(lines, 1):
            for pattern in COMPILED[kind]:
                for name in pattern.findall(line):
                    if name in local:
                        continue
                    if is_test:
                        test_reads.add(name)
                    else:
                        reads.setdefault(name, []).append((rel, no))

    def keep(rel, name):
        return scope.touches(rel) or name in diff_names

    out = []
    known = set(template) | plumbing | in_docs
    for name, sites in reads.items():
        if platform(name) or name in known:
            continue
        rel, no = sites[0]
        if keep(rel, name):
            more = f" (and {len(sites) - 1} more reads)" if len(sites) > 1 else ""
            out.append((rel, no, f"`{name}` is read here but in no env template, deploy file or doc{more}"))
    consumed = set(reads) | test_reads | plumbing | literals
    for name, sites in template.items():
        if name in consumed:
            continue
        for rel, no in sites:
            if keep(rel, name):
                out.append((rel, no, f"template entry `{name}` is read by no source, deploy file or test"))
    segments = {}
    for name in reads:
        if "_" in name and not platform(name):
            segments.setdefault(name.split("_", 1)[0], set()).add(name)
    prefixes = {seg for seg, names in segments.items() if len(names) >= 2}
    readers = set(reads) | test_reads | set(template) | literals
    for name, sites in doc_spans.items():
        if name in readers or name.split("_", 1)[0] not in prefixes:
            continue
        rel, no = sites[0]
        if keep(rel, name):
            out.append((rel, no, f"documented `{name}` has the project's prefix but nothing reads it"))
    for rel, no, msg in sorted(out):
        print(f"{rel}:{no}: {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
