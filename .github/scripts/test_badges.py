import unittest
from xml.etree import ElementTree

from badges import ci_badge


class Badges(unittest.TestCase):
    def test_main_status(self):
        for validate, tests, expected, color in (
            ("success", "success", "passing", "#44BB00"),
            ("success", "failure", "failing", "#E05D44"),
            ("failure", "success", "failing", "#E05D44"),
            ("success", "timed_out", "failing", "#E05D44"),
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

    def test_unfinished_checks_preserve_the_badge(self):
        self.assertEqual(ci_badge([]), "")
        for name in ("Tests", "Validate"):
            other = "Tests" if name == "Validate" else "Validate"
            for conclusion in ("success", "failure", "cancelled"):
                done = dict(name=other, status="completed", conclusion=conclusion)
                self.assertEqual(ci_badge([done]), "")
                for state in ("queued", "in_progress", "waiting", "pending", "completed"):
                    partial = dict(name=name, status=state, conclusion=None)
                    self.assertEqual(ci_badge([done, partial]), "")

    def test_new_attempt_supersedes_finished_run(self):
        done = dict(name="Tests", status="completed", conclusion="success", id=1)
        validate = dict(done, name="Validate")
        retry = dict(done, status="in_progress", conclusion=None, run_attempt=2)
        for runs in ([done, retry], [retry, done]):
            self.assertEqual(ci_badge([validate, *runs]), "")
