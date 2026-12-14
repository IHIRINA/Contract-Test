"""Owner B: inspect icontract metadata; icontract itself executes the checks."""

import inspect
from collections.abc import Callable, Iterator

from icontract import ViolationError

from .models import ContractInfo, Status


def classify_exception(exc: BaseException) -> Status:
    # Check contracts first: a contract violation must not become an assertion.
    if isinstance(exc, ViolationError):
        return "contract_violation"
    if isinstance(exc, AssertionError):
        return "assertion_failure"
    return "error"


def _contract_layers(function: Callable) -> Iterator[Callable]:
    """Follow transparent decorators without executing any of their code."""
    seen = set()
    while function is not None:
        if id(function) in seen:
            raise ValueError("wrapper loop when inspecting contracts")
        seen.add(id(function))
        yield function
        function = getattr(function, "__wrapped__", None)


def describe_contracts(function: Callable) -> list[ContractInfo]:
    """Read decorator metadata without calling predicates or the target function.

    icontract metadata is isolated here because it is library-specific. Require
    groups are flattened for display only; their inheritance semantics are left
    to icontract. Follow __wrapped__ so decorators which do not copy __dict__
    still expose contracts. Metadata copied by functools.wraps is listed once.
    Source may be unavailable for dynamically created functions.
    """
    result = []
    layers = list(_contract_layers(function))
    preconditions = [
        contract for layer in layers
        for group in getattr(layer, "__preconditions__", ())
        for contract in group
    ]
    postconditions = [
        contract for layer in layers
        for contract in getattr(layer, "__postconditions__", ())
    ]
    for kind, contracts in (
        ("require", preconditions),
        ("ensure", postconditions),
    ):
        seen = set()
        for contract in contracts:
            if id(contract) in seen:
                continue
            seen.add(id(contract))
            try:
                source = inspect.getsource(contract.condition).strip()
            except (OSError, TypeError):
                source = "<source unavailable>"
            result.append(ContractInfo(kind, contract.description or "", source))
    return result
