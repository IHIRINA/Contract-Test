"""Owner 王毅达: end-to-end runs through the real entry point (subprocess).

These tests exercise exactly the commands printed in README, so a broken
documented command fails CI instead of failing the reader.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def run_main(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "main.py", *args],
        cwd=PROJECT_ROOT, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=60,
    )


class DocumentedCommandTest(unittest.TestCase):
    def test_passing_demo_reports_two_tests(self):
        process = run_main("examples.math_ops_test", "--coverage-source", "examples")
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("Ran 2 tests", process.stdout)
        self.assertIn("math_ops.py", process.stdout)

    def test_failing_demo_reports_four_events_with_exit_code_one(self):
        process = run_main("examples.demo_failures", "--coverage-source", "examples")
        self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
        self.assertIn("contract_violation=2", process.stdout)
        self.assertIn("assertion_failure=1", process.stdout)
        self.assertIn("x was -5", process.stdout)

    def test_missing_module_explains_the_problem_and_exits_two(self):
        process = run_main("examples.not_found", "--no-coverage")
        self.assertEqual(process.returncode, 2)
        self.assertIn("Configuration error", process.stderr)

    def test_demo_run_writes_json_and_coverage_data(self):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "demo.json"
            process = run_main("examples.demo_failures", "--coverage-source", "examples",
                               "--output-dir", directory, "--json", str(report))
            self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
            data = json.loads(report.read_text(encoding="utf-8"))
            self.assertFalse(data["successful"])
            self.assertEqual(sorted(record["status"] for record in data["records"]),
                             ["assertion_failure", "contract_violation", "contract_violation", "error"])
            self.assertTrue((Path(directory) / ".coverage").exists())

    def test_boundary_cases_demo_passes(self):
        process = run_main("examples.boundary_cases_test", "--no-coverage")
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("Ran 2 tests", process.stdout)

    def test_nested_contract_demo_covers_the_whole_example_package(self):
        process = run_main("examples.complex_contracts_test", "--coverage-source", "examples")
        self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
        self.assertIn("Ran 5 tests", process.stdout)
        self.assertIn("100%", process.stdout)

    def test_module_without_tests_is_a_configuration_error(self):
        process = run_main("examples.batch_ops", "--no-coverage")
        self.assertEqual(process.returncode, 2)
        self.assertIn("No test_* methods", process.stderr)

    def test_verbose_adds_tracebacks_without_changing_the_exit_code(self):
        quiet = run_main("examples.demo_failures", "--no-coverage")
        loud = run_main("examples.demo_failures", "--no-coverage", "--verbose")
        self.assertEqual((quiet.returncode, loud.returncode), (1, 1))
        self.assertNotIn("Traceback", quiet.stdout)
        self.assertIn("Traceback", loud.stdout)

class ContractReportIntegrationTest(unittest.TestCase):
    """王毅达's integration checks across 马鑫蕊's structured details, 刘思泽's report and the CLI."""

    def test_json_contract_details_match_console_and_html_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            report = root / "demo.json"
            html = root / "htmlcov"
            process = run_main(
                "examples.demo_failures", "--coverage-source", "examples",
                "--output-dir", directory, "--json", str(report), "--html-dir", str(html),
            )
            self.assertEqual(process.returncode, 1, process.stdout + process.stderr)
            data = json.loads(report.read_text(encoding="utf-8"))
            details = [record["contract"] for record in data["records"] if "contract" in record]
            self.assertEqual(len(details), 2)
            by_kind = {detail["kind"]: detail for detail in details}
            self.assertEqual(set(by_kind), {"require", "ensure"})

            require = by_kind["require"]
            self.assertEqual(require["function"], "examples.math_ops.multiply_by_two")
            self.assertEqual(require["condition"], "x > 0")
            self.assertEqual(require["values"], {"x": "-5"})
            self.assertIn("math_ops.py", require["location"])
            self.assertIn("line 4", require["location"])

            ensure = by_kind["ensure"]
            self.assertEqual(ensure["function"], "examples.math_ops.buggy_multiply_by_two")
            self.assertEqual(ensure["condition"], "result % 2 == 0")
            self.assertEqual(ensure["values"], {"result": "5", "x": "2"})
            self.assertIn("line 11", ensure["location"])

            # Non-contract events never grow a contract key, even if empty.
            for record in data["records"]:
                if record["status"] != "contract_violation":
                    self.assertNotIn("contract", record)

            # The console renderer is fed from the same records.
            self.assertIn("Precondition in examples.math_ops.multiply_by_two", process.stdout)
            self.assertIn("Postcondition in examples.math_ops.buggy_multiply_by_two", process.stdout)
            self.assertIn("Original message:", process.stdout)
            # Failing runs still deliver both artifacts.
            self.assertTrue((root / ".coverage").exists())
            self.assertTrue((html / "index.html").exists())

    def test_notebook_demo_targets_existing_modules(self):
        notebook = PROJECT_ROOT / "demo.ipynb"
        self.assertTrue(notebook.exists(), "delivery requires demo.ipynb")
        data = json.loads(notebook.read_text(encoding="utf-8"))
        code = [cell for cell in data["cells"] if cell["cell_type"] == "code"]
        self.assertGreaterEqual(len(code), 5)
        source = "\n".join("".join(cell["source"]) for cell in code)
        for module in ("examples.math_ops_test", "examples.demo_failures",
                       "examples.complex_contracts_test"):
            self.assertIn(module, source)
            self.assertTrue((PROJECT_ROOT / "examples" / f"{module.split('.')[-1]}.py").exists())


if __name__ == "__main__":
    unittest.main()
    unittest.main()
