"""Owner 马鑫蕊: preserve unittest lifecycle and classify its result callbacks."""

import time
import traceback
import unittest

from .engine import classify_exception, describe_violation
from .models import RunSummary, Status, TestRecord


class ContractTestResult(unittest.TestResult):
    """Collect result events while unittest owns execution and cleanup.

    Only exceptions escaping a test reach these callbacks. In particular,
    assertRaises(ViolationError) remains a success. Always call the base
    callbacks so wasSuccessful(), expected failures and failfast retain their
    standard semantics.
    """

    def __init__(self):
        super().__init__()
        self.records: list[TestRecord] = []
        self._started: dict[str, float] = {}

    def startTest(self, test):
        super().startTest(test)
        self._started[test.id()] = time.perf_counter()

    def stopTest(self, test):
        self._started.pop(test.id(), None)
        super().stopTest(test)

    def _record(self, test, status, message="", err=None, parent=None):
        started = self._started.get((parent if parent is not None else test).id())
        duration = time.perf_counter() - started if started is not None else 0.0
        detail = "".join(traceback.format_exception(*err)) if err else ""
        contract = None
        if status == "contract_violation" and err:
            contract = describe_violation(err[1], err[2], message)
        self.records.append(TestRecord(test.id(), status, duration, message, detail, contract=contract))

    def _record_exception(self, test, err, *, status: Status | None = None, parent=None):
        # Preserve the original exception text and traceback without rerunning
        # the condition or the target function to reconstruct argument values.
        self._record(
            test, status if status is not None else classify_exception(err[1]),
            str(err[1]), err, parent,
        )

    def addSuccess(self, test):
        super().addSuccess(test)
        self._record(test, "passed")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._record_exception(test, err)

    def addError(self, test, err):
        super().addError(test, err)
        self._record_exception(test, err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._record(test, "skipped", reason)

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self._record_exception(test, err, status="expected_failure")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._record(test, "unexpected_success")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._record_exception(subtest, err, parent=test)


def run_suite(suite: unittest.TestSuite) -> RunSummary:
    result = ContractTestResult()
    started = time.perf_counter()
    result.startTestRun()
    try:
        suite.run(result)
    finally:
        result.stopTestRun()
    return RunSummary(
        tests_run=result.testsRun,
        duration=time.perf_counter() - started,
        successful=result.wasSuccessful(),
        records=result.records,
    )
