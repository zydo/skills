import subprocess
import sys
import tempfile
import unittest

from pathlib import Path

from sync_shared import BEGIN, END, render


class SharedFooter(unittest.TestCase):
    def test_append_update_and_repeat(self):
        body = "# Skill\n\nOriginal instructions.\n"
        first = render(body, "old")
        expected = f"{body}\n{BEGIN}\nnew\n{END}\n"
        self.assertEqual(render(first, "new\n"), expected)
        self.assertEqual(render(expected, "new\n"), expected)

    def test_refuse_ambiguous_edits(self):
        block = render("# Skill", "old")
        for document in (
            BEGIN,
            END,
            block + block,
            block + "Keep this",
            "# Skill\n## Continuous improvement\nold",
        ):
            with self.subTest(document=document), self.assertRaises(ValueError):
                render(document, "new")

    def test_check_reports_drift_without_writing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            script = root / ".github/scripts/sync_shared.py"
            script.parent.mkdir(parents=True)
            script.write_bytes(Path(__file__).with_name(script.name).read_bytes())
            template = root / ".github/templates/continuous-improvement.md"
            template.parent.mkdir()
            template.write_text("new")
            skill = root / "skills/example/SKILL.md"
            skill.parent.mkdir(parents=True)
            original = render("# Skill", "old")
            skill.write_text(original)
            command = [sys.executable, str(script)]
            result = subprocess.run(
                command + ["--check"], capture_output=True, text=True
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("example", result.stdout)
            self.assertEqual(skill.read_text(), original)
            subprocess.run(command, check=True, capture_output=True)
            subprocess.run(command + ["--check"], check=True)
            self.assertEqual(skill.read_text(), render("# Skill", "new"))
