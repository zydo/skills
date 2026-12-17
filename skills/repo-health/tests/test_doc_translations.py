import unittest

from helpers import TempRepo

PRIMARY = "# Title\n\n## Install\n\n| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n\n```sh\nrun\n```\n"


class DocTranslationsTests(unittest.TestCase):
    def test_structure_drift_reported(self):
        with TempRepo() as repo:
            repo.write({
                "README.md": PRIMARY,
                "README.zh-CN.md": "# 标题\n\n### 安装\n\n| a | b |\n|---|---|\n| 1 | 2 |\n",
                "README.ja.md": PRIMARY,
            })
            out = repo.run("doc_translations.py").stdout
        self.assertIn("README.zh-CN.md:3: heading level diverges here", out)
        self.assertIn("README.zh-CN.md:5: table has 2 rows vs 3 in README.md:5", out)
        self.assertIn("README.zh-CN.md:1: 0 code blocks vs 1 in README.md", out)
        self.assertNotIn("README.ja.md", out)

    def test_since_skips_unchanged_groups(self):
        with TempRepo() as repo:
            repo.write({"README.md": PRIMARY, "README.fr.md": "# Titre\n"})
            base = repo.commit()
            self.assertNotEqual(repo.run("doc_translations.py").stdout, "")
            self.assertEqual(repo.run("doc_translations.py", "--since", base).stdout, "")
            repo.write({"README.fr.md": "# Titre\n\n## Installer\n"})
            self.assertIn("README.fr.md", repo.run("doc_translations.py", "--since", base).stdout)


if __name__ == "__main__":
    unittest.main()
