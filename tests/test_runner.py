"""Owner B, day 1: result callbacks and per-test lifecycle compatibility."""

import unittest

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


if __name__ == "__main__":
    unittest.main()
