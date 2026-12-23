"""Render the README badges. As a CLI, read main's workflow runs from stdin."""

import json
import sys
from html import escape

GREEN = ("#dafbe1", "#116329", "#aceebb")
RED = ("#ffebe9", "#a40e26", "#ffcecb")
GRAY = ("#f6f8fa", "#59636e", "#d1d9e0")


def badge(label, width, palette=GREEN):
    fill, ink, border = palette
    text = escape(label)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="22" role="img" aria-label="{text}">
  <title>{text}</title>
  <rect x=".5" y=".5" width="{width - 1}" height="21" rx="6" fill="{fill}" stroke="{border}"/>
  <text x="50%" y="15" text-anchor="middle" fill="{ink}" font-family="Arial, sans-serif" font-weight="bold" font-size="12">{text}</text>
</svg>
"""


def static_badges(versions):
    images = {"license.svg": badge("License · MITNC", 116)}
    for name, version in versions.items():
        images[f"{name}.svg"] = badge(f"v{version}", 57 + 7 * (len(version) - 5))
    return images


def ci_badge(runs):
    results = {"Validate": None, "Tests": None}
    for run in runs:
        if run["name"] in results and run["status"] == "completed":
            results[run["name"]] = run["conclusion"]
    if all(value == "success" for value in results.values()):
        return badge("CI · passing", 89)
    if any(
        value in ("failure", "timed_out", "action_required", "startup_failure")
        for value in results.values()
    ):
        return badge("CI · failing", 82, RED)
    if None in results.values():
        return badge("CI · pending", 89, GRAY)
    return badge("CI · incomplete", 107, GRAY)


if __name__ == "__main__":
    sys.stdout.write(ci_badge(json.load(sys.stdin)["workflow_runs"]))
