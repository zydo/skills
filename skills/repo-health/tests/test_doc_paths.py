import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "doc_paths.py"


class DocPathsTests(unittest.TestCase):
    def run_on(self, files):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text)
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(root)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

    def test_missing_slash_path_reported_and_existing_one_not(self):
        out = self.run_on({
            "src/app.py": "pass\n",
            "README.md": "See `src/app.py` and `src/gone.py`.\n",
        })
        self.assertIn("README.md:1: path `src/gone.py` not found", out)
        self.assertNotIn("src/app.py", out)

    def test_bare_name_reported_once_per_doc_with_all_lines(self):
        out = self.run_on({
            "README.md": "Writes `state.json`.\n\nRead `state.json` back.\n",
        })
        self.assertEqual(
            out.strip(),
            "README.md:1: bare name `state.json` not found anywhere (also lines 3)",
        )

    def test_ellipsis_placeholders_are_skipped(self):
        out = self.run_on({
            "src/a.py": "pass\n",
            "README.md": "Files like `src/01-…` and `src/...`.\n",
        })
        self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()
