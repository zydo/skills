import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from zipfile import ZipFile

from release import ROOT, catalog, git, package, versions
from validate_skills import skill_version


class Releases(unittest.TestCase):
    def test_versions(self):
        for invalid in ["v1.0.0", "1.2", "01.2.3", "1.0.0-beta", 1, None]:
            with self.assertRaises(ValueError):
                skill_version({"metadata": {"version": invalid}})

    def test_badges(self):
        original = "### [a](skills/a/)\n\nDescription"
        text = catalog(original, {"a": "1.0.0"})
        self.assertEqual(text, catalog(text, {"a": "1.0.0"}))
        updated = catalog(text, {"a": "1.1.0"})
        self.assertIn('align="absmiddle"', updated)
        self.assertIn('src=".github/badges/a.svg"', updated)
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


class ReleaseBatch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init")
        (self.root / ".github/scripts").mkdir(parents=True)
        for script in ("release.py", "validate_skills.py", "badges.py"):
            shutil.copy(
                ROOT / ".github/scripts" / script, self.root / ".github/scripts"
            )
        self.readme = self.root / "README.md"
        self.readme.write_text("")
        self.add_skill("a", "0.10.0")
        self.add_skill("b", "0.1.0")
        self.commit()
        self.git("tag", "a-v0.9.0")
        self.git("tag", "a-v0.10.0")
        self.git("tag", "-a", "b-v0.1.0", "-m", "initial")
        self.base = self.git("rev-parse", "HEAD")

    def git(self, *args):
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.org",
                "-c",
                "commit.gpgsign=false",
                "-c",
                "tag.gpgsign=false",
                "-c",
                "core.hooksPath=/dev/null",
                *args,
            ],
            cwd=self.root,
            text=True,
        ).strip()

    def commit(self, message="fixture"):
        self.git("add", ".")
        self.git("commit", "-qm", message)

    def add_skill(self, name, version):
        folder = self.root / "skills" / name
        folder.mkdir(parents=True)
        (folder / "SKILL.md").write_text(
            f'---\nname: {name}\ndescription: Test\nmetadata:\n  version: "{version}"\n---\n# {name}\n'
        )
        with self.readme.open("a") as f:
            f.write(f"### [{name}](skills/{name}/)\n\nExample\n\n")
        self.cli("--update-readme")

    def cli(self, *args, ok=True):
        base = [] if "--update-readme" in args else ["--base", self.base]
        result = subprocess.run(
            [sys.executable, ".github/scripts/release.py", *base, *args],
            cwd=self.root,
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout if ok else result.stderr

    def test_force_push_fetches_previous_tip_without_moving_refs(self):
        remote = self.root.parent / (self.root.name + "-origin.git")
        self.git("clone", "-q", "--bare", ".", str(remote))
        self.addCleanup(shutil.rmtree, remote)
        self.git("remote", "add", "origin", str(remote))
        head = self.base
        self.base = self.git(
            "--git-dir", str(remote), "commit-tree", "HEAD^{tree}", "-p", head,
            "-m", "old tip",
        )
        self.assertEqual(self.cli(), "")
        self.assertEqual(self.git("cat-file", "-t", self.base), "commit")
        self.assertEqual(self.git("rev-parse", "HEAD"), head)

    def test_unavailable_base_blocks_release(self):
        self.base = "a" * 40
        self.assertIn("Cannot fetch the previous push commit", self.cli(ok=False))

    def test_detect_and_repair_stale_svg(self):
        image = self.root / ".github/badges/a.svg"
        original = image.read_bytes()
        image.write_text("stale")
        self.assertIn("--update-readme", self.cli(ok=False))
        self.cli("--update-readme")
        self.assertEqual(image.read_bytes(), original)

    def test_new_skill_catches_earlier_unreleased_content(self):
        (self.root / "skills/a/guide.md").write_text("new guide")
        self.commit()
        self.base = self.git("rev-parse", "HEAD")
        self.assertEqual(self.cli(), "")
        self.add_skill("c", "0.1.0")
        self.assertIn("0.10.1", self.cli(ok=False))
        self.cli("--prepare")
        self.cli("--prepare")
        output = self.cli()
        self.assertIn("a-v0.10.1", output)
        self.assertIn("V0.10.1", (self.root / ".github/badges/a.svg").read_text())
        self.assertIn("c-v0.1.0", output)
        self.assertNotIn("b-v", output)
        self.commit()
        self.git("tag", "a-v0.10.1")
        self.assertNotIn("a-v0.10.1", self.cli())
        self.assertIn("c-v0.1.0", self.cli())

    def test_explicit_version_and_pending_file(self):
        a = self.root / "skills/a/SKILL.md"
        a.write_text(a.read_text().replace("0.10.0", "1.0.0") + "Feature\n")
        (self.root / "skills/b/new.md").write_text("pending")
        self.cli("--update-readme")
        self.assertIn("0.1.1", self.cli(ok=False))
        self.cli("--prepare")
        self.assertIn("a-v1.0.0", self.cli())
        self.assertIn("b-v0.1.1", self.cli())

    def test_only_is_explicit_and_limited_to_one_release(self):
        for name in ("a", "b"):
            (self.root / f"skills/{name}/guide").write_text("guide")
        self.cli("--prepare", "--only", "b")
        self.assertIn("0.10.1", self.cli(ok=False))
        self.assertIn("b-v0.1.1", self.cli("--only", "b"))
        self.commit("release b\n\nRelease-Only: b")
        self.assertIn("b-v0.1.1", self.cli())
        self.base = self.git("rev-parse", "HEAD")
        self.git("tag", "b-v0.1.1")
        self.cli("--prepare")
        self.assertIn("a-v0.10.1", self.cli())

    def test_publish_marks_only_the_last_skill_latest(self):
        shutil.copy(ROOT / "LICENSE", self.root)
        for name in ("a", "b"):
            (self.root / f"skills/{name}/guide").write_text("guide")
        self.cli("--prepare")
        self.commit()
        # Stand in for gh so the test never publishes anything.
        bin_dir = self.root.parent / (self.root.name + "-bin")
        bin_dir.mkdir()
        self.addCleanup(shutil.rmtree, bin_dir)
        log = bin_dir / "log"
        gh = bin_dir / "gh"
        gh.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n')
        gh.chmod(0o755)
        path = f"{bin_dir}{os.pathsep}{os.environ['PATH']}"
        with mock.patch.dict(os.environ, PATH=path):
            self.cli("--publish")
        first, last = log.read_text().splitlines()
        self.assertIn("release create a-v0.10.1", first)
        self.assertIn("--latest=false", first)
        self.assertIn("release create b-v0.1.1", last)
        self.assertIn("--latest=true", last)

    def test_reject_empty_bumps_downgrades_and_reused_tags(self):
        a = self.root / "skills/a/SKILL.md"
        original = a.read_text()
        for version in ("0.10.1", "0.9.0"):
            a.write_text(original.replace("0.10.0", version))
            self.cli("--update-readme")
            self.cli(ok=False)
        a.write_text(original.replace("0.10.0", "0.10.1") + "Feature\n")
        self.cli("--update-readme")
        self.git("tag", "a-v0.10.1")
        self.commit()
        self.assertIn("already exists", self.cli(ok=False))
