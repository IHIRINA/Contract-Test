"""Owner A: import modules and discover their locally defined TestCase classes."""

import importlib
import inspect
import unittest


class TestLoadError(Exception):
    """A module could not be imported or contained no runnable test methods."""


def load_tests(module_name: str) -> unittest.TestSuite:
    """Load dotted module names; order classes and test methods by name."""
    try:
        module = importlib.import_module(module_name)
        loader = unittest.TestLoader()
        suite = unittest.TestSuite()
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if (issubclass(cls, unittest.TestCase)
                    and cls is not unittest.TestCase
                    and cls.__module__ == module.__name__):
                # Explicitly require test_*; do not silently run runTest().
                names = sorted(loader.getTestCaseNames(cls))
                suite.addTests(cls(name) for name in names)
    except Exception as exc:
        raise TestLoadError(f"Cannot load {module_name}: {exc}") from exc
    if suite.countTestCases() == 0:
        raise TestLoadError(f"No test_* methods found in {module_name}")
    return suite
