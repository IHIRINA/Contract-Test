"""Owner 王毅达: CLI argument handling, exit codes and entry points."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contract_test.cli import main

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_main(*args: str) -> tuple[int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(list(args))
    return code, stdout.getvalue(), stderr.getvalue()


class ArgumentTest(unittest.TestCase):
    def test_missing_module_exits_with_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main([])
        self.assertEqual(caught.exception.code, 2)

    def test_unknown_flag_exits_with_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as caught:
                main(["--bogus", "examples.math_ops_test"])
        self.assertEqual(caught.exception.code, 2)

    def test_no_coverage_ignores_coverage_source_with_warning(self):
        code, _, stderr = run_main("examples.math_ops_test", "--no-coverage", "--coverage-source", "examples")
        self.assertEqual(code, 0)
        self.assertIn("--coverage-source is ignored", stderr)

    def test_no_coverage_ignores_html_dir_with_warning(self):
        code, stdout, stderr = run_main("examples.math_ops_test", "--no-coverage", "--html-dir", "htmlcov")
        self.assertEqual(code, 0)
        self.assertIn("--html-dir is ignored", stderr)
        self.assertNotIn("HTML coverage:", stdout)

    def test_no_coverage_ignores_include_framework_with_warning(self):
        code, _, stderr = run_main("examples.math_ops_test", "--no-coverage", "--include-framework")
        self.assertEqual(code, 0)
        self.assertIn("--include-framework is ignored", stderr)

    def test_missing_coverage_source_warns_but_still_runs(self):
        with tempfile.TemporaryDirectory() as directory:
            code, _, stderr = run_main("examples.math_ops_test", "--output-dir", directory)
        self.assertEqual(code, 0)
        self.assertIn("measuring the whole working directory", stderr)


class ReportTest(unittest.TestCase):
    def test_verbose_keeps_exit_code_and_shows_traceback(self):
        code, stdout, _ = run_main("examples.demo_failures", "--no-coverage", "--verbose")
        self.assertEqual(code, 1)
        self.assertIn("Traceback", stdout)

    def test_json_creates_missing_parent_directories(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "deep" / "nested" / "report.json"
            code, _, _ = run_main("examples.math_ops_test", "--no-coverage", "--json", str(target))
            self.assertEqual(code, 0)
            data = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(data["tests_run"], 2)
            self.assertTrue(data["successful"])

    def test_unwritable_json_reports_configuration_error_after_failure(self):
        # Documented precedence: a report that cannot be written is code 2 even
        # though the tests themselves failed, because the run was not delivered.
        with tempfile.TemporaryDirectory() as directory:
            code, stdout, stderr = run_main("examples.demo_failures", "--no-coverage", "--json", directory)
        self.assertEqual(code, 2)
        self.assertIn("FAILED", stdout)
        self.assertIn("Configuration error", stderr)

    def test_output_dir_pointing_to_a_file_is_a_configuration_error(self):
        with tempfile.TemporaryDirectory() as directory:
            blocker = Path(directory) / "blocker"
            blocker.write_text("", encoding="utf-8")
            code, _, stderr = run_main("examples.math_ops_test", "--output-dir", str(blocker))
        self.assertEqual(code, 2)
        self.assertIn("Configuration error", stderr)

    def test_empty_module_is_a_configuration_error(self):
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / "empty_module.py"
            module.write_text("VALUE = 1\n", encoding="utf-8")
            sys.path.insert(0, directory)
            self.addCleanup(sys.path.remove, directory)
            self.addCleanup(sys.modules.pop, "empty_module", None)
            code, _, stderr = run_main("empty_module", "--no-coverage")
        self.assertEqual(code, 2)
        self.assertIn("No test_* methods", stderr)

    def test_module_exiting_during_import_is_a_configuration_error(self):
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / "quitting_module.py"
            module.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
            sys.path.insert(0, directory)
            self.addCleanup(sys.path.remove, directory)
            self.addCleanup(sys.modules.pop, "quitting_module", None)
            code, _, stderr = run_main("quitting_module", "--no-coverage")
        self.assertEqual(code, 2)
        # Since the loader wraps SystemExit raised during import, the error text
        # comes from loader.py; cli.py keeps its own SystemExit guard as a net.
        self.assertIn("Cannot load quitting_module", stderr)
        self.assertIn("SystemExit", stderr)


def test_module_beside_the_working_directory_is_importable(self):
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / "beside_module.py"
            module.write_text(
                "import unittest\n\n"
                "class BesideTest(unittest.TestCase):\n"
                "    def test_ok(self):\n"
                "        pass\n",
                encoding="utf-8",
            )
            previous = Path.cwd()
            os.chdir(directory)
            self.addCleanup(os.chdir, previous)
            self.addCleanup(sys.modules.pop, "beside_module", None)
            code, stdout, _ = run_main("beside_module", "--no-coverage")
        self.assertEqual(code, 0)
        self.assertIn("Ran 1 test", stdout)


class EntryPointTest(unittest.TestCase):
    def test_python_dash_m_runs_the_package(self):
        process = subprocess.run(
            [sys.executable, "-m", "contract_test", "examples.math_ops_test", "--no-coverage"],
            cwd=PROJECT_ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60,
        )
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("Ran 2 tests", process.stdout)


if __name__ == "__main__":
    unittest.main()