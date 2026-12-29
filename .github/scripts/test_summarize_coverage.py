from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from summarize_coverage import coverage_rows, main


class CoverageSummaryTest(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.report = Path(directory, "jacoco.xml")

    def test_formats_report_totals_and_ignores_nested_counters(self):
        self.report.write_text("""\
<report name="elib">
    <package name="dev/elpu7/elib"><counter type="LINE" covered="1" missed="0"/></package>
    <counter type="LINE" covered="60" missed="40"/>
    <counter type="BRANCH" covered="1" missed="2"/>
    <counter type="METHOD" covered="0" missed="10"/>
    <counter type="INSTRUCTION" covered="999" missed="1"/>
</report>
""", encoding="utf-8")
        self.assertEqual(coverage_rows(self.report), [
            "| Line coverage | 60.00% (60/100) |",
            "| Branch coverage | 33.33% (1/3) |",
            "| Method coverage | 0.00% (0/10) |",
            "| Instruction coverage | 99.90% (999/1000) |",
        ])

    def test_absent_or_empty_counter_has_no_percentage(self):
        self.report.write_text("""\
<report><counter type="LINE" covered="3" missed="0"/>
<counter type="BRANCH" covered="0" missed="0"/></report>
""", encoding="utf-8")
        rows = coverage_rows(self.report)
        self.assertIn("| Branch coverage | N/A (no items) |", rows)
        self.assertIn("| Method coverage | N/A (no items) |", rows)

    def test_missing_report_is_explicitly_unavailable(self):
        summary = StringIO()
        with redirect_stdout(summary):
            self.assertEqual(main([str(self.report)]), 0)
        self.assertIn("Unavailable (XML report was not generated)", summary.getvalue())

    def test_invalid_report_is_explicitly_unavailable(self):
        for contents in ("<report", "<report/>",
                         '<report><counter type="LINE" covered="-1" missed="3"/></report>'):
            with self.subTest(contents=contents):
                summary = StringIO()
                self.report.write_text(contents, encoding="utf-8")
                with redirect_stdout(summary), redirect_stderr(StringIO()):
                    self.assertEqual(main([str(self.report)]), 1)
                self.assertIn("Unavailable (could not read XML report)", summary.getvalue())
