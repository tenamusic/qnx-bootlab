"""Parser tests — run with ``python -m unittest discover -s tests -v``
from the qnx-bootlab directory."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from qnx_bootlab.parser import parse_buildfile, parse_buildfile_text

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


class TestSmokeBuildfile(unittest.TestCase):
    def test_parse_real_smoke_buildfile(self):
        build = parse_buildfile(os.path.join(FIXTURES, "smoke.build"))
        self.assertEqual(len(build.inline_files), 2)
        boot = build.bootstrap
        self.assertIsNotNone(boot)
        self.assertEqual(boot.attrs.get("virtual"), "x86_64,multiboot")
        self.assertIn("startup-x86 -D 8250", boot.block_lines)
        self.assertIn("procnto-smp-instr", boot.block_lines)
        scripts = build.scripts
        self.assertEqual(len(scripts), 1)
        self.assertIn('display_msg "qnx-bootlab mkifs smoke OK"',
                      scripts[0].block_lines)

    def test_comments_and_blank_lines_ignored(self):
        text = "# leading comment\n\n[virtual=x86_64,multiboot] boot = {\n    startup-x86 # trailing\n    procnto-smp-instr\n}\n"
        build = parse_buildfile_text(text)
        self.assertEqual(len(build.bootstrap.block_lines), 2)

    def test_hash_inside_quotes_is_not_a_comment(self):
        text = '[+script] .script = {\n    display_msg "a#b"\n}\n'
        build = parse_buildfile_text(text)
        self.assertIn('display_msg "a#b"', build.scripts[0].block_lines)

    def test_target_host_split(self):
        text = "/bin/sh=/host/bin/sh\nplain-file\n"
        build = parse_buildfile_text(text)
        self.assertEqual(build.files[0].target, "/bin/sh")
        self.assertEqual(build.files[0].host, "/host/bin/sh")
        self.assertEqual(build.files[1].target, "plain-file")

    def test_search_directive_accumulates(self):
        text = "[search=/a:/b]\n[search=/c]\nfoo\n"
        build = parse_buildfile_text(text)
        self.assertEqual(build.search_dirs, ["/a", "/b", "/c"])

    def test_unterminated_inline_file_raises(self):
        with self.assertRaises(Exception):
            parse_buildfile_text("boot = {\n    startup-x86\n")

    def test_host_resolution_and_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            host = os.path.join(tmp, "tool.bin")
            with open(host, "wb") as fh:
                fh.write(b"x" * 1234)
            build_path = os.path.join(tmp, "t.build")
            with open(build_path, "w") as fh:
                fh.write("[search=.]\ntool.bin\n")
            build = parse_buildfile(build_path)
            self.assertEqual(build.files[0].size, 1234)
            self.assertTrue(build.files[0].resolved_host.endswith("tool.bin"))


if __name__ == "__main__":
    unittest.main()
