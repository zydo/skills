"""Shared argument handling and `--since REV` scoping for the repo-health scripts.

Every script takes `[REPO_ROOT] [--since REV]`. With `--since`, a script keeps
only candidates tied to what changed between REV and the working tree:
files that were added, modified or renamed (committed, uncommitted or
untracked), and the old paths of files that were deleted or renamed away.
"""

import os
import subprocess
import sys


def parse_args(argv, usage):
    """Return (root, since) from argv; exit nonzero with `usage` on bad arguments."""
    root, since = None, None
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg in ("-h", "--help"):
            print(usage)
            sys.exit(0)
        if arg == "--since":
            if not args:
                sys.exit(f"--since needs a revision\n{usage}")
            since = args.pop(0)
        elif arg.startswith("--since="):
            since = arg.split("=", 1)[1]
        elif arg.startswith("-") or root is not None:
            sys.exit(f"unexpected argument {arg!r}\n{usage}")
        else:
            root = arg
    return os.path.abspath(root or "."), since


class Scope:
    """Which paths changed since a revision; everything is in scope without one."""

    def __init__(self, root, since):
        self.root = root
        self.untracked = set()
        self.active = since is not None
        self.changed = set()
        self.removed = set()
        if not self.active:
            return
        try:
            diff = subprocess.run(
                ["git", "-C", root, "diff", "--relative", "--name-status", "-M", "-z", since, "--"],
                capture_output=True, check=True, timeout=60,
            ).stdout.decode("utf-8", "replace")
            others = subprocess.run(
                ["git", "-C", root, "ls-files", "--others", "--exclude-standard", "-z"],
                capture_output=True, check=True, timeout=60,
            ).stdout.decode("utf-8", "replace")
        except subprocess.CalledProcessError as exc:
            msg = exc.stderr.decode("utf-8", "replace").strip()
            sys.exit(f"--since {since}: git diff failed: {msg}")
        except (OSError, subprocess.SubprocessError) as exc:
            sys.exit(f"--since {since}: git unavailable: {exc}")
        fields = [f for f in diff.split("\0") if f]
        i = 0
        while i < len(fields):
            status = fields[i]
            if status[0] in "RC" and i + 2 < len(fields):
                old, new = fields[i + 1], fields[i + 2]
                if status[0] == "R":
                    self.removed.add(old)
                self.changed.add(new)
                i += 3
                continue
            if i + 1 < len(fields):
                path = fields[i + 1]
                (self.removed if status[0] == "D" else self.changed).add(path)
            i += 2
        self.untracked.update(f for f in others.split("\0") if f)
        self.changed.update(self.untracked)

    def files(self):
        """Existing Git paths, plus nonignored untracked files for a range."""
        try:
            out = subprocess.run(
                ["git", "-C", self.root, "ls-files", "-z"],
                capture_output=True, check=True, timeout=60,
            ).stdout.decode("utf-8", "replace")
        except (OSError, subprocess.SubprocessError):
            if self.active:
                sys.exit("--since: Git file inventory is unavailable")
            return None
        files = set()
        for name in set(out.split("\0")) | self.untracked:
            if not name:
                continue
            path = os.path.join(self.root, name)
            if os.path.isfile(path) and not os.path.islink(path):
                files.add(name)
            elif not self.active and not os.path.lexists(path):
                self.removed.add(name)
        return files

    def touches(self, path):
        """True without --since, or when `path` changed in the range."""
        return not self.active or path in self.changed

    def lost(self, path):
        """True without --since, or when `path` (or a file under it, or a file
        whose repo path ends with it) was deleted or renamed away in the range."""
        if not self.active:
            return True
        path = path.strip("/")
        for old in self.removed:
            if old == path or old.startswith(path + "/") or old.endswith("/" + path):
                return True
        return False
