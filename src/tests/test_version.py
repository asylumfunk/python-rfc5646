"""
Test candidate preparation without network or publishing.
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import version


class VersionTests(unittest.TestCase):
    """
    Verify automatic and explicit increments.
    """

    def test_bumps(self) -> None:
        for message, expected in (
            ('docs: notes', '1.2.3'),
            ('fix(parser): bug', '1.2.4'),
            ('feat: new', '1.3.0'),
            ('feat!: incompatible', '2.0.0'),
            ('fix: change\n\nBREAKING CHANGE: old API', '2.0.0'),
        ):
            with (
                self.subTest(message=message),
                patch('version.history', return_value=('1.2.3', [message])),
            ):
                self.assertEqual(version.bump(), expected)

    def test_explicit(self) -> None:
        with patch('version.history', return_value=('1.2.3', [])):
            self.assertEqual(version.bump('major'), '2.0.0')
            self.assertEqual(version.bump('minor'), '1.3.0')
            self.assertEqual(version.bump('patch'), '1.2.4')

    def test_invalid_versions(self) -> None:
        for value in ('1.0', '01.2.3', '1.2.3-rc1'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                version.version_tuple(value)

    def release_repository(self) -> Path:
        """
        Create a known release history with the actual build entry points.
        """
        root = Path(__file__).resolve().parents[2]
        repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (repo / 'src').mkdir()
        for filename in ('Makefile', 'src/version.py', 'src/release.py'):
            shutil.copyfile(root / filename, repo / filename)
        for args in (
            ('init', '-b', 'main'),
            ('config', 'user.name', 'Test'),
            ('config', 'user.email', 'test@example.com'),
            ('add', '.'),
            ('commit', '-m', 'Initial release'),
            ('tag', 'v1.2.3'),
            ('commit', '--allow-empty', '-m', 'feat: new feature'),
        ):
            subprocess.run(('git', *args), cwd=repo, check=True, capture_output=True)
        return repo

    def test_release_number_target(self) -> None:
        """
        Preserve version calculation and numeric-only output through Make.
        """
        root = self.release_repository()
        for mode, current, previous in (
            ('auto', '1.3.0', '1.2.3'),
            ('major', '2.0.0', '2.0.0'),
            ('minor', '1.3.0', '1.3.0'),
            ('patch', '1.2.4', '1.2.4'),
        ):
            for ref, expected in (('HEAD', current), ('HEAD~1', previous)):
                with self.subTest(mode=mode, ref=ref):
                    output = subprocess.check_output(
                        (
                            'make',
                            '--no-print-directory',
                            'release.number',
                            f'PYTHON={sys.executable}',
                            f'VERSION_BUMP={mode}',
                            f'VERSION_ARGS=--ref {ref}',
                        ),
                        cwd=root,
                        text=True,
                    )
                    self.assertEqual(output, f'{expected}\n')

    def test_release_number_rejects_invalid_arguments(self) -> None:
        """
        Report invalid bump modes and refs without printing a version.
        """
        root = self.release_repository()
        for argument in ('VERSION_BUMP=invalid', 'VERSION_ARGS=--ref invalid-ref'):
            with self.subTest(argument=argument):
                result = subprocess.run(
                    (
                        'make',
                        '--no-print-directory',
                        'release.number',
                        f'PYTHON={sys.executable}',
                        argument,
                    ),
                    cwd=root,
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')
