import tempfile
import unittest
from pathlib import Path

from check_assets import check_html, check_png
from check_public_files import check
from validate_skills import ROOT, links, metadata


class Validation(unittest.TestCase):
    def test_invalid_metadata(self):
        for name in ("Upper", "two--parts", "x" * 65, "-bad"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                metadata(f"---\nname: {name}\ndescription: Example\n---")
        with self.assertRaises(ValueError):
            metadata("---\nname: ok\ndescription: " + "x" * 1025 + "\n---")

    def test_links_include_images_and_ignore_code(self):
        self.assertEqual(
            list(links("![a](a.png) `[b](ignore)` [c](docs/)")), ["a.png", "docs/"]
        )

    def test_public_files(self):
        self.assertEqual(
            len(list(check([ROOT / ".env.local", ROOT / "secrets/key.pem"]))), 2
        )

    def test_font_mismatch(self):
        with self.assertRaises(ValueError):
            check_html(
                '<link rel="stylesheet" href="?family=One"><style>p{font-family:"Two"}</style>'
            )

    def test_corrupt_image(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "demo.png"
            path.write_bytes(b"not a png")
            with self.assertRaises(OSError):
                check_png(path)
