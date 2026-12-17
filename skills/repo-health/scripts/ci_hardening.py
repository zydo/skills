#!/usr/bin/env python3
"""Flag common hardening gaps in GitHub Actions workflows and composite actions.

Usage: ci_hardening.py [REPO_ROOT] [--since REV]   (default: current directory)

Scans tracked `.github/workflows/*.yml|yaml` and `action.yml|yaml` files,
line by line (stdlib only, no YAML parser), for:
  - `uses:` references not pinned to a full commit SHA (a tag or branch can
    be moved to new code), and `docker://` images without a digest;
  - workflows with no `permissions:` at the top level and a job without its
    own, or with `write-all` (the token gets the repository default);
  - `pull_request_target` or `workflow_run` workflows that check out the
    pull request's head, so untrusted code runs with secrets and a write
    token;
  - `${{ ... }}` expressions that expand attacker-controlled event fields
    (titles, bodies, branch names, commit messages) inside `run:` or
    `script:`, where they become shell or JavaScript source;
  - `actions/checkout` without `persist-credentials: false`, which leaves
    the token in `.git/config` for every later step and uploaded artifact.
Prints `file:line: message`. With `--since REV`, only files changed since
REV. Read-only; exits 0 whether or not anything is found.

Heuristic: a first pass, not a full analysis. Dedicated tools (zizmor,
actionlint) cover more cases and YAML edge cases; run them when available.
"""

import os
import re
import subprocess
import sys

from _scope import Scope, parse_args

USAGE = "usage: ci_hardening.py [REPO_ROOT] [--since REV]"

USES = re.compile(r"""^\s*(?:-\s+)?uses:\s*["']?([^\s"'#]+)""")
SHA = re.compile(r"^[0-9a-f]{40}$")
RUN = re.compile(r"""^(\s*)(?:-\s+)?(run|script):\s*(.*)$""")
BLOCK = re.compile(r"^[|>][-+0-9]*\s*(#.*)?$")
EXPR = re.compile(r"\$\{\{(.*?)\}\}")
TAINTED = re.compile(
    r"github\.event\.(?:"
    r"issue\.(?:title|body)|pull_request\.(?:title|body|head\.(?:ref|label|repo\.default_branch))|"
    r"comment\.body|review\.body|review_comment\.body|discussion\.(?:title|body)|"
    r"pages\.[^.\s]+\.page_name|commits\.[^.\s]+\.(?:message|author\.(?:email|name))|"
    r"head_commit\.(?:message|author\.(?:email|name))|"
    r"workflow_run\.(?:head_branch|head_commit\.(?:message|author\.(?:email|name))|display_title)"
    r")|github\.head_ref"
)
PR_HEAD_REF = re.compile(
    r"github\.event\.pull_request\.head\.(?:sha|ref)|github\.head_ref|"
    r"github\.event\.workflow_run\.head_(?:sha|branch)|refs/pull/"
)
RISKY_TRIGGER = re.compile(r"(^|[\s\[,'\"])(pull_request_target|workflow_run)\b")


def tracked(root):
    try:
        out = subprocess.run(
            ["git", "-C", root, "ls-files", "-z"], capture_output=True, check=True, timeout=60
        ).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return None
    return [f for f in out.split("\0") if f and os.path.isfile(os.path.join(root, f))]


def indent(line):
    return len(line) - len(line.lstrip(" "))


def strip_comment(line):
    return re.sub(r"\s+#.*$", "", line) if "#" in line else line


def step_block(lines, i):
    """Lines of the step that contains line i (0-based), as (start, end)."""
    start = i
    key_indent = indent(lines[i])
    while start >= 0:
        s = lines[start].lstrip(" ")
        if s.startswith("- ") and indent(lines[start]) <= key_indent:
            break
        start -= 1
    if start < 0:
        return i, i + 1
    dash = indent(lines[start])
    end = start + 1
    while end < len(lines):
        line = lines[end]
        if line.strip() and not line.lstrip().startswith("#") and indent(line) <= dash:
            break
        end += 1
    return start, end


def check_permissions(lines, out):
    top = any(re.match(r"^permissions\s*:", line) for line in lines)
    for no, line in enumerate(lines, 1):
        if re.match(r"^\s*permissions\s*:\s*write-all\b", line):
            out.append((no, "`permissions: write-all` grants every scope; list only what the job needs"))
    if top:
        return
    jobs_at = next((i for i, line in enumerate(lines) if re.match(r"^jobs\s*:", line)), None)
    if jobs_at is None:
        return
    job_indent = None
    job = None
    has_perm = False
    missing = []
    for i in range(jobs_at + 1, len(lines) + 1):
        line = lines[i] if i < len(lines) else "end:"
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        ind = indent(line)
        if ind == 0:
            if job and not has_perm:
                missing.append(job)
            break
        if job_indent is None:
            job_indent = ind
        if ind == job_indent and re.match(r"^\s*[\w-]+\s*:", line):
            if job and not has_perm:
                missing.append(job)
            job = (i + 1, line.strip().rstrip(":").strip())
            has_perm = False
        elif job and ind > job_indent and re.match(r"^\s*permissions\s*:", line) and ind <= job_indent + 4:
            has_perm = True
    for no, name in missing:
        out.append((no, f"job `{name}` has no `permissions:` and the workflow sets none; "
                        "the token gets the repository default"))


def check_file(lines, is_workflow, out):
    risky_trigger = is_workflow and any(
        RISKY_TRIGGER.search(strip_comment(line)) for line in lines if not line.lstrip().startswith("#")
    )
    for i, line in enumerate(lines):
        if line.lstrip().startswith("#"):
            continue
        no = i + 1
        m = USES.match(line)
        if m:
            ref = m.group(1)
            if ref.startswith("docker://"):
                if "@sha256:" not in ref:
                    out.append((no, f"image `{ref}` is not pinned by digest"))
            elif not ref.startswith("./") and "@" in ref:
                if not SHA.match(ref.rsplit("@", 1)[1]):
                    out.append((no, f"`{ref}` is not pinned to a full commit SHA"))
            if ref.split("@", 1)[0].lower() == "actions/checkout":
                start, end = step_block(lines, i)
                block = "\n".join(lines[start:end])
                if not re.search(r"persist-credentials\s*:\s*['\"]?false", block):
                    out.append((no, "checkout without `persist-credentials: false` leaves the token in .git/config"))
                if risky_trigger:
                    ref_line = re.search(r"^\s*ref\s*:(.*)$", block, re.M)
                    if ref_line and PR_HEAD_REF.search(ref_line.group(1)):
                        out.append((no, "pull_request_target/workflow_run workflow checks out the PR head: "
                                        "untrusted code runs with secrets and a write token"))
        r = RUN.match(line)
        if r:
            key_indent = len(r.group(1))
            body = [(no, r.group(3))]
            if BLOCK.match(r.group(3).strip()):
                body = []
                j = i + 1
                while j < len(lines) and (not lines[j].strip() or indent(lines[j]) > key_indent):
                    body.append((j + 1, lines[j]))
                    j += 1
            for bno, text in body:
                for expr in EXPR.findall(text):
                    hit = TAINTED.search(expr)
                    if hit:
                        out.append((bno, f"`${{{{ {expr.strip()} }}}}` expands untrusted input inside "
                                         f"`{r.group(2)}:`; pass it through `env:` and quote the variable"))


def main():
    root, since = parse_args(sys.argv[1:], USAGE)
    scope = Scope(root, since)
    files = tracked(root)
    if files is None:
        print("ci_hardening.py: skipped: Git tracked paths are unavailable", file=sys.stderr)
        return 0
    for rel in sorted(files):
        is_workflow = rel.startswith(".github/workflows/") and rel.endswith((".yml", ".yaml"))
        is_action = os.path.basename(rel) in ("action.yml", "action.yaml")
        if not (is_workflow or is_action) or not scope.touches(rel):
            continue
        try:
            with open(os.path.join(root, rel), encoding="utf-8", errors="replace") as fh:
                lines = fh.read().splitlines()
        except OSError:
            continue
        out = []
        if is_workflow:
            check_permissions(lines, out)
        check_file(lines, is_workflow, out)
        for no, msg in sorted(set(out)):
            print(f"{rel}:{no}: {msg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
