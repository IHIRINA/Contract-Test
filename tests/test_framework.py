import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contract_test.cli import main
from contract_test.contract_runner import run_suite
from contract_test.engine import describe_contracts
from contract_test.loader import TestLoadError, load_tests as load_module_tests
from examples.math_ops import multiply_by_two


class FrameworkTest(unittest.TestCase):
    def test_loader_order_and_missing_module(self):
        suite = load_module_tests("examples.math_ops_test")
        self.assertEqual([test.id().rsplit(".", 1)[-1] for test in suite],
                         ["test_normal", "test_rejected_input"])
        with self.assertRaises(TestLoadError):
            load_module_tests("examples.module_that_does_not_exist")
        with self.assertRaises(TestLoadError):
            load_module_tests("examples.math_ops")

    def test_exception_classification_preserves_contract_details(self):
        summary = run_suite(load_module_tests("examples.demo_failures"))
        self.assertFalse(summary.successful)
        self.assertEqual(summary.tests_run, 4)
        self.assertEqual([r.status for r in summary.records],
                         ["assertion_failure", "contract_violation", "contract_violation", "error"])
        precondition = summary.records[2]
        self.assertIn("x > 0", precondition.message)
        self.assertIn("-5", precondition.message)

    def test_describe_contracts_does_not_execute_function(self):
        contracts = describe_contracts(multiply_by_two)
        self.assertEqual([c.kind for c in contracts], ["require", "ensure"])
        self.assertIn("x > 0", contracts[0].condition_source)

    def test_fixtures_subtests_and_skips(self):
        lifecycle = []

        class Cases(unittest.TestCase):
            def setUp(self):
                lifecycle.append("setup")
                self.addCleanup(lifecycle.append, "cleanup")

            def tearDown(self):
                lifecycle.append("teardown")

            @unittest.skip("demo skip")
            def test_skip(self):
                pass

            def test_subtests(self):
                for number in (1, 2):
                    with self.subTest(number=number):
                        self.assertEqual(number, 0)

        summary = run_suite(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
        self.assertEqual(summary.tests_run, 2)
        self.assertFalse(summary.successful)
        self.assertEqual([r.status for r in summary.records],
                         ["skipped", "assertion_failure", "assertion_failure"])
        self.assertEqual(lifecycle, ["setup", "teardown", "cleanup"])

    def test_fixture_error_is_recorded_without_start_test(self):
        class Cases(unittest.TestCase):
            @classmethod
            def setUpClass(cls):
                raise RuntimeError("fixture failed")

            def test_never_runs(self):
                pass

        summary = run_suite(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
        self.assertFalse(summary.successful)
        self.assertEqual(summary.tests_run, 0)
        self.assertEqual(summary.records[0].status, "error")

    def test_cli_exit_codes_and_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "result.json"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                success = main(["examples.math_ops_test", "--no-coverage", "--json", str(path)])
                failed = main(["examples.demo_failures", "--no-coverage"])
                missing = main(["examples.not_found", "--no-coverage"])
            self.assertEqual((success, failed, missing), (0, 1, 2))
            self.assertTrue(json.loads(path.read_text(encoding="utf-8"))["successful"])

    def test_expected_and_unexpected_success(self):
        class Cases(unittest.TestCase):
            @unittest.expectedFailure
            def test_expected_failure(self):
                self.fail("known issue")

            @unittest.expectedFailure
            def test_unexpected_success(self):
                pass

        summary = run_suite(unittest.defaultTestLoader.loadTestsFromTestCase(Cases))
        self.assertFalse(summary.successful)
        self.assertEqual([r.status for r in summary.records],
                         ["expected_failure", "unexpected_success"])

    def test_coverage_in_a_fresh_process_includes_module_import(self):
        import coverage

        project_root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            process = subprocess.run(
                [sys.executable, "main.py", "examples.math_ops_test",
                 "--coverage-source", "examples", "--output-dir", directory],
                cwd=project_root, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=30,
            )
            self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
            cov = coverage.Coverage(data_file=str(Path(directory) / ".coverage"))
            cov.load()
            source = project_root / "examples" / "math_ops.py"
            _, statements, _, missing, _ = cov.analysis2(str(source))
            # The import statement must be included, proving measurement
            # started before the loader imported the demonstration module.
            self.assertIn(1, statements)
            self.assertNotIn(1, missing)


if __name__ == "__main__":
    unittest.main()
