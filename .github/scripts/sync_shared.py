"""Use the distributed feedback tool and template for this catalog."""

import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills/skill-feedback-loop"
TEMPLATE = SKILL / "assets/feedback.md"
REPO = "zydo/skills"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check without writing")
    parser.add_argument("--dry-run", action="store_true", help="preview local changes")
    args = parser.parse_args()
    command = [
        sys.executable,
        str(SKILL / "scripts/feedback.py"),
        "audit" if args.check else "update",
        "skills",
        "--repo",
        REPO,
    ]
    if args.dry_run:
        command.append("--dry-run")
    with tempfile.TemporaryDirectory() as directory:
        if not args.check and (ROOT / ".git").exists():
            old = subprocess.run(
                ["git", "show", f"HEAD:{TEMPLATE.relative_to(ROOT)}"],
                cwd=ROOT,
                capture_output=True,
            )
            if old.returncode == 0:
                previous = Path(directory) / "previous.md"
                previous.write_bytes(
                    old.stdout.replace(
                        b"{{UPSTREAM_URL}}", f"https://github.com/{REPO}".encode()
                    )
                )
                command.extend(["--previous", str(previous)])
        return subprocess.call(command, cwd=ROOT)


if __name__ == "__main__":
    sys.exit(main())
