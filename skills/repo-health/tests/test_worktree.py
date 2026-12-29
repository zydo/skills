import unittest

from helpers import TempRepo


class WorktreeTests(unittest.TestCase):
    def test_staging_does_not_change_range_findings(self):
        with TempRepo() as repo:
            repo.write(
                {
                    "README.md": "# Title\n",
                    ".gitignore": "ignored.md\n",
                    ".github/workflows/old.yml": "name: old\n",
                }
            )
            base = repo.commit()
            repo.write(
                {
                    "guide.md": "[broken](missing.md)\n",
                    "README.fr.md": "# Titre\n## Extra\n",
                    "config.py": "import os\nos.getenv('PROJECT_BRANCH')\n",
                    ".github/workflows/new.yml": (
                        "on:\n  push:\n    paths:\n      - src/missing.py\n"
                        "jobs:\n  test:\n    steps:\n      - uses: actions/checkout@v4\n"
                    ),
                }
            )
            (repo.root / "ignored.md").write_text("[bad](lost.md)\n")
            repo.git("reset", "--quiet", "HEAD")
            expected = {
                "ci_paths": "src/missing.py",
                "ci_hardening": "actions/checkout@v4",
                "doc_paths": "missing.md",
                "doc_translations": "README.fr.md",
                "env_vars": "PROJECT_BRANCH",
            }

            def results():
                return {
                    name: repo.run(name + ".py", "--since", base).stdout
                    for name in expected
                }

            before = results()
            repo.git("add", "-A")
            self.assertEqual(before, results())
            for name, text in expected.items():
                self.assertIn(text, before[name])
            self.assertNotIn("ignored.md", before["doc_paths"])

    def test_removed_translation_does_not_hide_another_group(self):
        with TempRepo() as repo:
            repo.write(
                {
                    "a.md": "# A\n",
                    "a.fr.md": "# A\n",
                    "b.md": "# B\n",
                    "b.es.md": "# B\n",
                }
            )
            base = repo.commit()
            (repo.root / "a.fr.md").unlink()
            (repo.root / "b.es.md").write_text("# B\n## Extra\n")
            for args in ((), ("--since", base)):
                out = repo.run("doc_translations.py", *args).stdout
                self.assertIn("a.fr.md", out)
                self.assertIn("b.es.md", out)

    def test_deleted_directory_glob_and_prefix_collision(self):
        with TempRepo() as repo:
            repo.write(
                {
                    ".github/workflows/build.yml": (
                        "on:\n  push:\n    paths:\n      - src/app.py\n      - old-folder/**\n"
                        "      - src/lib\n      - src/util\n"
                    ),
                    "src/app.py": "",
                    "src/app.py.bak": "",
                    "old-folder/code": "",
                    "src/lib/a": "",
                    "src/utilities/b": "",
                }
            )
            base = repo.commit()
            (repo.root / "old-folder/code").unlink()
            (repo.root / "src/app.py").unlink()
            for args in ((), ("--since", base)):
                out = repo.run("ci_paths.py", *args).stdout
                self.assertIn("`src/app.py`", out)
                self.assertIn("old-folder/**", out)
                self.assertNotIn("src/lib", out)
                self.assertEqual("src/util" in out, not args)
