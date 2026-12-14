"""Report external links and documentation due for review. No credentials required."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import urlsplit

from validate_skills import ROOT, WEB, links, tracked


def check_url(url):
    # Only public HTTPS documentation links from the default branch.
    for method in (["--head"], ["--range", "0-512"]):
        result = subprocess.run(
            [
                "curl",
                "-sL",
                "--proto",
                "=https",
                "--max-redirs",
                "5",
                "--max-time",
                "10",
                "-o",
                os.devnull,
                "-w",
                "%{http_code}",
                *method,
                url,
            ],
            capture_output=True,
            text=True,
        )
        if not result.returncode and result.stdout.startswith("2"):
            return None
    return f"HTTP {result.stdout or 'unknown'} (curl {result.returncode}) {url}"


def review():
    urls = set()
    today = datetime.now(timezone.utc).date()
    for path in sorted(tracked()):
        if path.suffix != ".md":
            continue
        text = path.read_text()
        targets = set(links(text)) | set(re.findall(r'https://[^\s<>()"`]+', text))
        urls.update(
            url.rstrip(".,;") for url in targets if urlsplit(url).scheme == "https"
        )
        if path.parent.name == "references":
            stamp = subprocess.check_output(
                ["git", "log", "-1", "--format=%cs", "--", str(path)],
                cwd=ROOT,
                text=True,
            ).strip()
            if (today - date.fromisoformat(stamp)).days > 180:
                yield f"Review reference last changed {stamp}: {path.relative_to(ROOT)}"
    notes = (WEB / "references/compatibility.md").read_text()
    verified = re.findall(r"^## Verified locally on (\d{4}-\d{2}-\d{2})", notes, re.M)
    if not verified or (today - date.fromisoformat(max(verified))).days > 90:
        yield "Recheck the web stack compatibility baseline (90 days)"
    print(f"Checking {len(urls)} external documentation URLs")
    with ThreadPoolExecutor(max_workers=6) as pool:
        for issue in pool.map(check_url, sorted(urls)):
            if issue:
                yield issue


if __name__ == "__main__":
    issues = list(review())
    for issue in issues:
        print(f"::warning::{issue}")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
            print("## Documentation review", file=summary)
            for issue in issues or ["No outstanding checks"]:
                print(f"- {issue}", file=summary)
