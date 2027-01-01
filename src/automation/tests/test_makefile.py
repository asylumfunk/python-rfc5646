"""
Exercise the Makefile's development checks in isolated source trees.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase


def _write_ruff_config(root: Path) -> None:
    """
    Check missing files and undefined names independently of user settings.

    Args:
        root: Temporary project directory containing the Makefile.
    """
    (root / 'pyproject.toml').write_text(
        "[tool.ruff.lint]\nselect = [\n    'E902',\n    'F821',\n]\n"
    )


class RuffTargetTests(TestCase):
    """
    Verify path selection and failure handling with the installed Ruff.

    Attributes:
        root: Temporary project containing a copy of the Makefile.
        first: Source file in a nested directory.
        second: Another file in the same directory.
        other: Source file outside the selected directory.
    """

    def setUp(self) -> None:
        """
        Create three files that need formatting and fail lint.
        """
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repository = Path(__file__).resolve().parents[3]
        shutil.copyfile(repository / 'Makefile', self.root / 'Makefile')
        _write_ruff_config(self.root)
        self.first = self.root / 'src/group/first.py'
        self.second = self.root / 'src/group/second.py'
        self.other = self.root / 'src/other.py'
        self.first.parent.mkdir(parents=True)
        for path in (self.first, self.second, self.other):
            path.write_text('value=missing\n')

    def run_target(self, target: str, *options: str) -> int:
        """
        Run a Make target using the current interpreter without installation.

        Args:
            target: Ruff target to invoke.
            *options: Make variable assignments for this invocation.

        Returns:
            Make's exit status, nonzero when the check fails.
        """
        command = (
            'make',
            '--no-print-directory',
            '-o',
            'venv.ensure',
            target,
            'PYTHON=' + sys.executable,
            'TEST_TARGETS=missing',
            *options,
        )
        # Parent Make assignments refer to the real checkout, not this fixture.
        environment = os.environ.copy()
        for name in ('MAKEFLAGS', 'TEST_FILES', 'FORMAT_CHECK_ONLY'):
            environment.pop(name, None)
        return subprocess.run(
            command,
            env=environment,
            stdin=subprocess.DEVNULL,
            cwd=self.root,
            capture_output=True,
            check=False,
        ).returncode

    def test_format_limits_writes_to_selected_paths(self) -> None:
        """
        Check a single file, a list of files and a directory independently.
        """
        original = self.other.read_bytes()
        for paths in (
            'src/group/first.py',
            'src/group/first.py src/group/second.py',
            'src/group/',
        ):
            with self.subTest(paths=paths):
                self.first.write_bytes(original)
                self.second.write_bytes(original)
                selection = 'TEST_FILES=' + paths
                self.assertEqual(self.run_target('test.format', selection), 0)
                self.assertEqual(self.first.read_text(), 'value = missing\n')
                if paths == 'src/group/first.py':
                    self.assertEqual(self.second.read_bytes(), original)
                else:
                    self.assertEqual(self.second.read_text(), 'value = missing\n')
                self.assertEqual(self.other.read_bytes(), original)

    def test_check_only_reports_violations_without_writing(self) -> None:
        """
        Fail until the selected file is formatted and ignore other violations.
        """
        original = self.first.read_bytes()
        options = (
            'FORMAT_CHECK_ONLY=1',
            'TEST_FILES=src/group/first.py',
        )
        self.assertNotEqual(self.run_target('test.format', *options), 0)
        self.assertEqual(self.first.read_bytes(), original)
        self.first.write_text('value = missing\n')
        self.assertEqual(self.run_target('test.format', *options), 0)
        self.assertEqual(self.other.read_bytes(), original)

    def test_lint_reports_fixable_violations_without_rewriting(self) -> None:
        """
        Report an unused import even when the project enables autofixes.
        """
        config = self.root / 'pyproject.toml'
        selection = 'TEST_FILES=src/group/first.py'
        original = b'import os\n'
        for setting in ('fix', 'fix-only'):
            with self.subTest(setting=setting):
                config.write_text(
                    '[tool.ruff]\n' + setting + ' = true\n'
                    "[tool.ruff.lint]\nselect = [\n    'F401',\n]\n"
                )
                self.first.write_bytes(original)
                result = self.run_target('test.lint', selection)
                self.assertEqual(self.first.read_bytes(), original)
                self.assertNotEqual(result, 0)
                self.first.write_text('value = 1\n')
                self.assertEqual(self.run_target('test.lint', selection), 0)

    def test_lint_reports_only_selected_violations(self) -> None:
        """
        Include the second file only when the list or directory selects it.
        """
        self.first.write_text('value = 1\n')
        self.assertEqual(
            self.run_target('test.lint', 'TEST_FILES=src/group/first.py'), 0
        )
        for paths in (
            'src/group/first.py src/group/second.py',
            'src/group/',
        ):
            with self.subTest(paths=paths):
                selection = 'TEST_FILES=' + paths
                self.assertNotEqual(self.run_target('test.lint', selection), 0)
                self.second.write_text('value = 2\n')
                self.assertEqual(self.run_target('test.lint', selection), 0)
                self.second.write_text('value=missing\n')

    def test_default_and_empty_selection_check_all_source(self) -> None:
        """
        Include every source file and exclude files outside src.
        """
        outside = self.root / 'outside.py'
        outside.write_text('value=missing\n')
        for option in (
            'FORMAT_CHECK_ONLY=0',
            'TEST_FILES=',
            'TEST_FILES=   ',
        ):
            with self.subTest(option=option):
                for path in (self.first, self.second, self.other):
                    path.write_text('value=missing\n')
                self.assertNotEqual(self.run_target('test.lint', option), 0)
                self.assertEqual(self.run_target('test.format', option), 0)
                for path in (self.first, self.second, self.other):
                    self.assertEqual(path.read_text(), 'value = missing\n')
                    path.write_text('value = 1\n')
                self.assertEqual(self.run_target('test.lint', option), 0)
                self.assertEqual(outside.read_text(), 'value=missing\n')

    def test_ruff_treats_each_selector_as_a_literal_path(self) -> None:
        """
        Format selected files and leave possible expansion targets untouched.
        """
        (self.root / 'list').write_text('other.py\n')
        other = self.root / 'other.py'
        other.write_bytes(b'value=missing\n')
        (self.root / 'irst.py').write_text('value=missing\n')
        (self.root / '$pair.py').write_text('value=missing\n')
        for name in (
            '-',
            '@list',
            '--help',
            '-example.py',
            '$first.py',
            '$$pair.py',
            '$(first.py',
            '*.py',
            'file?.py',
            '[a].py',
            "café's;sample.py",
            './src/group/first.py',
            str(self.second),
        ):
            with self.subTest(name=name):
                selected = self.root / name
                selected.write_text('value=1\n')
                selection = 'TEST_FILES=' + name
                self.assertEqual(self.run_target('test.format', selection), 0)
                self.assertEqual(selected.read_text(), 'value = 1\n')
                self.assertEqual(other.read_bytes(), b'value=missing\n')
                self.assertEqual(self.run_target('test.lint', selection), 0)
                selected.write_text('value = missing\n')
                self.assertNotEqual(self.run_target('test.lint', selection), 0)

    def test_missing_paths_never_redirect_ruff(self) -> None:
        """
        Reject missing literal paths without reading stdin or a response file.
        """
        (self.root / 'list').write_text('other.py\n')
        other = self.root / 'other.py'
        for name in ('@list', '-', 'src/group/first.py @list'):
            with self.subTest(name=name):
                selection = 'TEST_FILES=' + name
                self.first.write_text('value = 1\n')
                other.write_bytes(b'value=1\n')
                result = self.run_target('test.format', selection)
                self.assertEqual(other.read_bytes(), b'value=1\n')
                self.assertNotEqual(result, 0)
                self.assertNotEqual(self.run_target('test.lint', selection), 0)

    def test_ruff_preserves_mixed_paths(self) -> None:
        """
        Check relative, explicit and absolute paths together in one selection.
        """
        paths = (
            '@list',
            './$first.py',
            '$$pair.py',
            str(self.second),
        )
        for name in paths:
            (self.root / name).write_text('value=1\n')
        selection = 'TEST_FILES=' + ' '.join(paths)
        self.assertEqual(self.run_target('test.format', selection), 0)
        self.assertEqual(self.run_target('test.lint', selection), 0)
        for name in paths:
            with self.subTest(name=name):
                self.assertEqual((self.root / name).read_text(), 'value = 1\n')
        self.assertEqual(self.other.read_bytes(), b'value=missing\n')

    def test_missing_paths_fail_both_targets(self) -> None:
        """
        Propagate Ruff errors for nonexistent files.
        """
        for target in ('test.format', 'test.lint'):
            with self.subTest(target=target):
                self.assertNotEqual(self.run_target(target, 'TEST_FILES=absent.py'), 0)


class PythonTargetTests(TestCase):
    """
    Exercise native unittest selection and discovery through Make.

    Attributes:
        root: Temporary checkout containing two independent test suites.
    """

    def setUp(self) -> None:
        """
        Provide importable test files and a current installation stamp.
        """
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repository = Path(__file__).resolve().parents[3]
        shutil.copyfile(repository / 'Makefile', self.root / 'Makefile')
        for name in ('requirements.txt', 'requirements-dev.txt', 'pyproject.toml'):
            (self.root / name).touch()
        (self.root / 'installed').touch()
        package = self.root / 'src/rfc5646/tests'
        package.mkdir(parents=True)
        (package.parent / '__init__.py').touch()
        (package / '__init__.py').touch()
        (package / 'test_example.py').write_text(
            'import unittest\n'
            'class Example(unittest.TestCase):\n'
            '    def test_first(self): pass\n'
            '    def test_second(self): pass\n'
            'class Other(unittest.TestCase):\n'
            '    def test_other(self): pass\n'
        )
        automation = self.root / 'src/automation/tests'
        automation.mkdir(parents=True)
        (automation.parent / '__init__.py').touch()
        (automation / '__init__.py').touch()
        (automation / 'test_build.py').write_text(
            'import unittest\n'
            'class Build(unittest.TestCase):\n'
            '    def test_build(self): pass\n'
        )
        (automation / 'failure.py').write_text(
            'import unittest\n'
            'class Failure(unittest.TestCase):\n'
            '    def test_failure(self): self.fail("expected failure")\n'
        )

    def run_python_target(
        self, selectors: str | None, target: str = 'test.python'
    ) -> subprocess.CompletedProcess[str]:
        """
        Run the chosen target independently of the parent Make invocation.

        Args:
            selectors: Space-separated selectors or None to omit TEST_TARGETS.
            target: Aggregate Python target or a suite-specific target.

        Returns:
            Make's exit status and captured command and unittest output.
        """
        environment = os.environ.copy()
        for name in ('MAKEFLAGS', 'TEST_TARGETS', 'PYTHONDONTWRITEBYTECODE'):
            environment.pop(name, None)
        environment['PYTHONPYCACHEPREFIX'] = str(self.root / 'user-cache')
        command = [
            'make',
            '--no-print-directory',
            target,
            'PYTHON=' + sys.executable,
            'VENV_INSTALL_STAMP=installed',
            'TEST_FILES=missing.py',
        ]
        if selectors is not None:
            command.append('TEST_TARGETS=' + selectors)
        return subprocess.run(
            command,
            cwd=self.root,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_selected_tests_write_bytecode_in_the_checkout(self) -> None:
        """
        Override the inherited prefix without caching next to source files.
        """
        result = self.run_python_target('rfc5646.tests.test_example')
        self.assertEqual(result.returncode, 0, result.stderr)
        cache = self.root / 'var/pycache'
        self.assertTrue(any(cache.rglob('test_example.*.pyc')))
        self.assertFalse((self.root / 'user-cache').exists())
        self.assertFalse(any((self.root / 'src').rglob('*.pyc')))

    def test_discovery_caches_both_suites(self) -> None:
        """
        Populate the project cache through both recursive discovery targets.
        """
        result = self.run_python_target(None)
        self.assertEqual(result.returncode, 0, result.stderr)
        cache = self.root / 'var/pycache'
        self.assertTrue(any(cache.rglob('test_example.*.pyc')))
        self.assertTrue(any(cache.rglob('test_build.*.pyc')))

    def test_docs_use_absolute_cache_prefix_without_writing(self) -> None:
        """
        Check the shared Make environment with a stand-in for MkDocs.
        """
        (self.root / 'mkdocs.py').write_text(
            'import sys\n'
            'from pathlib import Path\n'
            'assert sys.pycache_prefix == str(Path.cwd() / "var/pycache")\n'
            'assert sys.dont_write_bytecode\n'
        )
        result = self.run_python_target(None, 'docs.build')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.root / 'var/pycache').exists())

    def test_selectors_run_once_with_native_overlap(self) -> None:
        """
        Compare verbose test names and counts for each selector form.
        """
        module = 'rfc5646.tests.test_example'
        case = module + '.Example'
        method = case + '.test_first'
        path = 'src/rfc5646/tests/test_example.py'
        automation = 'automation.tests.test_build'
        mixed = path + ' src/automation/tests/test_build.py'
        selections = {
            module: 'test_first test_second test_other',
            path: 'test_first test_second test_other',
            case: 'test_first test_second',
            method: 'test_first',
            automation: 'test_build',
            automation + '.Build': 'test_build',
            automation + '.Build.test_build': 'test_build',
            mixed: 'test_first test_second test_other test_build',
            case + ' ' + method: 'test_first test_second test_first',
        }
        for selectors, expected in selections.items():
            with self.subTest(selectors=selectors):
                result = self.run_python_target(selectors)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr.count('Ran '), 1)
                names = [
                    line.split()[0]
                    for line in result.stderr.splitlines()
                    if line.startswith('test_')
                ]
                self.assertEqual(names, expected.split())

    def test_file_selectors_preserve_literal_module_names(self) -> None:
        """
        Verify the selected module even when a different file would also pass.
        """
        source = self.root / 'src/automation/tests/test_build.py'
        shutil.copyfile(source, self.root / 'src/test_irst.py')
        for filename in (
            'src/test_$first.py',
            'src/test_$(first.py',
            'src/test_$$pair.py',
            '@sample.py',
            '-sample.py',
            'test_*.py',
        ):
            with self.subTest(filename=filename):
                shutil.copyfile(source, self.root / filename)
                result = self.run_python_target(filename)
                self.assertEqual(result.returncode, 0, result.stderr)
                module = filename.removesuffix('.py').replace('/', '.')
                self.assertIn(module + '.Build.test_build', result.stderr)
                self.assertIn('Ran 1 test', result.stderr)

    def test_invalid_imports_and_test_failures_propagate(self) -> None:
        """
        Require a failing command and the corresponding unittest diagnostic.
        """
        errors = {
            'rfc5646.tests.missing': 'ModuleNotFoundError',
            'automation.tests.missing': 'ModuleNotFoundError',
            'src/automation/tests/failure.py': 'AssertionError: expected failure',
        }
        for selector, message in errors.items():
            with self.subTest(selector=selector):
                result = self.run_python_target(selector)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)

    def test_empty_module_uses_native_unittest_result(self) -> None:
        """
        Preserve the installed Python version's behavior for zero tests.
        """
        selector = 'rfc5646.tests'
        native = subprocess.run(
            (sys.executable, '-B', '-m', 'unittest', '-v', selector),
            cwd=self.root,
            env=dict(os.environ, PYTHONPATH='src'),
            capture_output=True,
            text=True,
            check=False,
        )
        result = self.run_python_target(selector)
        self.assertIn('Ran 0 tests', native.stderr)
        self.assertIn('Ran 0 tests', result.stderr)
        self.assertEqual(result.returncode == 0, native.returncode == 0)

    def test_discovery_runs_both_suites_in_order(self) -> None:
        """
        Retain full distribution and automation discovery for blank selections.
        """
        for selectors in (None, '', '   '):
            with self.subTest(selectors=selectors):
                result = self.run_python_target(selectors)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertLess(
                    result.stderr.index('Ran 3 tests'),
                    result.stderr.index('Ran 1 test'),
                )

    def test_suite_targets_ignore_selectors(self) -> None:
        """
        Run only the requested full suite even with an invalid selector.
        """
        suites = {
            'test.python.distribution': 'Ran 3 tests',
            'test.python.automation': 'Ran 1 test',
        }
        for target, expected in suites.items():
            with self.subTest(target=target):
                result = self.run_python_target('missing', target)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stderr.count('Ran '), 1)
                self.assertIn(expected, result.stderr)


class AggregateTargetTests(TestCase):
    """
    Check the aggregate targets with real Ruff and unittest commands.

    Attributes:
        root: Temporary project with one test in each suite.
        source: Extra source file used to exercise Ruff selection and errors.
    """

    def setUp(self) -> None:
        """
        Create formatted suites and a file named after the phony target.
        """
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repository = Path(__file__).resolve().parents[3]
        shutil.copyfile(repository / 'Makefile', self.root / 'Makefile')
        _write_ruff_config(self.root)
        for name in ('requirements.txt', 'requirements-dev.txt'):
            (self.root / name).touch()
        (self.root / 'installed').touch()
        (self.root / 'test.check').touch()
        distribution = self.root / 'src/rfc5646/tests'
        automation = self.root / 'src/automation/tests'
        for directory in (distribution, automation):
            directory.mkdir(parents=True)
            (directory.parent / '__init__.py').touch()
            (directory / '__init__.py').touch()
            (directory / 'test_sample.py').write_text(
                'import unittest\n\n\n'
                'class Sample(unittest.TestCase):\n'
                '    def test_sample(self):\n'
                '        pass\n'
            )
        self.source = self.root / 'src/example.py'

    def run_check(
        self, *arguments: str, selectors: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        """
        Run Make and verify that the source tree retains its original bytes.

        Args:
            *arguments: Aggregate target and optional variable assignments.
            selectors: Optional selector values supplied through the environment.

        Returns:
            The command result with captured output for order and error checks.
        """
        environment = os.environ.copy()
        for name in ('MAKEFLAGS', 'TEST_TARGETS', 'TEST_FILES', 'FORMAT_CHECK_ONLY'):
            environment.pop(name, None)
        if selectors is not None:
            environment.update(selectors)
        command = (
            'make',
            '--no-print-directory',
            'PYTHON=' + sys.executable,
            'VENV_INSTALL_STAMP=installed',
            *arguments,
        )
        before = {path: path.read_bytes() for path in self.root.rglob('*.py')}
        result = subprocess.run(
            command,
            cwd=self.root,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        after = {path: path.read_bytes() for path in self.root.rglob('*.py')}
        self.assertEqual(after, before)
        return result

    def test_check_matches_check_only_with_independent_selectors(self) -> None:
        """
        Compare all four combinations with the original check-only invocation.
        """
        for select_files in (False, True):
            for select_tests in (False, True):
                with self.subTest(files=select_files, tests=select_tests):
                    options = []
                    self.source.write_text('value = 1\n')
                    if select_files:
                        self.source.write_text('value=missing\n')
                        options.append('TEST_FILES=src/automation/tests/test_sample.py')
                    if select_tests:
                        options.append(
                            'TEST_TARGETS=src/automation/tests/test_sample.py'
                        )
                    reference = self.run_check('test', 'FORMAT_CHECK_ONLY=1', *options)
                    result = self.run_check('test.check', *options)
                    self.assertEqual(reference.returncode, 0, reference.stderr)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(
                        result.stdout.splitlines()[1:], reference.stdout.splitlines()
                    )
                    output = result.stdout
                    self.assertLess(
                        output.index('ruff format'), output.index('ruff check')
                    )
                    self.assertLess(
                        output.index('ruff check'), output.index('unittest')
                    )
                    if select_tests:
                        self.assertIn(
                            'src.automation.tests.test_sample.Sample.test_sample',
                            result.stderr,
                        )
                        self.assertEqual(result.stderr.count('Ran 1 test'), 1)
                    else:
                        self.assertLess(
                            output.index('test.python.distribution'),
                            output.index('test.python.automation'),
                        )
                        self.assertEqual(result.stderr.count('Ran 1 test'), 2)

    def test_aggregate_targets_forward_literal_selectors(self) -> None:
        """
        Preserve both selections from the command line and the environment.
        """
        self.source.write_text('value=missing\n')
        (self.root / 'list').write_text('src/example.py\n')
        (self.root / '@list').write_text('value = 1\n')
        (self.root / '$(first.py').write_text('value = 2\n')
        shutil.copyfile(
            self.root / 'src/automation/tests/test_sample.py',
            self.root / 'test_$first.py',
        )
        selectors = {
            'TEST_FILES': '@list $(first.py',
            'TEST_TARGETS': 'test_$first.py',
        }
        for target in ('test', 'test.check'):
            for origin in ('command', 'environment'):
                with self.subTest(target=target, origin=origin):
                    if origin == 'command':
                        result = self.run_check(
                            target,
                            'FORMAT_CHECK_ONLY=1',
                            'TEST_FILES=' + selectors['TEST_FILES'],
                            'TEST_TARGETS=' + selectors['TEST_TARGETS'],
                        )
                    else:
                        result = self.run_check(
                            target, 'FORMAT_CHECK_ONLY=1', selectors=selectors
                        )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertIn('test_$first.Sample.test_sample', result.stderr)
                    self.assertEqual(result.stderr.count('Ran 1 test'), 1)

    def test_invalid_literal_paths_stop_before_lint(self) -> None:
        """
        Detect missing and unformatted paths without following a response file.
        """
        (self.root / 'list').write_text('src/example.py\n')
        self.source.write_text('value = 1\n')
        (self.root / '$first.py').write_text('value=1\n')
        (self.root / 'irst.py').write_text('value = 1\n')
        for target in ('test', 'test.check'):
            for path in ('@list', '$first.py'):
                with self.subTest(target=target, path=path):
                    result = self.run_check(
                        target, 'FORMAT_CHECK_ONLY=1', 'TEST_FILES=' + path
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(path, result.stdout + result.stderr)
                    self.assertNotIn('ruff check', result.stdout)

    def test_check_stops_at_each_failure_without_rewriting(self) -> None:
        """
        Propagate format, lint and unittest errors even with a conflicting flag.
        """
        failures = {
            'value=1\n': 'ruff format',
            'value = missing\n': 'ruff check',
            'value = 1\n': 'unittest',
        }
        for source, stage in failures.items():
            with self.subTest(stage=stage):
                self.source.write_text(source)
                result = self.run_check(
                    'test.check',
                    'FORMAT_CHECK_ONLY=0',
                    'TEST_TARGETS=rfc5646.tests.missing',
                )
                self.assertNotEqual(result.returncode, 0)
                commands = [
                    line for line in result.stdout.splitlines() if ' -m ' in line
                ]
                self.assertIn(stage, commands[-1])
