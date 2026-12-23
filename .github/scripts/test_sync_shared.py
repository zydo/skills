import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sync_shared import ROOT, SKILL, TEMPLATE


class SharedFooter(unittest.TestCase):
    def test_sync_against_committed_template_and_protect_local_edits(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = Path(__file__).with_name("sync_shared.py")
            for item in (script, TEMPLATE, SKILL / "scripts/feedback.py"):
                dest = root / item.relative_to(ROOT)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(item, dest)
            skill = root / "skills/example/SKILL.md"
            skill.parent.mkdir()
            skill.write_text("# Example\n")
            source = root / TEMPLATE.relative_to(ROOT)
            command = [sys.executable, script.relative_to(ROOT)]

            def run(*args, code=0):
                result = subprocess.run(args, cwd=root, capture_output=True, text=True)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)

            run(*command, "--check", code=1)
            self.assertEqual(skill.read_text(), "# Example\n")
            run(*command)
            run("git", "init")
            run("git", "add", ".")
            run(
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.org",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                "commit",
                "-m",
                "fixture",
            )
            original = skill.read_text()
            source.write_text(source.read_text() + "\nExtra guidance.\n")
            run(*command, "--check", code=1)
            run(*command, "--dry-run")
            self.assertEqual(skill.read_text(), original)
            run(*command)
            run(*command, "--check")
            self.assertIn("Extra guidance.", skill.read_text())
            manual = skill.read_text().replace("Extra guidance.", "Local changes.")
            skill.write_text(manual)
            run(*command, code=2)
            self.assertEqual(skill.read_text(), manual)
