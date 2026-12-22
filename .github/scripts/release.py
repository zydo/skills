"""Plan, package and publish independent skill releases from a main push."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from validate_skills import ROOT, SKILLS, frontmatter, skill_version

REPO = "zydo/skills"
URL = f"https://github.com/{REPO}"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def versions():
    result = {}
    for path in sorted(SKILLS.glob("*/SKILL.md")):
        data = frontmatter(path.read_text())
        if data["name"] != path.parent.name:
            raise ValueError(f"Invalid directory for {path}")
        result[data["name"]] = skill_version(data)
    return result


def catalog(text, current):
    for name, version in current.items():
        heading = f"### [{name}](skills/{name}/)"
        badge = (
            f'[<img alt="{name} v{version}" align="absmiddle" '
            f'src="https://img.shields.io/badge/v{version}-1a7f37'
            '?style=for-the-badge">]'
            f"({URL}/releases/tag/{name}-v{version})"
        )
        text, count = re.subn(
            rf"^{re.escape(heading)}(?: \[(?:!\[|<img ).*)?$",
            f"{heading} {badge}",
            text,
            flags=re.M,
        )
        if count != 1:
            raise ValueError(f"Expected one README heading for {name}")
    return text


def number(version):
    return tuple(map(int, version.split(".")))


def plan(current, previous, tags):
    pending = []
    for name, version in current.items():
        old = previous.get(name)
        if old == version:
            continue
        prefix = f"{name}-v"
        tag = prefix + version
        released = [
            t
            for t in tags
            if t.startswith(prefix)
            and re.fullmatch(r"[0-9]+[.][0-9]+[.][0-9]+", t[len(prefix) :])
        ]
        last = max(released, key=lambda t: number(t[len(prefix) :]), default=None)
        if old and number(version) <= number(old):
            raise ValueError(f"{name}: version must increase from {old}")
        if last == tag and tags[tag] == git("rev-parse", "HEAD"):
            continue  # A previous attempt already published this skill.
        if last and number(version) <= number(last[len(prefix) :]):
            raise ValueError(f"{name}: version must exceed {last}")
        pending.append((name, tag, last))
    return pending


def notes(name, tag, last):
    folder = f"skills/{name}"
    if last:
        changes = git("log", "--format=- %s (%h)", f"{last}..HEAD", "--", folder)
        intro = f"## Changes since {last}\n\n{changes}"
    else:
        summary = (
            (ROOT / "README.md").read_text().split(f"### [{name}]")[1].split("\n\n")[1]
        )
        intro = f"Initial release of **{name}**.\n\n{summary}"
    return (
        f"{intro}\n\n## Install this version\n\n"
        f"```sh\nnpx skills add {URL}/tree/{tag}/{folder}\n```\n\n"
        f"[Skill documentation]({URL}/blob/{tag}/{folder}/README.md) · "
        f"[MITNC license]({URL}/blob/{tag}/LICENSE)\n\n"
        f"Download `{tag}.zip` for this skill alone. GitHub’s source archives contain the full repository."
    )


def package(name, path):
    git(
        "archive",
        "--format=zip",
        f"--output={path}",
        f"--prefix={name}/",
        "--add-file=LICENSE",
        f"HEAD:skills/{name}",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--update-readme", action="store_true")
    parser.add_argument("--base", help="Commit before the push")
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    current = versions()
    readme = ROOT / "README.md"
    updated = catalog(readme.read_text(), current)
    if args.update_readme:
        readme.write_text(updated)
        return
    if readme.read_text() != updated:
        raise SystemExit("Run python .github/scripts/release.py --update-readme")
    if not args.base:
        if args.publish:
            parser.error("--publish requires --base")
        return

    previous = {}
    files = set(git("ls-tree", "-r", "--name-only", args.base, "skills").splitlines())
    for name in current:
        path = f"skills/{name}/SKILL.md"
        if path in files:
            data = frontmatter(git("show", f"{args.base}:{path}"))
            if "version" in data.get("metadata", {}):
                previous[name] = skill_version(data)
    tags = dict(
        line.split()
        for line in git(
            "tag", "-l", "--format=%(refname:short) %(objectname)"
        ).splitlines()
    )
    for name, tag, last in plan(current, previous, tags):
        body = notes(name, tag, last)
        print(tag, body, sep="\n", flush=True)
        if args.publish:
            with tempfile.TemporaryDirectory() as tmp:
                archive = Path(tmp) / f"{tag}.zip"
                package(name, archive)
                subprocess.run(
                    [
                        "gh",
                        "release",
                        "create",
                        tag,
                        str(archive),
                        "--repo",
                        REPO,
                        "--target",
                        git("rev-parse", "HEAD"),
                        "--title",
                        tag,
                        "--latest=false",
                        "--notes-file",
                        "-",
                    ],
                    input=body,
                    text=True,
                    check=True,
                )


if __name__ == "__main__":
    main()
