import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from icontract import ViolationError

from contract_test.contract_runner import run_suite
from contract_test.loader import load_tests as load_module_tests
from contract_test.models import RunSummary, TestRecord
from contract_test.reporter import print_report, write_json
from examples import batch_ops
from examples.math_ops import buggy_multiply_by_two


class ReporterTest(unittest.TestCase):
    def test_demo_shows_condition_kind_function_and_original_values(self):
        summary = run_suite(load_module_tests("examples.demo_failures"))
        assertion, post, pre, error = summary.to_dict()["records"]
        self.assertNotIn("contract", assertion)
        self.assertNotIn("contract", error)
        self.assertEqual(post["contract"]["kind"], "ensure")
        self.assertEqual(post["contract"]["function"], "examples.math_ops.buggy_multiply_by_two")
        self.assertEqual(post["contract"]["condition"], "result % 2 == 0")
        self.assertEqual(post["contract"]["values"], {"result": "5", "x": "2"})
        self.assertEqual(pre["contract"]["kind"], "require")
        self.assertEqual(pre["contract"]["condition"], "x > 0")
        self.assertEqual(pre["contract"]["values"], {"x": "-5"})
        self.assertIn("math_ops.py", pre["contract"]["location"])

        output = io.StringIO()
        print_report(summary, output)
        report = output.getvalue()
        for label in ("ASSERTION FAILURE", "CONTRACT VIOLATION", "ERROR"):
            self.assertIn(f"[{label}]", report)
        self.assertIn("Precondition in examples.math_ops.multiply_by_two", report)
        self.assertIn("Postcondition in examples.math_ops.buggy_multiply_by_two", report)
        for event in (post, pre):
            for line in event["message"].splitlines():
                self.assertIn(f"        {line}\n", report)
        self.assertNotIn("Traceback", report)

    def test_unattributed_violation_keeps_original_message_and_traceback(self):
        class Cases(unittest.TestCase):
            def test_manual_violation(self):
                raise ViolationError("手动违约\n原始详情")

        summary = run_suite(unittest.TestSuite([Cases("test_manual_violation")]))
        event = summary.to_dict()["records"][0]
        self.assertEqual(event["status"], "contract_violation")
        self.assertNotIn("contract", event)
        self.assertEqual(event["message"], "手动违约\n原始详情")
        output = io.StringIO()
        print_report(summary, output, verbose=True)
        self.assertIn("        手动违约\n        原始详情", output.getvalue())
        self.assertIn(event["traceback"], output.getvalue())

    def test_nested_violation_identifies_the_inner_function(self):
        class Cases(unittest.TestCase):
            def test_batch(self):
                batch_ops.BatchDoubler.double(2)

        with patch.object(batch_ops, "multiply_by_two", buggy_multiply_by_two):
            summary = run_suite(unittest.TestSuite([Cases("test_batch")]))
        contract = summary.to_dict()["records"][0]["contract"]
        self.assertEqual(contract["function"], "examples.math_ops.buggy_multiply_by_two")
        self.assertEqual(contract["kind"], "ensure")
        self.assertEqual(contract["values"]["result"], "5")

    def test_json_round_trips_unicode_long_messages_and_keeps_event_counts(self):
        long_line = "详细条件" * 400
        events = [
            TestRecord("suite.Cases.test_inputs (x=0)", "assertion_failure", 0.125, long_line + "\n\n后续详情\n"),
            TestRecord("suite.Cases.test_inputs (x=1)", "error", 0.25, "第二个子测试", "完整堆栈\n"),
        ]
        summary = RunSummary(1, 0.3, False, events)
        output = io.StringIO()
        print_report(summary, output)
        self.assertIn("Ran 1 tests", output.getvalue())
        self.assertIn("Result events: assertion_failure=1, error=1", output.getvalue())
        self.assertIn(long_line + "\n        \n        后续详情", output.getvalue())

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "report.json"
            write_json(summary, path)
            raw = path.read_text(encoding="utf-8")
        self.assertIn(long_line, raw)
        self.assertEqual(json.loads(raw), summary.to_dict())
        self.assertEqual([event["message"] for event in json.loads(raw)["records"]],
                         [event.message for event in events])
