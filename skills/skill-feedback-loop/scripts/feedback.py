"""Manage a terminal feedback block in a skill or a collection of skills."""

import argparse
import difflib
from pathlib import Path
import re
import subprocess
import sys

BEGIN = "<!-- BEGIN SHARED: continuous-improvement -->"
END = "<!-- END SHARED: continuous-improvement -->"
TOKEN = "{{UPSTREAM_URL}}"
DEFAULT = Path(__file__).resolve().parents[1] / "assets/feedback.md"


def github(value):
    value = value.rstrip("/").removesuffix(".git")
    match = re.fullmatch(
        r"(?:(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/))?"
        r"([A-Za-z0-9][-A-Za-z0-9]*/[A-Za-z0-9_.-]+)",
        value,
    )
    if not match or match[1].split("/")[1] in (".", ".."):
        raise ValueError("expected a GitHub OWNER/REPO or a clean GitHub URL")
    return "https://github.com/" + match[1]


def upstream(folder):
    for remote in ("upstream", "origin"):
        result = subprocess.run(
            ["git", "remote", "get-url", remote],
            cwd=folder,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            return github(result.stdout.strip())
    raise ValueError("no GitHub remote found, specify --repo OWNER/REPO")


def read(path):
    return path.read_bytes().decode("utf-8")


def template(path, repo):
    text = read(path).strip()
    if not text or BEGIN in text or END in text:
        raise ValueError("empty template or nested markers")
    count = text.count(TOKEN)
    if count > 1 or (path == DEFAULT and count != 1):
        raise ValueError("expected one upstream placeholder")
    if count:
        if not repo:
            raise ValueError("template requires a repository")
        text = text.replace(TOKEN, repo)
    if repo:
        # A credit line must not mask a second, redirected contribution link.
        # This checks literal web URLs only. Review the instructions separately.
        urls = re.findall(r'https?://[^\s<>()\[\]"`]+', text, re.I)
        if [url.rstrip(".,") for url in urls] != [repo]:
            raise ValueError("expected the upstream repository as the only web URL")
    return text


def discover(target):
    if target.is_symlink():
        raise ValueError(f"refusing symlink: {target}")
    if target.is_file() and target.name == "SKILL.md":
        paths = [target]
    elif (target / "SKILL.md").is_file():
        paths = [target / "SKILL.md"]
    else:
        folder = target / "skills" if (target / "skills").is_dir() else target
        if folder.is_symlink():
            raise ValueError(f"refusing symlink: {folder}")
        paths = sorted(folder.glob("*/SKILL.md"))
    if not paths:
        raise ValueError(f"no skills found under {target}")
    for path in paths:
        if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
            raise ValueError(f"unsafe skill path: {path}")
    return paths


def split(document):
    body, marker, tail = document.partition(BEGIN)
    if marker:
        content, end, extra = tail.partition(END)
        if (
            not end
            or extra.strip()
            or BEGIN in content
            or END in body
            or not body.endswith("\n")
            or not content.startswith(("\n", "\r\n"))
            or not content.endswith("\n")
        ):
            raise ValueError("expected one terminal block with standalone markers")
    if END in body or re.search(
        r"(?im)^#+\s+(continuous improvement|skill feedback|feedback)\s*$", body
    ):
        raise ValueError("unmanaged feedback or damaged markers, review manually")
    return body, content.strip("\r\n") if marker else None


def render(document, desired, action, previous=None):
    newline = "\r\n" if "\r\n" in document else "\n"
    body, existing = split(document)
    desired = desired.replace("\r\n", "\n").replace("\n", newline)
    if existing is not None and existing != desired and action != "audit":
        reviewed = previous is not None and (
            existing.replace("\r\n", "\n") == previous.replace("\r\n", "\n")
        )
        if action != "update" or not reviewed:
            raise ValueError(
                "different footer, inspect with audit --dry-run before updating with --previous"
            )
    if action == "remove":
        return body.removesuffix(newline) if existing is not None else document
    if existing == desired:
        return document
    if existing is None:
        body += newline
    return body + newline.join([BEGIN, desired, END, ""])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["install", "update", "audit", "remove", "template"]
    )
    parser.add_argument("target", type=Path, nargs="?", default=Path("."))
    parser.add_argument(
        "--repo", help="GitHub OWNER/REPO, defaults to upstream then origin"
    )
    parser.add_argument(
        "--template", type=Path, help="shared footer file without markers"
    )
    parser.add_argument(
        "--previous", type=Path, help="reviewed previous footer without markers"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="preview local changes only"
    )
    args = parser.parse_args(argv)
    try:
        repo = github(args.repo) if args.repo else None
        if not repo and (not args.template or TOKEN in read(args.template)):
            repo = upstream(
                args.target.parent if args.target.is_file() else args.target
            )
        desired = template(args.template or DEFAULT, repo)
        if args.action == "template":
            print(desired)
            return 0
        previous = read(args.previous).strip() if args.previous else None
        changes = {}
        errors = []
        paths = discover(args.target)
        for path in paths:
            old = read(path)
            try:
                new = render(old, desired, args.action, previous)
            except ValueError as exc:
                errors.append(f"{path}: {exc}")
                continue
            if old != new:
                changes[path] = new
                if args.dry_run:
                    print(
                        "".join(
                            difflib.unified_diff(
                                old.splitlines(True),
                                new.splitlines(True),
                                fromfile=str(path),
                                tofile=str(path),
                            )
                        ),
                        end="",
                    )
                elif args.action == "audit":
                    print("Missing or outdated:", path)
        if errors:
            raise ValueError("\n".join(errors))
        if not args.dry_run and args.action != "audit":
            for path, new in changes.items():
                path.write_bytes(new.encode("utf-8"))
                print("Updated", path)
        print(f"{len(paths)} skills checked, {len(changes)} differences")
        return int(args.action == "audit" and bool(changes))
    except (ValueError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
