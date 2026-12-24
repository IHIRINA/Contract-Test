"""Owner 马鑫蕊: inspect icontract metadata; icontract itself executes the checks."""

import inspect
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from types import TracebackType
from typing import Literal

from icontract import ViolationError

from .models import ContractInfo, ContractViolationDetail, Status


@dataclass(frozen=True)
class ContractDetail:
    """Rich, read-only metadata kept inside 马鑫蕊's adapter boundary.

    Argument names describe the callable and condition signatures. Runtime
    violation details, when available, are collected by describe_violation().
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
    contracts_by_kind = {"require": [], "ensure": []}
    for layer in _contract_layers(function):
        for kind, contract in _iter_contracts(layer):
            contracts_by_kind[kind].append(contract)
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
    for kind, contracts in contracts_by_kind.items():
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
    without extending the shared ContractInfo schema.
    """
    return [ContractInfo(detail.kind, detail.description, detail.condition_source)
            for detail in describe_contract_details(function)]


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
