import unittest

from helpers import TempRepo

SHA = "0123456789abcdef0123456789abcdef01234567"

RISKY = """name: triage
on:
  pull_request_target:
    types: [opened]
jobs:
  label:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - uses: docker://alpine:3
      - name: greet
        run: |
          echo "${{ github.event.pull_request.title }}"
          echo "${{ github.sha }}"
      - uses: actions/github-script@%s
        with:
          script: console.log("${{ github.event.comment.body }}")
  other:
    permissions:
      contents: read
    runs-on: ubuntu-latest
    steps:
      - run: echo ok
""" % SHA

CLEAN = """name: ci
on: [push]
permissions:
  contents: read
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@%s # v4
        with:
          persist-credentials: false
      - uses: ./.github/actions/setup
      - env:
          TITLE: ${{ github.event.head_commit.message }}
        run: echo "$TITLE"
""" % SHA


class CiHardeningTests(unittest.TestCase):
    def test_risky_workflow_findings(self):
        with TempRepo() as repo:
            repo.write({".github/workflows/triage.yml": RISKY, ".github/workflows/ci.yml": CLEAN})
            out = repo.run("ci_hardening.py").stdout
        lines = out.strip().splitlines()
        expect = [
            "triage.yml:6: job `label` has no `permissions:`",
            "triage.yml:9: `actions/checkout@v4` is not pinned",
            "triage.yml:9: checkout without `persist-credentials: false`",
            "triage.yml:9: pull_request_target/workflow_run workflow checks out the PR head",
            "triage.yml:12: image `docker://alpine:3` is not pinned by digest",
            "triage.yml:15: `${{ github.event.pull_request.title }}` expands untrusted input inside `run:`",
            "triage.yml:19: `${{ github.event.comment.body }}` expands untrusted input inside `script:`",
        ]
        for fragment in expect:
            self.assertTrue(any(fragment in line for line in lines), f"{fragment!r} not in:\n{out}")
        self.assertEqual(len(lines), len(expect), out)
        self.assertNotIn("ci.yml", out)
        self.assertNotIn("github.sha", out)


if __name__ == "__main__":
    unittest.main()
