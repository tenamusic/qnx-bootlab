"""Audit-rule tests — run with ``python -m unittest discover -s tests -v``
from the qnx-bootlab directory."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from qnx_bootlab.audit import audit
from qnx_bootlab.parser import parse_buildfile, parse_buildfile_text

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


def rules(findings):
    return {f.rule for f in findings}


def by_rule(findings, rule):
    return [f for f in findings if f.rule == rule]


class TestBrokenFixture(unittest.TestCase):
    def setUp(self):
        self.build = parse_buildfile(os.path.join(FIXTURES, "broken.build"))
        self.findings = audit(self.build)

    def test_procnto_not_last(self):
        self.assertIn("BOOT-002", rules(self.findings))

    def test_plain_procnto_on_x86_64(self):
        self.assertIn("BOOT-003", rules(self.findings))

    def test_no_exec_bit_in_bin(self):
        self.assertIn("PERM-001", rules(self.findings))

    def test_setuid_world_writable(self):
        self.assertIn("PERM-002", rules(self.findings))

    def test_devb_without_libcam(self):
        self.assertIn("DEV-001", rules(self.findings))

    def test_script_missing_binary(self):
        script = by_rule(self.findings, "SCRIPT-001")
        self.assertTrue(any("missing-tool" in f.message for f in script))

    def test_no_false_positive_for_good_tool(self):
        perm = [f for f in self.findings
                if f.rule in ("PERM-001", "PERM-002")]
        self.assertFalse(any("good-tool" in f.message for f in perm))

    def test_display_msg_is_builtin_not_flagged(self):
        self.assertFalse(any("display_msg" in f.message
                             for f in self.findings))


class TestCleanBuildfile(unittest.TestCase):
    def test_smoke_buildfile_has_no_errors(self):
        build = parse_buildfile(os.path.join(FIXTURES, "smoke.build"))
        findings = audit(build)
        errors = [f for f in findings if f.severity == "error"]
        self.assertEqual(errors, [])

    def test_missing_procnto_is_error(self):
        text = ("[virtual=x86_64,multiboot] boot = {\n"
                "    startup-x86\n}\n")
        findings = audit(parse_buildfile_text(text))
        self.assertIn("BOOT-001", rules(findings))
        self.assertEqual(by_rule(findings, "BOOT-001")[0].severity, "error")

    def test_missing_startup_is_warning(self):
        text = ("[virtual=x86_64,multiboot] boot = {\n"
                "    procnto-smp-instr\n}\n")
        findings = audit(parse_buildfile_text(text))
        self.assertIn("BOOT-004", rules(findings))

    def test_missing_host_file_with_existing_search_dir_is_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.mkdir(os.path.join(tmp, "hostfiles"))
            path = os.path.join(tmp, "t.build")
            with open(path, "w") as fh:
                fh.write("[search=./hostfiles]\nabsent.bin\n")
            findings = audit(parse_buildfile(path))
            file_errs = [f for f in by_rule(findings, "FILE-001")
                         if f.severity == "error"]
            self.assertTrue(any("absent.bin" in f.message
                                for f in file_errs))

    def test_every_finding_carries_doc_and_fix(self):
        build = parse_buildfile(os.path.join(FIXTURES, "broken.build"))
        for f in audit(build):
            self.assertTrue(f.doc, f.rule)
            self.assertTrue(f.fix, f.rule)


if __name__ == "__main__":
    unittest.main()
