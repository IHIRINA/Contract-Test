"""Owner B: inspect icontract metadata; icontract itself executes the checks."""

import inspect
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Literal

from icontract import ViolationError

from .models import ContractInfo, Status


@dataclass(frozen=True)
class ContractDetail:
    """Rich, read-only metadata kept inside B's adapter boundary.

    The shared ContractInfo stays unchanged until the report owner adopts an
    agreed schema. Argument names describe the callable/condition signatures;
    actual values remain in icontract's original violation message.
    """

    function_name: str
    kind: Literal["require", "ensure"]
    description: str
    condition_source: str
    function_arguments: tuple[str, ...] | None
    condition_arguments: tuple[str, ...]
    location: str | None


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


def describe_contract_details(function: Callable) -> list[ContractDetail]:
    """Read rich decorator metadata without executing predicates or the target.

    icontract metadata is isolated here because it is library-specific. Require
    groups are flattened for display only; their inheritance semantics are left
    to icontract. Follow __wrapped__ so decorators which do not copy __dict__
    still expose contracts. Metadata copied by functools.wraps is listed once.
    Source may be unavailable for dynamically created functions.
    """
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
    try:
        function_arguments = tuple(inspect.signature(function).parameters)
    except (TypeError, ValueError):
        function_arguments = None

    function_name = getattr(
        function,
        "__qualname__",
        getattr(function, "__name__", type(function).__qualname__),
    )
    result: list[ContractDetail] = []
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
            except (OSError, TypeError, ValueError):
                source = "<source unavailable>"
            result.append(
                ContractDetail(
                    function_name=function_name,
                    kind=kind,
                    description=contract.description or "",
                    condition_source=source,
                    function_arguments=function_arguments,
                    condition_arguments=tuple(getattr(contract, "condition_args", ())),
                    location=getattr(contract, "location", None),
                )
            )
    return result


def describe_contracts(function: Callable) -> list[ContractInfo]:
    """Return the stable shared contract schema used by existing callers.

    Rich optional fields are available through :func:`describe_contract_details`
    without changing the public report model or JSON output.
    """
    return [ContractInfo(detail.kind, detail.description, detail.condition_source)
            for detail in describe_contract_details(function)]
