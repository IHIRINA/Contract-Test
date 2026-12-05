"""Owner B: inspect icontract metadata; icontract itself executes the checks."""

import inspect
from collections.abc import Callable

from icontract import ViolationError

from .models import ContractInfo, Status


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
    preconditions = getattr(function, "__preconditions__", ())
    postconditions = getattr(function, "__postconditions__", ())
    for kind, contracts in (
        ("require", [item for group in preconditions for item in group]),
        ("ensure", postconditions),
    ):
        for contract in contracts:
            try:
                source = inspect.getsource(contract.condition).strip()
            except (OSError, TypeError):
                source = "<source unavailable>"
            result.append(ContractInfo(kind, contract.description or "", source))
    return result
