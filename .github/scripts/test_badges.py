import unittest
from xml.etree import ElementTree

from badges import ci_badge


class Badges(unittest.TestCase):
    def test_main_status(self):
        for validate, tests, expected, color in (
            ("success", "success", "passing", "#44BB00"),
            ("success", "failure", "failing", "#E05D44"),
            ("failure", None, "failing", "#E05D44"),
            ("success", "timed_out", "failing", "#E05D44"),
            ("success", None, "pending", "#D97706"),
            ("cancelled", "success", "incomplete", "#6E7781"),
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
                self.assertEqual(svg.attrib["aria-label"], f"CI · {expected.upper()}")
                self.assertEqual(svg.find("{*}path").attrib["fill"], color)
