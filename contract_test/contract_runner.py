"""Owner B: preserve unittest lifecycle and classify its result callbacks."""

import time
import traceback
import unittest

from .engine import classify_exception, describe_violation
from .models import RunSummary, TestRecord


class ContractTestResult(unittest.TestResult):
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
        self.records.append(TestRecord(test.id(), status, duration, message, detail, contract))

    def addSuccess(self, test):
        super().addSuccess(test)
        self._record(test, "passed")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._record(test, classify_exception(err[1]), str(err[1]), err)

    def addError(self, test, err):
        super().addError(test, err)
        self._record(test, classify_exception(err[1]), str(err[1]), err)

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self._record(test, "skipped", reason)

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self._record(test, "expected_failure", str(err[1]), err)

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._record(test, "unexpected_success")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._record(subtest, classify_exception(err[1]), str(err[1]), err, test)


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
