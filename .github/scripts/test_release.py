from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from release import ROOT, catalog, git, package, plan, versions
from validate_skills import skill_version


class Releases(unittest.TestCase):
    def test_versions(self):
        for invalid in ["v1.0.0", "1.2", "01.2.3", "1.0.0-beta", 1, None]:
            with self.assertRaises(ValueError):
                skill_version({"metadata": {"version": invalid}})

    def test_independent_bumps(self):
        tags = {"a-v0.9.0": "abc", "a-v0.10.0": "def", "b-v2.0.0": "ghi"}
        self.assertEqual(
            plan(
                {"a": "0.11.0", "b": "2.0.0", "c": "0.1.0"},
                {"a": "0.10.0", "b": "2.0.0"},
                tags,
            ),
            [("a", "a-v0.11.0", "a-v0.10.0"), ("c", "c-v0.1.0", None)],
        )

    def test_downgrade_and_reuse(self):
        with self.assertRaises(ValueError):
            plan({"a": "0.9.0"}, {"a": "0.10.0"}, {})
        with self.assertRaises(ValueError):
            plan({"a": "0.1.0"}, {}, {"a-v0.1.0": "other"})
        self.assertEqual(
            plan({"a": "0.1.0"}, {}, {"a-v0.1.0": git("rev-parse", "HEAD")}), []
        )

    def test_badges(self):
        original = "### [a](skills/a/)\n\nDescription"
        text = catalog(original, {"a": "1.0.0"})
        self.assertEqual(text, catalog(text, {"a": "1.0.0"}))
        updated = catalog(text, {"a": "1.1.0"})
        self.assertIn('align="absmiddle"', updated)
        self.assertIn("v1.1.0-1a7f37?style=for-the-badge", updated)
        self.assertIn("releases/tag/a-v1.1.0", updated)
        self.assertNotIn("1.0.0", updated)

    def test_archives(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in versions():
                path = Path(tmp) / f"{name}.zip"
                package(name, path)
                files = git("ls-tree", "-r", "--name-only", f"HEAD:skills/{name}")
                expected = {f"{name}/{file}" for file in files.splitlines()}
                with ZipFile(path) as archive:
                    self.assertEqual(
                        archive.read(f"{name}/LICENSE"), (ROOT / "LICENSE").read_bytes()
                    )
                    self.assertEqual(
                        {f.filename for f in archive.infolist() if not f.is_dir()},
                        expected | {f"{name}/LICENSE"},
                    )
                    self.assertIsNone(archive.testzip())
