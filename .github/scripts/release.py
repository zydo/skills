"""Plan, package and publish independent skill releases from a main push."""

import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from badges import static_badges
from validate_skills import ROOT, SKILLS, frontmatter, skill_version

REPO = "zydo/skills"
URL = f"https://github.com/{REPO}"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def ensure_base(base):
    # A force push can leave the event's previous tip outside all fetched refs.
    # Fetch only the exact object so the version comparison keeps its meaning.
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        return
    if subprocess.run(
        ["git", "cat-file", "-e", f"{base}^{{commit}}"], cwd=ROOT,
        stderr=subprocess.DEVNULL,
    ).returncode:
        try:
            git("fetch", "--no-tags", "--no-write-fetch-head", "origin", base)
        except subprocess.CalledProcessError as error:
            raise SystemExit(f"Cannot fetch the previous push commit {base}") from error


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
            f'src=".github/badges/{name}.svg">]'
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


def latest_tags():
    result = {}
    for tag in git("tag", "--list", "*-v*").splitlines():
        match = re.fullmatch(r"(.+)-v([0-9]+\.[0-9]+\.[0-9]+)", tag)
        if match:
            name, version = match.groups()
            if name not in result or number(version) > number(result[name]):
                result[name] = version
    return result


def replace_version(text, old, new):
    header, end, body = text.partition("\n---\n")
    updated, count = re.subn(
        rf'(?m)^(  version: "){re.escape(old)}("$)', rf"\g<1>{new}\2", header
    )
    if not end or count != 1 or skill_version(frontmatter(updated + end)) != new:
        raise ValueError(f'Expected a quoted metadata.version of "{old}"')
    return updated + end + body


def changed(name, tag, old, version):
    folder = f"skills/{name}"
    path = f"{folder}/SKILL.md"
    if git("ls-files", "--others", "--exclude-standard", "--", folder):
        return True
    files = git("diff", "--no-renames", "--name-only", tag, "--", folder)
    if not files or files != path or old == version:
        return bool(files)
    # Exclude a version-only edit from the release contents.
    original = subprocess.check_output(["git", "show", f"{tag}:{path}"], cwd=ROOT)
    return (
        replace_version(original.decode(), old, version).encode()
        != (ROOT / path).read_bytes()
    )


def plan(current, previous, *, prepare=False, only=None):
    bumped = {name for name in current if current[name] != previous.get(name)}
    if not prepare and not bumped:
        return {}
    if only is not None:
        if not only or only - current.keys() or bumped - only:
            raise ValueError(
                "Invalid Release-Only scope or version changes outside scope"
            )
    latest = latest_tags()
    pending = {}
    errors = []
    for name, version in current.items():
        if only is not None and name not in only:
            continue
        old = previous.get(name)
        if old and number(version) < number(old):
            errors.append(f"{name}: cannot decrease from {old}")
            continue
        last = latest.get(name)
        if last is None:
            if version != "0.1.0":
                errors.append(f"{name}: expected initial version 0.1.0")
            else:
                pending[name] = (version, None)
            continue
        tag = f"{name}-v{last}"
        if number(version) < number(last):
            errors.append(f"{name}: version is behind {tag}")
            continue
        if version == last and name in bumped:
            if git("rev-parse", tag + "^{commit}") != git("rev-parse", "HEAD"):
                errors.append(f"{name}: tag {tag} already exists")
                continue
        if not changed(name, tag, last, version):
            if version != last:
                errors.append(f"{name}: no content changes since {tag}, keep {last}")
            continue
        if version == last:
            major, minor, patch = number(last)
            version = f"{major}.{minor}.{patch + 1}"
            if not prepare:
                errors.append(
                    f"{name}: changes since {tag} require {version} by default"
                )
                continue
        pending[name] = (version, tag)
    if errors:
        raise ValueError("Release blocked before publication:\n" + "\n".join(errors))
    return pending


def prepare_release(current, pending, readme):
    edits = {}
    target = current.copy()
    for name, (version, _) in pending.items():
        print(f"{name}: {version}")
        if version != current[name]:
            path = SKILLS / name / "SKILL.md"
            edits[path] = replace_version(
                path.read_bytes().decode(), current[name], version
            )
            target[name] = version
    write_catalog(readme, target, edits)


def badge_files(current):
    return {
        ROOT / ".github/badges" / name: text
        for name, text in static_badges(current).items()
    }


def write_catalog(readme, target, edits):
    edits[readme] = catalog(readme.read_text(), target)
    edits.update(badge_files(target))
    for path, text in edits.items():
        if not path.exists() or path.read_bytes() != text.encode():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode())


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
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--update-readme", action="store_true")
    modes.add_argument(
        "--prepare", action="store_true", help="apply missing patch bumps and badges"
    )
    parser.add_argument(
        "--only", nargs="+", help="explicitly limit local preparation or preview"
    )
    parser.add_argument("--base", help="Commit before the push")
    modes.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    current = versions()
    readme = ROOT / "README.md"
    updated = catalog(readme.read_text(), current)
    if args.update_readme:
        write_catalog(readme, current, {})
        return
    if not args.prepare and (
        readme.read_text() != updated
        or any(
            not path.is_file() or path.read_text() != text
            for path, text in badge_files(current).items()
        )
    ):
        raise SystemExit("Run python .github/scripts/release.py --update-readme")
    if not args.base:
        if args.publish or args.prepare or args.only:
            parser.error("release operations require --base")
        return

    ensure_base(args.base)
    previous = {}
    files = set(git("ls-tree", "-r", "--name-only", args.base, "skills").splitlines())
    for name in current:
        path = f"skills/{name}/SKILL.md"
        if path in files:
            data = frontmatter(git("show", f"{args.base}:{path}"))
            if "version" in data.get("metadata", {}):
                previous[name] = skill_version(data)
    if args.publish and args.only:
        parser.error("use a Release-Only commit trailer for publication")
    only = set(args.only) if args.only else None
    if (
        not args.prepare
        and not only
        and git("rev-parse", args.base) != git("rev-parse", "HEAD")
    ):
        scope = git("log", "-1", "--format=%(trailers:key=Release-Only,valueonly)")
        if scope:
            only = set(scope.split())
    try:
        pending = plan(current, previous, prepare=args.prepare, only=only)
        if args.prepare:
            prepare_release(current, pending, readme)
            return
    except ValueError as error:
        raise SystemExit(str(error)) from error
    for name, (version, last) in pending.items():
        tag = f"{name}-v{version}"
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
                        # GitHub lists same-day tags in reverse name order, so the
                        # last skill of a batch heads the releases page.
                        f"--latest={str(name == list(pending)[-1]).lower()}",
                        "--notes-file",
                        "-",
                    ],
                    input=body,
                    text=True,
                    check=True,
                )


if __name__ == "__main__":
    main()
