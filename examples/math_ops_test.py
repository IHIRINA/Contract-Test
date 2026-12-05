import unittest

from icontract import ViolationError

from .math_ops import multiply_by_two


class MathOpsTest(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(multiply_by_two(3), 6)

    def test_rejected_input(self):
        # This case passes because the rejection is explicitly expected.
        with self.assertRaises(ViolationError):
            multiply_by_two(-5)
