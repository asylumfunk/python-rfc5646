"""
Exercise shared Git commands and repository queries without network access.
"""

import subprocess
from contextlib import chdir
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from automation import git


class GitCommandTests(TestCase):
    """
    Verify output contracts, credential handling and predicate statuses.
    """

    def test_output_formats(self) -> None:
        """
        Preserve binary data and exact text while trimming revision output.
        """
        with patch('automation.git.subprocess.check_output') as command:
            command.return_value = b'\xff\x00\r\n'
            self.assertEqual(git.run_bytes('diff'), command.return_value)
            command.return_value = b'  abc123 \r\n\n'
            self.assertEqual(git.read_text('show'), '  abc123 \r\n\n')
            self.assertEqual(git.read_revision('rev-parse', 'HEAD'), 'abc123')

    def test_remote_credentials(self) -> None:
        """
        Override credential helpers only for remote calls in GitHub Actions.
        """
        with (
            patch.dict('os.environ', GITHUB_ACTIONS='true', GH_TOKEN='job-secret'),
            patch('automation.git.subprocess.check_output') as local,
            patch('automation.remote.subprocess.run') as remote,
        ):
            git.run_bytes('status')
            local.assert_called_once_with(('git', 'status'))
            remote.assert_not_called()
            remote.return_value = subprocess.CompletedProcess(
                'git', 0, stdout=b' output\n', stderr=b''
            )
            self.assertEqual(git.read_text('fetch', remote=True), ' output\n')
            remote.assert_called_once_with(
                (
                    'git',
                    '-c',
                    'credential.helper=',
                    '-c',
                    'credential.helper=!gh auth git-credential',
                    'fetch',
                ),
                capture_output=True,
                check=False,
            )
            with patch.dict('os.environ', GITHUB_ACTIONS='false'):
                git.run_bytes('fetch', remote=True)
            remote.assert_called_with(
                ('git', 'fetch'), capture_output=True, check=False
            )

    def test_remote_failure_redacts_credentials(self) -> None:
        """
        Keep rejection details and remove secrets from stderr and the exception.
        """
        result = subprocess.CompletedProcess(
            'git',
            128,
            stderr=b'rejected https://user:pass@host/repo job-token other-token',
        )
        with (
            patch.dict('os.environ', GH_TOKEN='job-token', GITHUB_TOKEN='other-token'),
            patch('automation.remote.subprocess.run', return_value=result),
            redirect_stderr(StringIO()) as diagnostic,
            self.assertRaises(subprocess.CalledProcessError) as failure,
        ):
            git.remote_branch_tip('main')
        expected = 'rejected https://[redacted]@host/repo [redacted] [redacted]'
        self.assertEqual(diagnostic.getvalue(), expected)
        self.assertEqual(failure.exception.stderr, expected.encode())

    def test_predicate_status(self) -> None:
        """
        Distinguish negative ancestry results from Git command errors.
        """
        for status in (0, 1, 128):
            with (
                self.subTest(status=status),
                patch(
                    'automation.git.subprocess.run',
                    return_value=subprocess.CompletedProcess('git', status),
                ) as command,
            ):
                if status == 128:
                    with self.assertRaises(subprocess.CalledProcessError):
                        git.is_ancestor('old', 'new')
                else:
                    self.assertEqual(git.is_ancestor('old', 'new'), status == 0)
                command.assert_called_once_with(
                    ('git', 'merge-base', '--is-ancestor', 'old', 'new'), check=False
                )

    def test_remote_branch_tip(self) -> None:
        """
        Match a full branch name and preserve the empty creation lease.
        """
        with patch('automation.git.read_text') as query:
            query.return_value = 'a\trefs/heads/refs/heads/main\nb\trefs/heads/main\n'
            self.assertEqual(git.remote_branch_tip('main'), 'b')
            query.assert_called_once_with(
                'ls-remote', '--refs', 'origin', 'refs/heads/main', remote=True
            )
            query.return_value = ''
            self.assertEqual(git.remote_branch_tip('missing'), '')


class GitPushTests(TestCase):
    """
    Check push refspecs and failure handling without contacting a remote.
    """

    def test_push_without_lease(self) -> None:
        """
        Omit the lease when no previous tip was supplied.
        """
        with patch('automation.git.run_bytes') as command:
            git.push_branch('main')
        command.assert_called_once_with(
            'push', 'origin', 'HEAD:refs/heads/main', remote=True
        )

    def test_create_branch_from_prepared_commit(self) -> None:
        """
        Require an absent branch and push the validated commit explicitly.
        """
        with patch('automation.git.run_bytes') as command:
            git.push_branch('release/prepare', '', source='prepared')
        command.assert_called_once_with(
            'push',
            '--force-with-lease=refs/heads/release/prepare:',
            'origin',
            'prepared:refs/heads/release/prepare',
            remote=True,
        )

    def test_update_branch_and_tag_atomically(self) -> None:
        """
        Publish HEAD and the release tag together under the branch lease.
        """
        with patch('automation.git.run_bytes') as command:
            git.push_branch('release/stable', 'base', 'v1.2.3')
        command.assert_called_once_with(
            'push',
            '--atomic',
            '--force-with-lease=refs/heads/release/stable:base',
            'origin',
            'HEAD:refs/heads/release/stable',
            'refs/tags/v1.2.3',
            remote=True,
        )

    def test_push_failure_preserves_lease(self) -> None:
        """
        Surface stale leases and other Git failures without retrying.
        """
        for status in (1, 128):
            error = subprocess.CalledProcessError(status, 'git push')
            with (
                self.subTest(status=status),
                patch('automation.git.run_bytes', side_effect=error) as command,
                self.assertRaises(subprocess.CalledProcessError) as failure,
            ):
                git.push_branch('release/prepare', 'old', source='prepared')
            self.assertIs(failure.exception, error)
            command.assert_called_once_with(
                'push',
                '--force-with-lease=refs/heads/release/prepare:old',
                'origin',
                'prepared:refs/heads/release/prepare',
                remote=True,
            )

    def test_empty_source_cannot_delete_branch(self) -> None:
        """
        Reject a missing revision before Git can interpret it as deletion.
        """
        with (
            patch('automation.git.run_bytes') as command,
            self.assertRaisesRegex(ValueError, 'source revision'),
        ):
            git.push_branch('main', 'old', source='')
        command.assert_not_called()


class GitCheckoutTests(TestCase):
    """
    Query an isolated repository with a known initial branch and commit.
    """

    def setUp(self) -> None:
        """
        Set a repository-local identity for every commit in the test.
        """
        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(chdir(directory))
        git.run_bytes('init', '-q', '-b', 'main')
        git.run_bytes('config', '--local', 'user.name', 'Test')
        git.run_bytes('config', '--local', 'user.email', 'test@example.com')
        git.run_bytes('commit', '--allow-empty', '-m', 'Initial commit')

    def test_branch_and_detached_head(self) -> None:
        """
        Return an empty name only for a detached checkout.
        """
        self.assertEqual(git.current_branch(), 'main')
        git.run_bytes('checkout', '-q', '--detach', 'HEAD')
        self.assertEqual(git.current_branch(), '')

    def test_checkout_changes(self) -> None:
        """
        Distinguish ignored, untracked, staged and unstaged files.
        """
        Path('.git/info/exclude').write_text('ignored\n')
        Path('ignored').touch()
        self.assertTrue(git.is_worktree_clean())
        path = Path('example')
        path.touch()
        self.assertFalse(git.is_worktree_clean())
        git.run_bytes('add', 'example')
        self.assertFalse(git.is_worktree_clean())
        self.assertFalse(git.diff_is_empty('--cached'))
        self.assertTrue(git.diff_is_empty())
        git.run_bytes('commit', '-m', 'Add example')
        path.write_text('changed')
        self.assertFalse(git.is_worktree_clean())
        self.assertFalse(git.diff_is_empty())

    def test_unfinished_operations(self) -> None:
        """
        Detect file and directory markers even when the checkout is clean.
        """
        self.assertFalse(git.has_unfinished_operation())
        for marker in (
            'MERGE_HEAD',
            'CHERRY_PICK_HEAD',
            'REVERT_HEAD',
            'BISECT_START',
        ):
            with self.subTest(marker=marker):
                path = Path('.git') / marker
                path.touch()
                self.assertTrue(git.has_unfinished_operation())
                path.unlink()
        for marker in (
            'rebase-apply',
            'rebase-merge',
            'sequencer',
        ):
            with self.subTest(marker=marker):
                path = Path('.git') / marker
                path.mkdir()
                self.assertTrue(git.has_unfinished_operation())
                path.rmdir()
