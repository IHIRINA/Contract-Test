"""Owner 栗明宇: import modules and discover their locally defined TestCase classes."""

import importlib
import inspect
import unittest


class TestLoadError(Exception):
    """A test module could not be imported or collected."""


def load_tests(module_name: str) -> unittest.TestSuite:
    """Load dotted module names; order classes and test methods by name."""
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        missing = exc.name
        if missing and (missing == module_name or module_name.startswith(f"{missing}.")):
            detail = f"test module or parent package not found ({missing})"
        elif missing:
            detail = f"missing dependency during import ({missing})"
        else:
            detail = f"import failed ({exc})"
        raise TestLoadError(f"Cannot load {module_name}: {detail}") from exc
    except (Exception, SystemExit) as exc:
        raise TestLoadError(
            f"Cannot load {module_name}: import failed ({type(exc).__name__}: {exc})"
        ) from exc

    try:
        loader = unittest.TestLoader()
        suite = unittest.TestSuite()
        local_classes = {
            id(cls): cls
            for _, cls in inspect.getmembers(module, inspect.isclass)
            if issubclass(cls, unittest.TestCase)
            and cls is not unittest.TestCase
            and cls.__module__ == module.__name__
        }
        for cls in sorted(local_classes.values(), key=lambda cls: cls.__name__):
            # Explicitly require test_*; do not silently run runTest().
            names = sorted(loader.getTestCaseNames(cls))
            suite.addTests(cls(name) for name in names)
    except (Exception, SystemExit) as exc:
        raise TestLoadError(
            f"Cannot load {module_name}: test collection failed ({type(exc).__name__}: {exc})"
        ) from exc
    if suite.countTestCases() == 0:
        raise TestLoadError(f"No test_* methods found in {module_name}")
    return suite
