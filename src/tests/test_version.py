"""
Test candidate preparation without network or publishing.
"""

import unittest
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
