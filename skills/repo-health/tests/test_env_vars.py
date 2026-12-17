import unittest

from helpers import TempRepo


class EnvVarsTests(unittest.TestCase):
    def test_reads_templates_and_docs_are_compared(self):
        with TempRepo() as repo:
            repo.write({
                "app/settings.py": (
                    "import os\n"
                    "PORT = os.environ.get('APP_PORT', '8000')\n"
                    "SECRET = os.environ['APP_SECRET']\n"
                    "HOME = os.getenv('HOME')\n"
                    "TOKEN_ENV = 'APP_TOKEN'\n"
                    "TOKEN = os.environ.get(TOKEN_ENV)\n"
                ),
                "web/index.ts": "const u = process.env.APP_UPSTREAM;\n",
                "tests/test_x.py": "import os\nos.environ.get('APP_FIXTURE_DIR')\n",
                "run.sh": 'LOCAL_ONLY=1\necho "${LOCAL_ONLY:-0} ${APP_WORKERS:-2}"\n',
                ".env.example": "APP_PORT=8000\nAPP_TOKEN=\nAPP_RETIRED=1\n",
                "compose.yaml": "services:\n  app:\n    environment:\n      - APP_SECRET\n",
                "README.md": "Set `APP_UPSTREAM` and `APP_MISSPELT`; `OTHER_TOOL_VAR` is theirs.\n",
            })
            out = repo.run("env_vars.py").stdout
        self.assertIn(".env.example:3: template entry `APP_RETIRED` is read by no source", out)
        self.assertIn("run.sh:2: `APP_WORKERS` is read here but in no env template", out)
        self.assertIn("README.md:1: documented `APP_MISSPELT` has the project's prefix", out)
        self.assertEqual(len(out.strip().splitlines()), 3, out)

    def test_since_keeps_only_changed_files_and_names(self):
        with TempRepo() as repo:
            repo.write({"a.py": "import os\nos.getenv('APP_ONE')\nos.getenv('APP_TWO')\n"})
            base = repo.commit()
            self.assertEqual(len(repo.run("env_vars.py").stdout.strip().splitlines()), 2)
            self.assertEqual(repo.run("env_vars.py", "--since", base).stdout, "")
            repo.write({"b.py": "import os\nos.getenv('APP_THREE')\n"})
            out = repo.run("env_vars.py", "--since", base).stdout
            self.assertEqual(out.strip(), "b.py:2: `APP_THREE` is read here but in no env template, deploy file or doc")


if __name__ == "__main__":
    unittest.main()
