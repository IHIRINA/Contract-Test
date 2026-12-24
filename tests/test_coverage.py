"""Owner 王毅达: coverage lifecycle, HTML export and source selection."""

import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contract_test.coverage_tracker import CoverageTracker

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess:
    """Run the real entry point so coverage starts before the target import."""
    return subprocess.run(
        [sys.executable, "main.py", *args],
        cwd=PROJECT_ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60,
    )


class CoverageTrackerTest(unittest.TestCase):
    def test_stop_saves_data_file_in_output_dir(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "nested" / "artifacts"
            tracker = CoverageTracker(["examples"], output)
            tracker.start()
            tracker.stop()
            self.assertTrue((output / ".coverage").exists())

    def test_unknown_source_is_explained_and_skips_html(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "artifacts"
            html = Path(directory) / "htmlcov"
            # A typo in --coverage-source must degrade to a message, not a crash.
            tracker = CoverageTracker(["no_such_source"], output)
            tracker.start()
            tracker.stop()

            stream = io.StringIO()
            tracker.report(stream)
            self.assertIn("No target source lines were recorded", stream.getvalue())
            self.assertIsNone(tracker.html_report(html))
            self.assertFalse((html / "index.html").exists())


class HtmlReportTest(unittest.TestCase):
    def test_html_report_lists_measured_file(self):
        with tempfile.TemporaryDirectory() as directory:
            html = Path(directory) / "htmlcov"
            process = run_cli("examples.math_ops_test", "--coverage-source", "examples", "--html-dir", str(html))
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            index = html / "index.html"
            self.assertTrue(index.exists(), process.stdout)
            page = index.read_text(encoding="utf-8")
            self.assertIn("math_ops", page)
            self.assertIn("HTML coverage:", process.stdout)

    def test_html_report_is_written_for_failing_run(self):
        with tempfile.TemporaryDirectory() as directory:
            html = Path(directory) / "htmlcov"
            process = run_cli("examples.demo_failures", "--coverage-source", "examples", "--html-dir", str(html))
            self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
            self.assertTrue((html / "index.html").exists())


class CoverageSourceTest(unittest.TestCase):
    def test_naming_the_framework_source_measures_it(self):
        process = run_cli("examples.math_ops_test", "--coverage-source", "contract_test")
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("contract_test", process.stdout)
        self.assertNotIn("No target source lines were recorded", process.stdout)

    def test_framework_is_excluded_when_source_is_the_whole_directory(self):
        process = run_cli("examples.math_ops_test", "--coverage-source", ".")
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertNotIn("contract_test", process.stdout)

    def test_include_framework_forces_own_package(self):
        process = run_cli("examples.math_ops_test", "--coverage-source", ".", "--include-framework")
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("contract_test", process.stdout)

    def test_output_dir_is_created_automatically(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "a" / "b"
            process = run_cli("examples.math_ops_test", "--coverage-source", "examples", "--output-dir", str(output))
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            self.assertTrue((output / ".coverage").exists())

    def test_no_coverage_writes_nothing(self):
        with tempfile.TemporaryDirectory() as directory:
            process = run_cli("examples.math_ops_test", "--no-coverage", "--output-dir", directory)
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_load_failure_still_stops_and_saves_coverage_data(self):
        # The run never reaches the tests, but the meter was started before
        # loading; the finally block must still stop and save it.
        with tempfile.TemporaryDirectory() as directory:
            process = run_cli("examples.not_found", "--coverage-source", "examples",
                              "--output-dir", directory)
            self.assertEqual(process.returncode, 2)
            self.assertTrue((Path(directory) / ".coverage").exists(), process.stderr)


if __name__ == "__main__":
    unittest.main()
