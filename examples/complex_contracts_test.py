"""Passing demo of nested contracts and stacked class-method decorators."""

import unittest
from unittest.mock import patch

from icontract import ViolationError

from . import batch_ops
from .math_ops import buggy_multiply_by_two


class ClassMethodCases(unittest.TestCase):
    def test_nested_call_at_limit(self):
        self.assertEqual(batch_ops.BatchDoubler.double(10), 20)

    def test_reports_nested_postcondition_violation(self):
        with patch.object(batch_ops, "multiply_by_two", buggy_multiply_by_two):
            with self.assertRaisesRegex(ViolationError, r"(?m)^result must be even:"):
                batch_ops.BatchDoubler.double(2)

    def test_rejects_inputs_outside_batch_range(self):
        for units, message in ((0, "units must be positive"), (11, "units exceed the batch limit")):
            with self.subTest(units=units):
                with self.assertRaisesRegex(ViolationError, message):
                    batch_ops.BatchDoubler.double(units)

    def test_checks_both_class_method_postconditions(self):
        cases = (
            (3, "batch result must be even"),
            (22, "batch result must fit the output range"),
        )
        for result, message in cases:
            with self.subTest(result=result):
                with patch.object(batch_ops, "multiply_by_two", return_value=result):
                    with self.assertRaisesRegex(ViolationError, message):
                        batch_ops.BatchDoubler.double(2)

    def test_uses_subclass_batch_limit(self):
        class SmallBatchDoubler(batch_ops.BatchDoubler):
            max_units = 2

        self.assertEqual(SmallBatchDoubler.double(2), 4)
        with self.assertRaisesRegex(ViolationError, "units exceed the batch limit"):
            SmallBatchDoubler.double(3)
