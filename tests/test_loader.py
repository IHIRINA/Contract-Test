import importlib
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest.mock import patch

from contract_test.loader import TestLoadError, load_tests as load_module_tests


class LoaderTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="loader_")
        self.addCleanup(directory.cleanup)
        self.package = Path(directory.name)
        import_path = patch.object(sys, "path", [str(self.package.parent), *sys.path])
        import_path.start()
        self.addCleanup(import_path.stop)
        self.addCleanup(self.remove_imports)
        (self.package / "__init__.py").touch()

    def remove_imports(self):
        prefix = f"{self.package.name}."
        for name in tuple(sys.modules):
            if name == self.package.name or name.startswith(prefix):
                sys.modules.pop(name)

    def write_module(self, name, source):
        (self.package / f"{name}.py").write_text(textwrap.dedent(source), encoding="utf-8")
        importlib.invalidate_caches()
        return f"{self.package.name}.{name}"

    def test_discovers_local_classes_and_runs_inherited_methods_in_order(self):
        self.write_module("shared", """
            import unittest

            class SharedCase(unittest.TestCase):
                def test_inherited(self):
                    self.assertEqual(self.label, "local subclass")
        """)
        target = self.write_module("target", """
            import unittest
            from .shared import SharedCase

            class ZCase(SharedCase):
                label = "local subclass"
                test_not_callable = None

                def test_last(self):
                    pass

                def test_first(self):
                    pass

            class ACase(unittest.TestCase):
                def test_only(self):
                    pass

            class Unrelated:
                def test_ignored(self):
                    raise AssertionError("not a TestCase")
        """)
        expected = [
            f"{target}.ACase.test_only",
            f"{target}.ZCase.test_first",
            f"{target}.ZCase.test_inherited",
            f"{target}.ZCase.test_last",
        ]

        for _ in range(2):
            suite = load_module_tests(target)
            self.assertEqual([test.id() for test in suite], expected)
            result = suite.run(unittest.TestResult())
            self.assertEqual(result.testsRun, len(expected))
            self.assertTrue(result.wasSuccessful(), (result.failures, result.errors))

    def test_rejects_module_without_test_methods(self):
        target = self.write_module("empty", """
            import unittest

            class RunTestOnly(unittest.TestCase):
                def runTest(self):
                    raise AssertionError("runTest is outside discovery")
        """)

        with self.assertRaises(TestLoadError) as error:
            load_module_tests(target)

        self.assertIn("No test_* methods", str(error.exception))
        self.assertIn(target, str(error.exception))

    def test_class_alias_does_not_duplicate_or_reorder_tests(self):
        target = self.write_module("aliases", """
            import unittest

            class ZCase(unittest.TestCase):
                def test_case(self):
                    pass

            class BCase(unittest.TestCase):
                def test_case(self):
                    pass

            AAlias = ZCase
        """)

        suite = load_module_tests(target)
        self.assertEqual([test.id() for test in suite], [
            f"{target}.BCase.test_case",
            f"{target}.ZCase.test_case",
        ])

    def test_reports_missing_target_and_parent_package(self):
        for suffix in (".absent", "_absent.target"):
            target = self.package.name + suffix
            with self.subTest(target=target):
                with self.assertRaises(TestLoadError) as error:
                    load_module_tests(target)
                self.assertIn("test module or parent package not found", str(error.exception))
                self.assertIn(target, str(error.exception))
                self.assertIsInstance(error.exception.__cause__, ModuleNotFoundError)

    def test_reports_missing_dependency_during_import(self):
        target = self.write_module("missing_dependency", "from .unavailable import value\n")

        with self.assertRaises(TestLoadError) as error:
            load_module_tests(target)

        self.assertIn("missing dependency during import", str(error.exception))
        self.assertIn(f"{self.package.name}.unavailable", str(error.exception))
        self.assertIsInstance(error.exception.__cause__, ModuleNotFoundError)

    def test_reports_other_import_failures(self):
        sources = [
            ("def invalid syntax:\n", SyntaxError),
            ("raise RuntimeError('import bug')\n", RuntimeError),
            ("raise SystemExit(0)\n", SystemExit),
        ]
        for index, (source, cause) in enumerate(sources):
            target = self.write_module(f"broken_{index}", source)
            with self.subTest(cause=cause):
                with self.assertRaises(TestLoadError) as error:
                    load_module_tests(target)
                self.assertIn(f"import failed ({cause.__name__}:", str(error.exception))
                self.assertIn(target, str(error.exception))
                self.assertIsInstance(error.exception.__cause__, cause)

    def test_reports_test_constructor_failure(self):
        target = self.write_module("broken_case", """
            import unittest

            class BrokenCase(unittest.TestCase):
                def __init__(self, methodName):
                    raise RuntimeError("constructor failed")

                def test_case(self):
                    pass
        """)

        with self.assertRaises(TestLoadError) as error:
            load_module_tests(target)

        self.assertIn("test collection failed", str(error.exception))
        self.assertIn("constructor failed", str(error.exception))
        self.assertIsInstance(error.exception.__cause__, RuntimeError)
