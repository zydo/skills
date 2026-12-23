"""Keep the shared footer in each independently installed skill up to date."""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = "continuous-improvement"
BEGIN = f"<!-- BEGIN SHARED: {NAME} -->"
END = f"<!-- END SHARED: {NAME} -->"


def render(document: str, template: str) -> str:
    if not template.strip():
        raise ValueError("empty shared template")
    body, marker, tail = document.partition(BEGIN)
    if marker:
        # Never discard text after a misplaced footer or between duplicate blocks.
        content, end, extra = tail.partition(END)
        if not end or extra.strip() or BEGIN in content or END in body:
            raise ValueError("expected one shared block at the end of the file")
    elif END in body or "## Continuous improvement" in body.splitlines():
        raise ValueError("missing shared block markers")
    body = body.rstrip("\n")
    return f"{body}\n\n{BEGIN}\n{template.strip()}\n{END}\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="report drift without writing"
    )
    args = parser.parse_args()
    template = (ROOT / ".github/templates" / f"{NAME}.md").read_text(encoding="utf-8")
    updates = {}
    for path in sorted((ROOT / "skills").glob("*/SKILL.md")):
        current = path.read_text(encoding="utf-8")
        try:
            expected = render(current, template)
        except ValueError as error:
            parser.error(f"{path.relative_to(ROOT)}: {error}")
        if current != expected:
            updates[path] = expected

    for path, expected in updates.items():
        if not args.check:
            path.write_text(expected, encoding="utf-8")
        print("Outdated" if args.check else "Updated", path.relative_to(ROOT))
    if args.check and updates:
        print("Run python3 .github/scripts/sync_shared.py")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
