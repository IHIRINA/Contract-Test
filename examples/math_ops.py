import icontract


@icontract.require(lambda x: x > 0, "x must be positive")
@icontract.ensure(lambda result: result % 2 == 0, "result must be even")
def multiply_by_two(x: int) -> int:
    return x * 2


@icontract.require(lambda x: x > 0, "x must be positive")
@icontract.ensure(lambda result: result % 2 == 0, "result must be even")
def buggy_multiply_by_two(x: int) -> int:
    """Deliberate bug for demonstrating a postcondition violation."""
    return x * 2 + 1
