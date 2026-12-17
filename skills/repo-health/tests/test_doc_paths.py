import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import TempRepo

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

    def test_broken_link_reported_and_working_links_not(self):
        out = self.run_on({
            "docs/guide.md": "# Guide\n",
            "docs/site/page.md": "# Page\n",
            "img/logo.png": "",
            "README.md": (
                "[ok](docs/guide.md) [gone](docs/old.md) ![logo](img/logo.png)\n"
                "[site](docs/site/page) [built](docs/site/page.html) [web](https://example.com/x)\n"
                "<img src=\"img/missing.png\"> `[code](not/a/link.md)`\n"
                "[^1]: Author, Title. Publisher.\n"
                "[ref]: docs/gone-too.md\n"
            ),
        })
        self.assertIn("README.md:1: link `docs/old.md` target not found", out)
        self.assertIn("README.md:3: link `img/missing.png` target not found", out)
        self.assertIn("README.md:5: link `docs/gone-too.md` target not found", out)
        self.assertEqual(len(out.strip().splitlines()), 3, out)

    def test_anchors_follow_github_slugs(self):
        out = self.run_on({
            "docs/guide.md": (
                "# Setup: `~/code/<repo>`\n\n## Usage\n\n## Usage\n\n## 中文 标题\n\n"
                "Custom {#custom-id}\n======\n\n<a name=\"legacy\"></a>\n"
            ),
            "README.md": (
                "[a](docs/guide.md#setup-coderepo) [b](docs/guide.md#usage-1) "
                "[c](docs/guide.md#中文-标题) [d](docs/guide.md#custom-id) "
                "[e](docs/guide.md#legacy) [f](#readme)\n\n"
                "# Readme\n\n[bad](docs/guide.md#usage-2) [self](#nowhere)\n"
            ),
        })
        self.assertIn("README.md:5: link `docs/guide.md#usage-2` anchor not found in docs/guide.md", out)
        self.assertIn("README.md:5: link `#nowhere` anchor not found in this doc", out)
        self.assertEqual(len(out.strip().splitlines()), 2, out)

    def test_since_keeps_changed_docs_and_lost_targets(self):
        with TempRepo() as repo:
            repo.write({
                "src/a.py": "", "src/b.py": "",
                "old.md": "`src/never.py` [x](src/a.py)\n",
                "other.md": "`src/b.py`\n",
            })
            base = repo.commit()
            self.assertIn("src/never.py", repo.run("doc_paths.py").stdout)
            repo.git("mv", "src/a.py", "src/c.py")
            repo.write({"new.md": "`src/missing.py`\n"})
            out = repo.run("doc_paths.py", "--since", base).stdout
            self.assertIn("old.md:1: link `src/a.py` target not found", out)
            self.assertIn("new.md:1: path `src/missing.py` not found", out)
            self.assertNotIn("src/never.py", out)
            bad = repo.run("doc_paths.py", "--since", "no-such-rev", check_zero=False)
            self.assertNotEqual(bad.returncode, 0)

    def test_ellipsis_placeholders_are_skipped(self):
        out = self.run_on({
            "src/a.py": "pass\n",
            "README.md": "Files like `src/01-…` and `src/...`.\n",
        })
        self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()
