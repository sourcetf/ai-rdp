import unittest

from ai_rdp.client import (build_cleanup_line, build_clip_line, build_exec_line,
                           extract_capture)


class CaptureCommandTests(unittest.TestCase):
    TAG = "A1B2C3D4"

    def test_exec_line_redirects_and_marks_end(self):
        line = build_exec_line("whoami /all", self.TAG)
        self.assertIn("cmd /c chcp 65001", line)
        self.assertIn("whoami /all", line)
        self.assertIn(f"airdpr_{self.TAG}.out", line)
        self.assertTrue(line.endswith(f"echo AIRDP-END-{self.TAG}>> \"%TEMP%\\airdpr_{self.TAG}.out\""))

    def test_clip_line_reads_the_temp_file(self):
        line = build_clip_line(self.TAG)
        self.assertEqual(line, f'cmd /c type "%TEMP%\\airdpr_{self.TAG}.out" | clip')

    def test_cleanup_line(self):
        line = build_cleanup_line(self.TAG)
        self.assertIn("del /f /q", line)
        self.assertIn(f"airdpr_{self.TAG}.out", line)


class ExtractTests(unittest.TestCase):
    TAG = "A1B2C3D4"

    def test_extracts_output_before_marker(self):
        text = "line one\r\nline two\r\nAIRDP-END-A1B2C3D4"
        self.assertEqual(extract_capture(text, self.TAG), "line one\r\nline two\r\n")

    def test_marker_without_output(self):
        self.assertEqual(extract_capture("AIRDP-END-A1B2C3D4", self.TAG), "")

    def test_missing_marker_returns_none(self):
        self.assertIsNone(extract_capture("stale clipboard", self.TAG))

    def test_other_tag_is_not_accepted(self):
        self.assertIsNone(extract_capture("AIRDP-END-99999999", self.TAG))


if __name__ == "__main__":
    unittest.main()
