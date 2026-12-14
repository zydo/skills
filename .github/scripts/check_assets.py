"""Check demo pairs and fonts without downloading or rendering any fonts."""

from html.parser import HTMLParser
import re
from urllib.parse import parse_qs, urlsplit

from PIL import Image
from validate_skills import SKILLS, tracked


class Styles(HTMLParser):
    def __init__(self):
        super().__init__()
        self.fonts = set()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "link" and fields.get("rel") == "stylesheet":
            query = urlsplit(fields["href"]).query
            for family in parse_qs(query).get("family", []):
                self.fonts.add(family.split(":")[0])


def check_html(text):
    styles = Styles()
    styles.feed(text)
    used = set(re.findall(r"""font-family:\s*["']([^"']+)["']""", text))
    if not used or used != styles.fonts:
        raise ValueError(
            f"CSS and requested font families differ: {used ^ styles.fonts}"
        )


def check_png(path):
    with Image.open(path, formats=["PNG"]) as image:
        image.verify()
    with Image.open(path, formats=["PNG"]) as image:
        image.load()
        if min(image.size) < 1:
            raise ValueError("empty PNG")


if __name__ == "__main__":
    # One page per writing system and style, named <script>-<style>.html, and
    # one stitched comparison sheet per writing system, named <script>.png.
    demos = SKILLS / "font-scheme/assets/demos"
    files = tracked()
    pages = {f for f in files if f.parent == demos and f.suffix == ".html"}
    sheets = {f for f in files if f.parent == demos and f.suffix == ".png"}
    styles = {}
    for page in pages:
        name, _, style = page.stem.partition("-")
        styles.setdefault(name, set()).add(style)
    if not pages:
        raise SystemExit(f"No demo pages in {demos}")
    missing = {demos / f"{name}.png" for name in styles} ^ sheets
    if missing:
        raise SystemExit(f"Check demo sheets: {sorted(p.name for p in missing)}")
    every = set().union(*styles.values())
    uneven = sorted(name for name, found in styles.items() if found != every)
    if uneven:
        raise SystemExit(f"Writing systems missing a style: {uneven}")
    for page in sorted(pages):
        try:
            check_html(page.read_text())
        except Exception as exc:
            raise SystemExit(f"{page.name}: {exc}") from exc
    for sheet in sorted(sheets):
        try:
            check_png(sheet)
        except Exception as exc:
            raise SystemExit(f"{sheet.name}: {exc}") from exc
    print(f"Verified {len(pages)} demo pages and {len(sheets)} sheets")
