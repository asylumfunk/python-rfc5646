"""
Test release tag validation and upload gating.
"""

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import release


class ReleaseTests(unittest.TestCase):
    """
    Exercise release validation without contacting PyPI.
    """

    def test_version_matches_head_tag(self) -> None:
        with patch(
            'release.git',
            side_effect=[
                b'commit\n',
                b'commit\n',
                b'[project]\nversion = "0.1.0"\n',
            ],
        ):
            self.assertEqual(release.release_commit('v0.1.0'), 'commit')

    def test_invalid_tags(self) -> None:
        for tag in (
            '0.1.0',
            'v01.1.0',
            'v0.1.0-rc.1',
        ):
            with (
                self.subTest(tag=tag),
                self.assertRaisesRegex(ValueError, 'stable tag'),
            ):
                release.release_commit(tag)

    def test_tag_at_another_commit(self) -> None:
        with patch(
            'release.git',
            side_effect=[
                b'tag',
                b'head',
            ],
        ):
            with self.assertRaisesRegex(ValueError, 'point to HEAD'):
                release.release_commit('v0.1.0')

    def test_version_mismatch(self) -> None:
        with patch(
            'release.git',
            side_effect=[
                b'commit',
                b'commit',
                b'[project]\nversion = "0.2.0"\n',
            ],
        ):
            with self.assertRaisesRegex(ValueError, 'must match'):
                release.release_commit('v0.1.0')

    def test_invalid_check_only_values(self) -> None:
        for value in (
            '',
            'yes',
        ):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, '0 or 1'),
            ):
                release.publish('v0.1.0', value)

    def test_upload_requires_opt_in_and_successful_checks(self) -> None:
        for mode, failure, expected in (
            ('1', None, False),
            ('0', None, True),
            ('0', 'build', False),
            ('0', 'check', False),
        ):
            with self.subTest(mode=mode, failure=failure):
                with tempfile.TemporaryDirectory() as temporary:
                    output = Path(temporary)

                    def run(args: tuple[str | Path, ...], **kwargs: object) -> None:
                        if failure is not None and failure in args:
                            raise subprocess.CalledProcessError(1, args)
                        if 'build' in args:
                            (Path(args[4]) / 'package.whl').touch()
                            (Path(args[4]) / 'package.tar.gz').touch()

                    with (
                        patch('release.release_commit', return_value='commit'),
                        patch(
                            'release.Path',
                            side_effect=lambda path: (
                                output if path == 'var/release' else Path(path)
                            ),
                        ),
                        patch('release.subprocess.run', side_effect=run) as command,
                        patch('builtins.print'),
                    ):
                        if failure:
                            with self.assertRaises(subprocess.CalledProcessError):
                                release.publish('v0.1.0', mode)
                        else:
                            release.publish('v0.1.0', mode)
                    uploads = [
                        call.args[0][-2:]
                        for call in command.call_args_list
                        if 'upload' in call.args[0]
                    ]
                    self.assertEqual(len(uploads), int(expected))
                    if expected:
                        self.assertEqual(uploads[0][0].name, 'package.whl')
                        self.assertEqual(uploads[0][1].name, 'package.tar.gz')
