"""Check filenames and workstation paths. Gitleaks separately checks secrets."""

import re
from validate_skills import ROOT, tracked

PRIVATE = re.compile(
    r"(?:/(?:Users|home|Volumes|mnt)/[^/\s]+/|[A-Za-z]:[\\/]Users[\\/][^\\/]+[\\/]|(?:^|[/\\])private-skills[/\\])"
)
BLOCKED = {
    ".localonly",
    ".claude",
    ".DS_Store",
    "node_modules",
    "__pycache__",
    ".venv",
    ".npmrc",
    ".netrc",
    "id_rsa",
    "id_ed25519",
    "credentials.json",
    "secrets",
}


def check(files):
    for path in sorted(files):
        rel = path.relative_to(ROOT)
        if (
            path.is_symlink()
            or BLOCKED.intersection(rel.parts)
            or path.suffix in {".key", ".pem", ".p12", ".pfx", ".pyc"}
            or (
                path.name.startswith(".env")
                and not path.name.endswith((".example", ".sample"))
            )
        ):
            yield f"{rel}: private or generated file"
            continue
        if path.suffix == ".png":
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if PRIVATE.search(line):
                yield f"{rel}:{number}: machine-specific path"


if __name__ == "__main__":
    errors = list(check(tracked()))
    if errors:
        raise SystemExit("\n".join(errors))
