"""Passing demo of the nearest accepted and rejected integer inputs."""

import unittest

from icontract import ViolationError

from .math_ops import multiply_by_two


class BoundaryCases(unittest.TestCase):
    def test_smallest_positive_integer_is_accepted(self):
        self.assertEqual(multiply_by_two(1), 2)

    def test_zero_is_rejected(self):
        with self.assertRaisesRegex(ViolationError, "x must be positive"):
            multiply_by_two(0)
