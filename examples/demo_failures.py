"""Intentionally failing demo. Exit code 1 is the expected result."""

import unittest

from .math_ops import buggy_multiply_by_two, multiply_by_two


class FailureDemo(unittest.TestCase):
    def test_assertion_failure(self):
        self.assertEqual(multiply_by_two(2), 5)

    def test_postcondition_violation(self):
        buggy_multiply_by_two(2)

    def test_precondition_violation(self):
        multiply_by_two(-5)

    def test_runtime_error(self):
        raise ValueError("A regular application error")
