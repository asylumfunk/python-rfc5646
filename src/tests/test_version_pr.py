"""
Exercise the separate release preparation and publication steps.
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class VersionPullRequestTests(unittest.TestCase):
    """
    Verify candidate preservation and publication against a local remote.
    """

    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.script = Path(__file__).resolve().parents[2] / 'bin/version_pr.sh'
        self.metadata = self.repo / 'pyproject.toml'
        self.metadata.write_text('[project]\nversion = "1.0.0"\n')
        (self.repo / 'CHANGELOG.markdown').write_text('# Changelog\n')
        self.git('init', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.com')
        self.git('init', '--bare', str(self.root / 'remote'))
        self.git('remote', 'add', 'origin', str(self.root / 'remote'))
        self.git('add', '.')
        self.git('commit', '-m', 'Initial version')
        self.git('push', 'origin', 'main')
        self.git('checkout', '--detach', 'main')
        for name, content in (
            (
                'gh',
                'echo "$2" >> "$GH_LOG"\n'
                'if [ "$2" = list ]; then printf "%s" "$OPEN_PR"; fi\n',
            ),
            ('make', 'printf "%s\\n" "$@" > "$MAKE_LOG"\n'),
        ):
            path = self.root / name
            path.write_text('#!/bin/sh\n' + content)
            path.chmod(0o755)

    def git(self, *args: str) -> str:
        """
        Run Git in the temporary repository.
        """
        return subprocess.check_output(('git', *args), cwd=self.repo, text=True).strip()

    def step(self, command: str, **overrides: str) -> subprocess.CompletedProcess[str]:
        """
        Invoke a release step with local Git and stubbed external commands.
        """
        return subprocess.run(
            ('sh', str(self.script), command),
            cwd=self.repo,
            env={
                **os.environ,
                'PATH': f'{self.root}:{os.environ["PATH"]}',
                'BASE_BRANCH': 'main',
                'GH_REPO': 'test/repo',
                'GITHUB_ACTIONS': 'false',
                'GITHUB_OUTPUT': str(self.root / 'output'),
                'PYTHON': sys.executable,
                'MAKE': str(self.root / 'make'),
                'GH_LOG': str(self.root / 'gh.log'),
                'MAKE_LOG': str(self.root / 'make.log'),
                'OPEN_PR': '',
                **overrides,
            },
            capture_output=True,
            text=True,
        )

    def test_prepare_preserves_existing_candidate(self) -> None:
        """
        Forward an open candidate's version and branch tip to preparation.
        """
        self.metadata.write_text('[project]\nversion = "2.0.0"\n')
        self.assertEqual(self.step('publish').returncode, 0)
        tip = self.git('rev-parse', 'origin/build/release-candidate')
        self.git('checkout', '--detach', 'main')
        result = self.step('prepare', OPEN_PR='https://example.com/pull/1')
        self.assertEqual(result.returncode, 0, result.stderr)
        make_args = (self.root / 'make.log').read_text().splitlines()
        self.assertEqual(make_args[0], 'release')
        self.assertIn('VERSION_ARGS=--minimum-version 2.0.0', make_args)
        self.assertEqual((self.root / 'output').read_text(), f'previous_commit={tip}\n')
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'main'))

    def test_publish_rejects_stale_candidate(self) -> None:
        """
        Refuse publication when the remote tip differs from preparation.
        """
        self.metadata.write_text('[project]\nversion = "2.0.0"\n')
        result = self.step('publish', EXPECTED_RELEASE_COMMIT='stale')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('changed during preparation', result.stderr)
        self.assertEqual(self.git('rev-parse', 'HEAD'), self.git('rev-parse', 'main'))

    def test_publish_skips_unchanged_metadata(self) -> None:
        """
        Skip remote operations when preparation made no changes.
        """
        self.assertEqual(self.step('publish').returncode, 0)
        self.assertFalse((self.root / 'gh.log').exists())
