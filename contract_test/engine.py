"""Owner B: inspect icontract metadata; icontract itself executes the checks."""

import inspect
from collections.abc import Callable
from types import TracebackType

from icontract import ViolationError

from .models import ContractInfo, ContractViolationDetail, Status


def classify_exception(exc: BaseException) -> Status:
    # Check contracts first: a contract violation must not become an assertion.
    if isinstance(exc, ViolationError):
        return "contract_violation"
    if isinstance(exc, AssertionError):
        return "assertion_failure"
    return "error"


def describe_contracts(function: Callable) -> list[ContractInfo]:
    """Read decorator metadata without calling predicates or the target function.

    icontract metadata is isolated here because it is library-specific. Require
    groups are flattened for display only; their inheritance semantics are left
    to icontract. Source may be unavailable for dynamically created functions.
    """
    result = []
    for kind, contract in _iter_contracts(function):
        try:
            source = inspect.getsource(contract.condition).strip()
        except (OSError, TypeError):
            source = "<source unavailable>"
        result.append(ContractInfo(kind, contract.description or "", source))
    return result


def _iter_contracts(function: Callable):
    for group in getattr(function, "__preconditions__", ()):
        for contract in group:
            yield "require", contract
    for contract in getattr(function, "__postconditions__", ()):
        yield "ensure", contract


def describe_violation(
    exc: BaseException, tb: TracebackType | None, message: str
) -> ContractViolationDetail | None:
    """Enrich default icontract failures when the checker identifies a unique rule."""
    if type(exc) is not ViolationError or tb is None:
        return None
    while tb.tb_next is not None:
        tb = tb.tb_next

    # The innermost checker frame distinguishes a generated violation from
    # one raised by application code, a predicate, or a nested call.
    frame = tb.tb_frame
    if frame.f_globals.get("__name__") != "icontract._checkers":
        return None
    local = frame.f_locals
    if local.get("violation_error") is not exc:
        return None
    wrapper, func = local.get("wrapper"), local.get("func")
    resolved = local.get("resolved_kwargs")
    if not (inspect.isfunction(wrapper) and inspect.isfunction(func) and isinstance(resolved, dict)):
        return None

    matches = [
        (kind, contract)
        for kind, contract in _iter_contracts(wrapper)
        if contract.location and message.startswith(f"{contract.location}:\n")
    ]
    if len(matches) != 1:
        return None
    kind, contract = matches[0]
    if contract.error is not None:
        return None

    try:
        from icontract import _represent

        predicate = contract.condition
        if _represent.is_lambda(predicate):
            inspected = _represent.inspect_lambda_condition(predicate)
            if inspected is None:
                return None
            condition = inspected.text
        else:
            condition = predicate.__name__
    except (AssertionError, AttributeError, ImportError, OSError, SyntaxError, TypeError, ValueError):
        return None

    heading = f"{contract.location}:\n"
    if contract.description is not None:
        heading += f"{contract.description}: "
    heading += condition
    if not message.startswith(heading):
        return None
    rendered = message[len(heading):]
    values = {}
    if rendered.startswith((":\n", ": ")):
        # Reuse icontract's representations. Calling repr again can run user code.
        rows = [line.partition(" was ") for line in rendered[2:].splitlines()]
        if all(separator for _, separator, _ in rows):
            values = {
                name: value for name, _, value in rows
                if name in resolved and name.isidentifier()
            }
    elif rendered:
        return None

    return ContractViolationDetail(
        kind, f"{func.__module__}.{func.__qualname__}", condition, contract.location, values
    )
