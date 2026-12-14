"""Owner B, day 1: contract behavior, classification and read-only metadata."""

import functools
import unittest

import icontract

from contract_test.engine import classify_exception, describe_contracts


class EngineTest(unittest.TestCase):
    def test_classification_prioritizes_violation_over_assertion(self):
        class SpecializedViolation(icontract.ViolationError):
            pass

        cases = (
            (icontract.ViolationError("contract"), "contract_violation"),
            (SpecializedViolation("specialized"), "contract_violation"),
            (AssertionError("assertion"), "assertion_failure"),
            (ValueError("application"), "error"),
        )
        for error, expected in cases:
            with self.subTest(error=type(error).__name__):
                self.assertEqual(classify_exception(error), expected)

    def test_precondition_prevents_body_and_postcondition(self):
        calls = []

        def positive(x):
            calls.append("require")
            return x > 0

        def even(result):
            calls.append("ensure")
            return result % 2 == 0

        @icontract.require(positive)
        @icontract.ensure(even)
        def double(x):
            calls.append("body")
            return x * 2

        with self.assertRaises(icontract.ViolationError):
            double(-1)
        self.assertEqual(calls, ["require"])
        calls.clear()
        self.assertEqual(double(2), 4)
        self.assertEqual(calls, ["require", "body", "ensure"])

    def test_postcondition_failure_does_not_repeat_body(self):
        calls = []

        @icontract.ensure(lambda result: result % 2 == 0)
        def buggy_double(x):
            calls.append(x)
            return x * 2 + 1

        with self.assertRaises(icontract.ViolationError) as caught:
            buggy_double(2)
        self.assertEqual(calls, [2])
        self.assertIn("result was 5", str(caught.exception))

    def test_metadata_is_read_without_running_predicates_or_body(self):
        calls = []

        def positive(x):
            calls.append("require")
            return x > 0

        def even(result):
            calls.append("ensure")
            return result % 2 == 0

        @icontract.require(positive, "positive input")
        @icontract.ensure(even, "even result")
        def double(x):
            calls.append("body")
            return x * 2

        contracts = describe_contracts(double)
        self.assertEqual(calls, [])
        self.assertEqual([item.kind for item in contracts], ["require", "ensure"])
        self.assertEqual([item.description for item in contracts],
                         ["positive input", "even result"])
        self.assertIn("x > 0", contracts[0].condition_source)
        self.assertIn("result % 2 == 0", contracts[1].condition_source)

    def test_plain_function_has_no_contracts(self):
        def plain():
            self.fail("metadata inspection must not call the function")

        self.assertEqual(describe_contracts(plain), [])

    def test_wrapper_without_copied_metadata_exposes_inner_contracts(self):
        @icontract.require(lambda x: x > 0, "positive")
        @icontract.ensure(lambda result: result > 0, "positive result")
        def target(x):
            self.fail("metadata inspection must not call the target")

        @functools.wraps(target, updated=())
        def wrapper(*args, **kwargs):
            self.fail("metadata inspection must not call the wrapper")

        self.assertFalse(hasattr(wrapper, "__preconditions__"))
        self.assertEqual(describe_contracts(wrapper), describe_contracts(target))

    def test_copied_metadata_is_not_duplicated_across_wrappers(self):
        @icontract.require(lambda x: x > 0)
        @icontract.require(lambda x: x < 10)
        @icontract.ensure(lambda result: result > 0)
        def target(x):
            return x

        @functools.wraps(target)
        def wrapper(x):
            return target(x)

        contracts = describe_contracts(wrapper)
        self.assertEqual(contracts, describe_contracts(target))
        self.assertEqual([item.kind for item in contracts],
                         ["require", "require", "ensure"])
        self.assertIn("x < 10", contracts[0].condition_source)
        self.assertIn("x > 0", contracts[1].condition_source)
        self.assertEqual(contracts[0].description, "")

    def test_source_unavailable_retains_contract_description(self):
        # compile() deliberately creates a condition without a source file.
        condition = eval(compile("lambda x: x > 0", "<dynamic-condition>", "eval"))

        @icontract.require(condition, "dynamic input constraint")
        def target(x):
            return x

        contracts = describe_contracts(target)
        self.assertEqual(len(contracts), 1)
        self.assertEqual(contracts[0].kind, "require")
        self.assertEqual(contracts[0].description, "dynamic input constraint")
        self.assertEqual(contracts[0].condition_source, "<source unavailable>")

    def test_wrapper_loop_reports_diagnostic(self):
        def target():
            pass

        target.__wrapped__ = target
        with self.assertRaisesRegex(ValueError, "wrapper loop"):
            describe_contracts(target)

    def test_custom_contract_exception_keeps_python_classification(self):
        @icontract.require(lambda x: x > 0, error=ValueError)
        def target(x):
            self.fail("precondition must stop the body")

        with self.assertRaises(ValueError) as caught:
            target(-1)
        self.assertEqual(classify_exception(caught.exception), "error")


if __name__ == "__main__":
    unittest.main()
