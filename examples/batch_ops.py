"""Class method that calls another contracted function."""

import icontract

from .math_ops import multiply_by_two


class BatchDoubler:
    max_units = 10

    @classmethod
    @icontract.require(lambda units: units > 0, "units must be positive")
    @icontract.require(lambda cls, units: units <= cls.max_units, "units exceed the batch limit")
    @icontract.ensure(lambda result: result % 2 == 0, "batch result must be even")
    @icontract.ensure(
        lambda cls, result: 0 < result <= 2 * cls.max_units,
        "batch result must fit the output range",
    )
    def double(cls, units: int) -> int:
        return multiply_by_two(units)
