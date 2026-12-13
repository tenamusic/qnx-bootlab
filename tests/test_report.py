"""Report tests — run with ``python -m unittest discover -s tests -v``
from the qnx-bootlab directory."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from qnx_bootlab.audit import audit
from qnx_bootlab.parser import parse_buildfile
from qnx_bootlab.report import render_report, render_summary

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


class TestReport(unittest.TestCase):
    def test_broken_report_is_no_go(self):
        build = parse_buildfile(os.path.join(FIXTURES, "broken.build"))
        findings = audit(build)
        html = render_report(build, findings)
        self.assertIn("NO-GO", html)
        self.assertIn("BOOT-002", html)
        self.assertIn("PERM-002", html)
        self.assertIn("broken-script", html)
        self.assertIn("Verdict", html)

    def test_clean_report_is_go(self):
        build = parse_buildfile(os.path.join(FIXTURES, "smoke.build"))
        findings = audit(build)
        html = render_report(build, findings)
        self.assertIn("Verdict: GO", html)

    def test_summary_counts(self):
        build = parse_buildfile(os.path.join(FIXTURES, "broken.build"))
        findings = audit(build)
        summary = render_summary(build, findings)
        self.assertIn("error(s)", summary)
        self.assertIn("NO-GO", summary)


if __name__ == "__main__":
    unittest.main()
