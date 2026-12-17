"""Temporary Git repositories and script runners shared by the tests."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
}


class TempRepo:
    """A Git repository in a temporary directory; use as a context manager."""

    def __enter__(self):
        self._dir = tempfile.TemporaryDirectory()
        self.root = Path(self._dir.name)
        self.git("init", "-q")
        return self

    def __exit__(self, *exc):
        self._dir.cleanup()

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.root), *args],
            capture_output=True, text=True, check=True, env=GIT_ENV,
        ).stdout

    def write(self, files):
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.git("add", "-A")

    def commit(self, message="snapshot"):
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD").strip()

    def run(self, script, *args, check_zero=True):
        interpreter = "sh" if script.endswith(".sh") else sys.executable
        cmd = [interpreter, str(SCRIPTS / script)]
        result = subprocess.run(
            [*cmd, str(self.root), *args], capture_output=True, text=True, check=False,
        )
        if check_zero and result.returncode != 0:
            raise AssertionError(f"{script} exited {result.returncode}: {result.stderr}")
        return result
