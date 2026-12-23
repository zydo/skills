import unittest
from xml.etree import ElementTree

from badges import ci_badge


class Badges(unittest.TestCase):
    def test_main_status(self):
        for validate, tests, expected, color in (
            ("success", "success", "passing", "#dafbe1"),
            ("success", "failure", "failing", "#ffebe9"),
            ("failure", None, "failing", "#ffebe9"),
            ("success", "timed_out", "failing", "#ffebe9"),
            ("success", None, "pending", "#f6f8fa"),
            ("cancelled", "success", "incomplete", "#f6f8fa"),
        ):
            with self.subTest(validate=validate, tests=tests):
                runs = [
                    {"name": name, "status": "completed", "conclusion": result}
                    for name, result in (
                        ("Validate", validate),
                        ("Tests", tests),
                        ("Release skills", "failure"),
                    )
                    if result
                ]
                svg = ElementTree.fromstring(ci_badge(runs))
                self.assertEqual(svg.attrib["aria-label"], f"CI · {expected}")
                self.assertEqual(svg.find("{*}rect").attrib["fill"], color)
