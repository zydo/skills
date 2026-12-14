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
    demos = SKILLS / "font-scheme/assets/demos"
    files = tracked()
    pages = {f for f in files if f.parent == demos and f.suffix == ".html"}
    images = {f for f in files if f.parent == demos and f.suffix == ".png"}
    missing = {f.with_suffix(".png") for f in pages} ^ images
    if not pages or missing:
        raise SystemExit(f"Check demo pairs: {sorted(p.name for p in missing)}")
    for page in sorted(pages):
        try:
            check_html(page.read_text())
            check_png(page.with_suffix(".png"))
        except Exception as exc:
            raise SystemExit(f"{page.name}: {exc}") from exc
    print(f"Verified {len(pages)} HTML/PNG pairs")
