"""
Test GitHub CLI access and pull request reuse without an external service.
"""

import json
from contextlib import redirect_stderr
from contextlib import redirect_stdout
from io import StringIO
from os import environ
from subprocess import CalledProcessError
from subprocess import CompletedProcess
from unittest import TestCase
from unittest.mock import Mock
from unittest.mock import patch

from automation import github
from automation.github import ensure_pull_request


class GitHubTests(TestCase):
    """
    Exercise repository queries and mutations against a fake GitHub CLI.
    """

    def setUp(self) -> None:
        """
        Select a deterministic repository for all commands.
        """
        self.enterContext(patch.dict(environ, GH_REPO='test/repo'))

    def test_open_pr_reuses_existing_pull_request(self) -> None:
        """
        Avoid creating a duplicate PR while preserving the title and body.
        """
        existing = {
            'number': 1,
            'title': 'Title',
        }
        with (
            patch('automation.github.find_open_pull_request', return_value=existing),
            patch('automation.github.run_command') as run,
        ):
            ensure_pull_request('head', 'base', 'Title')
            run.assert_not_called()

    def test_ambiguous_creation_failure(self) -> None:
        """
        Repeat the same lookup and change only a recovered request's title.
        """
        existing = {
            'number': 1,
            'title': 'Old',
            'body': 'Manual description',
        }
        responses = [
            None,
            existing,
        ]
        lookup = Mock(side_effect=responses)
        with (
            patch(
                'automation.github.create_pull_request',
                side_effect=CalledProcessError(1, 'gh'),
            ) as create,
            patch('automation.github.run_command') as edit,
        ):
            ensure_pull_request('head', 'base', 'Title', 'Custom body', lookup)
        create.assert_called_once_with('head', 'base', 'Title', 'Custom body')
        self.assertEqual(lookup.call_count, 2)
        edit.assert_called_once_with(
            (
                'gh',
                'pr',
                'edit',
                '1',
                '--repo',
                'test/repo',
                '--title',
                'Title',
            ),
            display_output=True,
        )

    def test_recovery_preserves_manual_description(self) -> None:
        """
        Leave matching titles and user-written bodies untouched after a race.
        """
        existing = {
            'number': 1,
            'title': 'Title',
            'body': 'Manual description',
        }
        responses = [
            None,
            existing,
        ]
        with (
            patch('automation.github.find_open_pull_request', side_effect=responses),
            patch(
                'automation.github.create_pull_request',
                side_effect=CalledProcessError(1, 'gh'),
            ) as create,
            patch('automation.github.run_command') as edit,
        ):
            ensure_pull_request('head', 'base', 'Title', 'Generated description')
        create.assert_called_once_with('head', 'base', 'Title', 'Generated description')
        edit.assert_not_called()

    def test_default_description(self) -> None:
        """
        Use the title as the description when no body was supplied.
        """
        with (
            patch('automation.github.find_open_pull_request', return_value=None),
            patch('automation.github.create_pull_request') as create,
        ):
            ensure_pull_request('head', 'base', 'Title')
        create.assert_called_once_with('head', 'base', 'Title', 'Title')

    def test_read_resource(self) -> None:
        """
        Preserve resource fields and reject non-object responses.
        """
        with patch('automation.github.run_command', return_value=b'{"id": 42}') as run:
            self.assertEqual(github.read_resource('user')['id'], 42)
            run.assert_called_once_with(('gh', 'api', 'user'))
            run.return_value = b'[]'
            with self.assertRaises(ValueError):
                github.read_resource('user')

    def test_paginated_lookup(self) -> None:
        """
        Find a later same-repository PR after forks and deleted sources.
        """
        matching = {
            'head': {
                'ref': 'feature/a+b',
                'repo': {
                    'full_name': 'test/repo',
                },
            },
            'base': {
                'ref': 'main',
            },
            'number': 7,
            'title': 'Title',
        }
        other = dict(matching, head=dict(matching['head'], ref='other'), number=8)
        pages = [
            [
                {
                    'head': {
                        'repo': {
                            'full_name': 'fork/repo',
                        },
                    },
                },
                {
                    'head': {
                        'repo': None,
                    },
                },
                {
                    'head': {},
                },
                other,
            ],
            [
                matching,
            ],
        ]
        with patch(
            'automation.github.run_command', return_value=json.dumps(pages).encode()
        ) as run:
            self.assertEqual(
                github.find_open_pull_request('feature/a+b', 'main'), matching
            )
            run.assert_called_once_with(
                (
                    'gh',
                    'api',
                    '--paginate',
                    '--slurp',
                    'repos/test/repo/pulls?state=open&base=main&per_page=100'
                    '&head=test%3Afeature%2Fa%2Bb',
                )
            )
            expected = [
                other,
                matching,
            ]
            self.assertEqual(github.list_open_pull_requests('main'), expected)
            self.assertIsNone(github.find_open_pull_request('missing', 'main'))

    def test_empty_lookup_creates_once(self) -> None:
        """
        Create a PR with the supplied description after a successful miss.
        """
        with patch('automation.github.run_command', return_value=b'[[]]') as run:
            ensure_pull_request('head', 'base', 'Title', 'Description')
        self.assertEqual(run.call_count, 2)
        run.assert_called_with(
            (
                'gh',
                'pr',
                'create',
                '--repo',
                'test/repo',
                '--head',
                'head',
                '--base',
                'base',
                '--title',
                'Title',
                '--body',
                'Description',
            ),
            display_output=True,
        )

    def test_malformed_lookup_stops_creation(self) -> None:
        """
        Never treat a malformed response as proof that a PR is absent.
        """
        for output in (
            b'invalid',
            b'{}',
            b'[{}]',
            b'[[null]]',
            b'[[{}]]',
            b'[[{"head":{"repo":42}}]]',
            b'[[{"head":{"repo":{"full_name":"test/repo"}}}]]',
        ):
            with (
                self.subTest(output=output),
                patch('automation.github.run_command', return_value=output) as run,
                self.assertRaises(ValueError),
            ):
                ensure_pull_request('head', 'base', 'Title')
            self.assertEqual(run.call_count, 1)

    def test_api_errors_stop_creation(self) -> None:
        """
        Propagate API errors without issuing a second command.
        """
        with (
            patch(
                'automation.github.run_command', side_effect=CalledProcessError(1, 'gh')
            ) as run,
            self.assertRaises(CalledProcessError),
        ):
            ensure_pull_request('head', 'base', 'Title')
        self.assertEqual(run.call_count, 1)

    def test_failed_recovery_lookup_does_not_retry_creation(self) -> None:
        """
        Propagate a second lookup failure without attempting another write.
        """
        responses = [
            None,
            CalledProcessError(1, 'gh api'),
        ]
        with (
            patch('automation.github.find_open_pull_request', side_effect=responses),
            patch(
                'automation.github.create_pull_request',
                side_effect=CalledProcessError(1, 'gh pr create'),
            ) as create,
            self.assertRaises(CalledProcessError) as failure,
        ):
            ensure_pull_request('head', 'base', 'Title')
        self.assertEqual(failure.exception.cmd, 'gh api')
        create.assert_called_once()

    def test_creation_failure_without_match(self) -> None:
        """
        Repeat the caller's lookup and propagate the original creation error.
        """
        lookup = Mock(return_value=None)
        error = CalledProcessError(1, 'gh')
        with (
            patch('automation.github.create_pull_request', side_effect=error) as create,
            self.assertRaises(CalledProcessError) as failure,
        ):
            ensure_pull_request('head', 'base', 'Title', lookup=lookup)
        self.assertIs(failure.exception, error)
        self.assertEqual(lookup.call_count, 2)
        lookup.assert_called_with('head', 'base')
        create.assert_called_once()

    def test_edit_error_does_not_trigger_creation(self) -> None:
        """
        Preserve a matching PR when updating its title fails.
        """
        existing = {
            'number': 7,
            'title': 'Old',
        }
        lookup = Mock(return_value=existing)
        with (
            patch(
                'automation.github.run_command', side_effect=CalledProcessError(1, 'gh')
            ) as run,
            self.assertRaises(CalledProcessError),
        ):
            ensure_pull_request('head', 'base', 'Title', lookup=lookup)
        lookup.assert_called_once_with('head', 'base')
        self.assertEqual(run.call_count, 1)
        self.assertEqual(run.call_args.args[0][2], 'edit')

    def test_cli_diagnostics_redact_credentials(self) -> None:
        """
        Preserve safe CLI diagnostics without leaking tokens or URL passwords.
        """
        result = CompletedProcess(
            'gh', 1, stdout=b'job-secret', stderr=b'failed https://user:pass@host/repo'
        )
        with (
            patch.dict(environ, GH_TOKEN='job-secret'),
            patch('automation.remote.subprocess.run', return_value=result) as run,
            redirect_stderr(StringIO()) as errors,
            self.assertRaises(CalledProcessError) as failure,
        ):
            github.read_resource('user')
        self.assertEqual(errors.getvalue(), 'failed https://[redacted]@host/repo')
        self.assertEqual(failure.exception.stderr, errors.getvalue().encode())
        self.assertEqual(failure.exception.stdout, b'[redacted]')
        self.assertNotIn('job-secret', str(run.call_args))

    def test_create_displays_pull_request_url(self) -> None:
        """
        Keep the CLI's successful creation output visible.
        """
        url = 'https://example.com/test/repo/pull/7\n'
        with (
            patch(
                'automation.remote.subprocess.run',
                return_value=CompletedProcess('gh', 0, stdout=url.encode()),
            ),
            redirect_stdout(StringIO()) as output,
        ):
            github.create_pull_request('head', 'main', 'Title', 'Body')
        self.assertEqual(output.getvalue(), url)
