import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "scripts/feedback.py"


class Feedback(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a = self.root / "skills/a/SKILL.md"
        self.a.parent.mkdir(parents=True)
        self.a.write_text("# A\n")

    def cli(self, *args, code=0, repo="sample/project", tool=TOOL):
        command = [sys.executable, tool, *args]
        if repo:
            command.extend(["--repo", repo])
        result = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout

    def test_round_trip(self):
        for body in (b"# A", b"# A\n", b"# A\r\n\r\n"):
            with self.subTest(body=body):
                self.a.write_bytes(body)
                self.cli("audit", self.a, code=1)
                self.assertIn(
                    "sample/project", self.cli("install", self.a, "--dry-run")
                )
                self.assertEqual(self.a.read_bytes(), body)
                self.cli("install", self.a.parent)
                installed = self.a.read_bytes()
                self.assertTrue(installed.startswith(body))
                self.cli("install", "skills")
                self.cli("audit", ".")
                self.assertEqual(self.a.read_bytes(), installed)
                self.cli("remove", ".")
                self.cli("remove", ".")
                self.assertEqual(self.a.read_bytes(), body)

    def test_refuse_ambiguous_edits_before_batch_writes(self):
        self.cli("install", ".")
        valid = self.a.read_text()
        self.a.write_text("# A\n")
        b = self.root / "skills/b/SKILL.md"
        b.parent.mkdir()
        for value in (
            valid + valid,
            valid + "Notes",
            valid.split("<!-- END")[0],
            "## Continuous improvement\nCustom",
            valid.replace("sample/project", "other/repo"),
        ):
            b.write_text(value)
            self.cli("update", ".", code=2)
            self.cli("remove", ".", code=2)
            self.assertEqual(b.read_text(), value)
            self.assertEqual(self.a.read_text(), "# A\n")

    def test_offline_copy_and_migration(self):
        copy = self.root / "standalone.py"
        copy.write_bytes(TOOL.read_bytes())
        old = self.root / "original.md"
        old.write_text(self.cli("template"))
        new = self.root / "new.md"
        new.write_text(old.read_text() + "\nFollow the issue template.\n")
        self.cli("install", ".", "--template", old, tool=copy)
        self.cli("audit", ".", "--template", new, tool=copy, code=1)
        self.cli("update", ".", "--template", new, "--previous", old, tool=copy)
        self.cli("audit", ".", "--template", new, tool=copy)
        self.cli("remove", ".", "--template", new, tool=copy)
        self.assertEqual(self.a.read_text(), "# A\n")

    def test_fork_and_destination(self):
        def git(*args):
            subprocess.run(
                ["git", *args], cwd=self.root, check=True, capture_output=True
            )

        git("init")
        git("remote", "add", "origin", "https://github.com/me/fork.git")
        git("remote", "add", "upstream", "git@github.com:team/main.git")
        self.cli("install", ".", repo=None)
        self.cli("audit", ".", repo="team/main")
        self.cli("audit", ".", repo="me/fork", code=1)
        self.cli("template", repo="https://github.com/team/main\nextra", code=2)

    def test_reject_ambiguous_destinations_before_writes(self):
        file = self.root / "footer.md"
        url = "https://github.com/sample/project"
        placeholder = "{{UPSTREAM_URL}}"
        for text in (
            f"Contribute to https://github.com/elsewhere/project. Credit {url}.",
            f"[Report here](https://example.com/issues) or see {placeholder}.",
            f"{placeholder} and {placeholder}",
            f"{placeholder}/issues",
            f"{url}-other",
        ):
            with self.subTest(text=text):
                file.write_text(text)
                for action in ("install", "audit"):
                    self.cli(action, ".", "--template", file, code=2)
                self.assertEqual(self.a.read_text(), "# A\n")
        file.write_text(f"[Report here]({placeholder})")
        self.cli("install", ".", "--template", file)
        file.write_text(f"[Report here]({url})")
        self.cli("audit", ".", "--template", file)

    def test_no_unsafe_target(self):
        self.cli("audit", "absent", code=2)
        external = self.root / "outside"
        external.mkdir()
        file = external / "SKILL.md"
        file.write_text("# Original")
        (self.root / "skills/link").symlink_to(external, target_is_directory=True)
        self.cli("install", ".", code=2)
        self.assertEqual(file.read_text(), "# Original")
