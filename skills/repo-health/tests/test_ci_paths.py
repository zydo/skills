import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ci_paths.py"


class CiPathsTests(unittest.TestCase):
    def make_repo(self, root):
        subprocess.run(["git", "init", "-q", str(root)], check=True)
        (root / ".github/workflows").mkdir(parents=True)
        (root / "src").mkdir()

    def run_checker(self, root):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(root)],
            capture_output=True, text=True, check=False,
        )

    def test_unstaged_deletions_are_not_read_or_counted_as_live(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_repo(root)
            (root / ".github/workflows/active.yml").write_text(
                "on:\n  push:\n    paths:\n      - src/removed.py\n"
            )
            deleted_ci = root / ".github/workflows/deleted.yml"
            deleted_ci.write_text("name: removed workflow\n")
            deleted_source = root / "src/removed.py"
            deleted_source.write_text("pass\n")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            deleted_ci.unlink()
            deleted_source.unlink()
            result = self.run_checker(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("src/removed.py", result.stdout)
            self.assertNotIn("Traceback", result.stderr)

    def test_existing_glob_target_stays_live(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.make_repo(root)
            (root / ".github/workflows/active.yml").write_text(
                "on:\n  push:\n    paths:\n      - src/**/*.py\n"
            )
            (root / "src/app.py").write_text("pass\n")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            result = self.run_checker(root)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
