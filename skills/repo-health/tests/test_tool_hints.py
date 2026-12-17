import unittest

from helpers import TempRepo


class ToolHintsTests(unittest.TestCase):
    def test_hints_follow_markers(self):
        with TempRepo() as repo:
            repo.write({
                "pyproject.toml": "[project]\nname = 'x'\n",
                "web/package.json": "{}\n",
                ".github/workflows/ci.yml": "on: push\n",
            })
            out = repo.run("tool_hints.sh").stdout
        self.assertIn("pyproject.toml:1: python dead code:", out)
        self.assertIn("pyproject.toml:1: python deps:", out)
        self.assertIn("web/package.json:1: js/ts", out)
        self.assertIn(".github/workflows/ci.yml:1: ci: zizmor", out)
        self.assertIn(".:1: any language, secrets", out)
        self.assertNotIn("go deps", out)

    def test_missing_directory_exits_zero(self):
        with TempRepo() as repo:
            result = repo.run("tool_hints.sh", check_zero=False)
            self.assertEqual(result.returncode, 0)
            self.assertNotIn("python", result.stdout)
            self.assertIn("any language", result.stdout)


if __name__ == "__main__":
    unittest.main()
