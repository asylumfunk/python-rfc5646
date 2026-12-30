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
        repository = Path(__file__).resolve().parents[2]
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
