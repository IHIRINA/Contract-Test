"""Owner 马鑫蕊: result callbacks and unittest lifecycle compatibility."""

import sys
import types
import unittest
import uuid

import icontract

from contract_test.contract_runner import run_suite


class RunnerTest(unittest.TestCase):
    def run_cases(self, case_type):
        return run_suite(unittest.defaultTestLoader.loadTestsFromTestCase(case_type))

    def test_all_basic_outcomes_keep_details_and_continue_execution(self):
        calls = []

        @icontract.require(lambda x: x > 0, "positive input")
        @icontract.ensure(lambda result: result % 2 == 0, "even result")
        def buggy_double(x):
            calls.append(x)
            return x * 2 + 1

        class Cases(unittest.TestCase):
            def test_1_assertion(self):
                self.fail("ordinary assertion")

            def test_2_precondition(self):
                buggy_double(-5)

            def test_3_postcondition(self):
                buggy_double(2)

            def test_4_error(self):
                raise ValueError("ordinary error")

            def test_5_pass(self):
                pass

        summary = self.run_cases(Cases)
        self.assertEqual(summary.tests_run, 5)
        self.assertFalse(summary.successful)
        self.assertEqual([r.status for r in summary.records], [
            "assertion_failure", "contract_violation", "contract_violation", "error", "passed",
        ])
        self.assertEqual(calls, [2])
        precondition, postcondition = summary.records[1:3]
        self.assertIn("x > 0", precondition.message)
        self.assertIn("x was -5", precondition.message)
        self.assertIn("positive input", precondition.message)
        self.assertIn("result was 5", postcondition.message)
        for record in summary.records[:4]:
            self.assertIn(record.message, record.traceback)
            self.assertIn("Traceback", record.traceback)
            self.assertGreaterEqual(record.duration, 0)
        self.assertEqual(summary.records[-1].traceback, "")

    def test_caught_contract_violation_counts_as_passed(self):
        @icontract.require(lambda x: x > 0)
        def positive(x):
            return x

        class Cases(unittest.TestCase):
            def test_rejected_input(self):
                with self.assertRaises(icontract.ViolationError):
                    positive(-1)

        summary = self.run_cases(Cases)
        self.assertTrue(summary.successful)
        self.assertEqual([r.status for r in summary.records], ["passed"])

    def test_failure_runs_teardown_and_cleanups_in_lifo_order(self):
        events = []

        class Cases(unittest.TestCase):
            def setUp(self):
                events.append("setup")
                self.addCleanup(events.append, "cleanup first")
                self.addCleanup(events.append, "cleanup second")

            def test_failure(self):
                events.append("body")
                raise icontract.ViolationError("contract failed")

            def tearDown(self):
                events.append("teardown")

        summary = self.run_cases(Cases)
        self.assertFalse(summary.successful)
        self.assertEqual([r.status for r in summary.records], ["contract_violation"])
        self.assertEqual(events, ["setup", "body", "teardown", "cleanup second", "cleanup first"])

    def test_setup_failure_runs_registered_cleanup_but_skips_body_and_teardown(self):
        events = []

        class Cases(unittest.TestCase):
            def setUp(self):
                self.addCleanup(events.append, "cleanup")
                raise icontract.ViolationError("setup contract")

            def test_never_runs(self):
                events.append("body")

            def tearDown(self):
                events.append("teardown")

        summary = self.run_cases(Cases)
        self.assertEqual(events, ["cleanup"])
        self.assertEqual(summary.tests_run, 1)
        self.assertFalse(summary.successful)
        self.assertEqual(summary.records[0].status, "contract_violation")
        self.assertEqual(summary.records[0].message, "setup contract")

    def test_teardown_and_cleanup_errors_are_both_preserved(self):
        events = []

        def broken_cleanup():
            events.append("broken cleanup")
            raise ValueError("cleanup failed")

        class Cases(unittest.TestCase):
            def setUp(self):
                self.addCleanup(events.append, "last cleanup")
                self.addCleanup(broken_cleanup)

            def test_body(self):
                events.append("body")

            def tearDown(self):
                raise icontract.ViolationError("teardown contract")

        summary = self.run_cases(Cases)
        self.assertEqual(summary.tests_run, 1)
        self.assertFalse(summary.successful)
        self.assertEqual([r.status for r in summary.records], ["contract_violation", "error"])
        self.assertEqual([r.message for r in summary.records], ["teardown contract", "cleanup failed"])
        self.assertEqual(events, ["body", "broken cleanup", "last cleanup"])

    def test_expected_contract_failure_keeps_unittest_success_semantics(self):
        class Cases(unittest.TestCase):
            @unittest.expectedFailure
            def test_known_contract_failure(self):
                raise icontract.ViolationError("known contract defect")

        summary = self.run_cases(Cases)
        self.assertTrue(summary.successful)
        self.assertEqual(summary.records[0].status, "expected_failure")
        self.assertIn("known contract defect", summary.records[0].traceback)

    def test_unexpected_success_makes_summary_unsuccessful(self):
        class Cases(unittest.TestCase):
            @unittest.expectedFailure
            def test_fixed_defect(self):
                pass

        summary = self.run_cases(Cases)
        self.assertFalse(summary.successful)
        self.assertEqual(summary.records[0].status, "unexpected_success")

    def test_skipped_test_does_not_run_setup(self):
        events = []

        class Cases(unittest.TestCase):
            def setUp(self):
                events.append("setup")

            @unittest.skip("not applicable")
            def test_skipped(self):
                events.append("body")

        summary = self.run_cases(Cases)
        self.assertTrue(summary.successful)
        self.assertEqual(events, [])
        self.assertEqual(summary.tests_run, 1)
        self.assertEqual(summary.records[0].status, "skipped")
        self.assertEqual(summary.records[0].message, "not applicable")

    def test_nested_suites_preserve_module_and_class_fixture_order(self):
        events = []
        module_name = f"_contract_runner_fixture_{uuid.uuid4().hex}"
        module = types.ModuleType(module_name)

        def set_up_module():
            events.append("module setup")
            unittest.addModuleCleanup(events.append, "module cleanup")

        module.tearDownModule = lambda: events.append("module teardown")
        module.setUpModule = set_up_module
        sys.modules[module_name] = module
        self.addCleanup(sys.modules.pop, module_name, None)

        class Cases(unittest.TestCase):
            @classmethod
            def setUpClass(cls):
                events.append("class setup")
                cls.addClassCleanup(events.append, "class cleanup")

            @classmethod
            def tearDownClass(cls):
                events.append("class teardown")

            def test_first(self):
                events.append("first test")

            def test_second(self):
                events.append("second test")

        Cases.__module__ = module_name
        suite = unittest.TestSuite([
            unittest.TestSuite([Cases("test_first")]),
            unittest.TestSuite([Cases("test_second")]),
        ])

        summary = run_suite(suite)
        self.assertTrue(summary.successful)
        self.assertEqual(summary.tests_run, 2)
        self.assertEqual([record.status for record in summary.records], ["passed", "passed"])
        self.assertEqual(events, [
            "module setup", "class setup", "first test", "second test",
            "class teardown", "class cleanup", "module teardown", "module cleanup",
        ])

    def test_fixture_teardown_errors_are_recorded_and_later_teardown_runs(self):
        events = []
        module_name = f"_contract_runner_fixture_{uuid.uuid4().hex}"
        module = types.ModuleType(module_name)

        def tear_down_module():
            events.append("module teardown")
            raise ValueError("module teardown failed")

        module.setUpModule = lambda: events.append("module setup")
        module.tearDownModule = tear_down_module
        sys.modules[module_name] = module
        self.addCleanup(sys.modules.pop, module_name, None)

        class Cases(unittest.TestCase):
            @classmethod
            def tearDownClass(cls):
                events.append("class teardown")
                raise icontract.ViolationError("class teardown contract")

            def test_body_passes(self):
                events.append("test body")

        Cases.__module__ = module_name
        summary = self.run_cases(Cases)
        self.assertFalse(summary.successful)
        self.assertEqual(summary.tests_run, 1)
        self.assertEqual([record.status for record in summary.records], [
            "passed", "contract_violation", "error",
        ])
        self.assertEqual([record.message for record in summary.records[1:]], [
            "class teardown contract", "module teardown failed",
        ])
        self.assertEqual(events, ["module setup", "test body", "class teardown", "module teardown"])

    def test_subtest_events_do_not_inflate_tests_run(self):
        class Cases(unittest.TestCase):
            def test_1_parameterized(self):
                for value in (1, 0, -1):
                    with self.subTest(value=value):
                        if value == 0:
                            self.assertGreater(value, 0)
                        elif value < 0:
                            raise icontract.ViolationError("negative value violates contract")

            def test_2_following_case_still_runs(self):
                pass

        summary = self.run_cases(Cases)
        self.assertEqual(summary.tests_run, 2)
        self.assertFalse(summary.successful)
        self.assertEqual([record.status for record in summary.records], [
            "assertion_failure", "contract_violation", "passed",
        ])
        self.assertIn("value=0", summary.records[0].test_id)
        self.assertIn("value=-1", summary.records[1].test_id)
        self.assertIn("negative value violates contract", summary.records[1].message)

    def test_nested_contract_failure_preserves_original_details_and_runs_once(self):
        calls = []

        @icontract.require(lambda value: value > 0, "nested value must be positive")
        def inner(value):
            calls.append(value)
            return value

        class Cases(unittest.TestCase):
            def test_outer_call(self):
                inner(-7)

        summary = self.run_cases(Cases)
        self.assertFalse(summary.successful)
        self.assertEqual(summary.tests_run, 1)
        self.assertEqual([record.status for record in summary.records], ["contract_violation"])
        self.assertEqual(calls, [])
        self.assertIn("nested value must be positive", summary.records[0].message)
        self.assertIn("value was -7", summary.records[0].message)
        self.assertIn("Traceback", summary.records[0].traceback)


if __name__ == "__main__":
    unittest.main()
