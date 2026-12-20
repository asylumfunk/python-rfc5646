"""
Exercise pull request publishing against a local Git remote.
"""

import sys
from os import environ
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pull_request import fetch_merge
from pull_request import merge_pull_request
from pull_request import merge_request
from pull_request import open_pr
from pull_request import push_branch
from pull_request import reconcile
from pull_request import verify_transition


class PullRequestTests(TestCase):
    """
    Verify branch updates and PR creation with a fake GitHub CLI.
    """

    def setUp(self) -> None:
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.remote = self.root / 'remote'
        self.script = Path(__file__).resolve().parents[2] / 'src/pull_request.py'
        self.gh = self.root / 'gh'
        self.gh.write_text(
            '#!/bin/sh\n'
            'echo "$2" >> "$GH_LOG"\n'
            'if [ "$2" = list ]; then printf "%s" "$OPEN_PR"; fi\n',
            encoding='utf-8',
        )
        self.gh.chmod(0o755)
        self.log = self.root / 'gh.log'
        self.snapshot = self.repo / 'src/rfc5646/data/snapshot.txt'
        self.license_table = self.repo / 'LICENSES/README.markdown'
        for path in (self.snapshot, self.license_table, self.repo / 'unrelated'):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('original\n', encoding='utf-8')
        self.metadata = self.repo / 'pyproject.toml'
        self.metadata.write_text('[project]\nversion = "1.0.0"\n')
        self.changelog = self.repo / 'CHANGELOG.markdown'
        self.changelog.write_text('# Changelog\n')
        self.git('init', '-b', 'main')
        self.git('config', 'user.name', 'Test')
        self.git('config', 'user.email', 'test@example.com')
        self.git('init', '--bare', str(self.remote))
        self.git('remote', 'add', 'origin', str(self.remote))
        self.git('add', '.')
        self.git('commit', '-m', 'Initial data')
        self.git('push', 'origin', 'main')
        self.git('checkout', '--detach', 'main')

    def git(self, *args: str) -> str:
        """
        Run Git in the temporary checkout.
        """
        return run(
            ('git', *args), cwd=self.repo, check=True, capture_output=True, text=True
        ).stdout.strip()

    def publish(
        self,
        open_pr: str = '',
        *,
        operation: str = 'refresh.data',
        actions: bool = False,
    ) -> int:
        """
        Run the publisher and return its exit status.
        """
        result = run(
            (sys.executable, '-B', str(self.script), operation),
            cwd=self.repo,
            env={
                **environ,
                'PATH': f'{self.root}:{environ["PATH"]}',
                'BASE_BRANCH': 'main',
                'GH_REPO': 'test/repo',
                'GITHUB_ACTIONS': 'true' if actions else 'false',
                'GH_LOG': str(self.log),
                'OPEN_PR': open_pr,
            },
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            self.last_error = result.stderr
        return result.returncode

    def test_unchanged_files_skip_github(self) -> None:
        """
        Skip GitHub when snapshots and licensing metadata are unchanged.
        """
        self.snapshot.with_name('untracked.txt').touch()
        self.assertEqual(self.publish(), 0)
        self.assertFalse(self.log.exists())

    def test_create_update_and_recreate_refresh_pr(self) -> None:
        """
        Update a single open PR and create a new one after closure.
        """
        branch = 'chore/data/refresh'
        self.snapshot.write_text('first update\n', encoding='utf-8')
        self.license_table.write_text('new metadata\n', encoding='utf-8')
        (self.repo / 'unrelated').write_text('unrelated edit\n', encoding='utf-8')
        self.assertEqual(self.publish(), 0)
        first_tip = self.git('rev-parse', f'origin/{branch}')
        self.assertEqual(
            self.git('show', '-s', '--format=%ae', first_tip), 'test@example.com'
        )
        changed = self.git('diff', '--name-only', 'main', first_tip)
        self.assertEqual(
            changed.splitlines(),
            [
                'LICENSES/README.markdown',
                'src/rfc5646/data/snapshot.txt',
            ],
        )
        self.git('reset', '--hard', 'main')
        self.snapshot.write_text('first update\n', encoding='utf-8')
        self.license_table.write_text('new metadata\n', encoding='utf-8')
        self.assertEqual(self.publish('https://example.com/pull/1'), 0)
        self.assertEqual(self.git('rev-parse', f'origin/{branch}'), first_tip)

        self.snapshot.write_text('second update\n', encoding='utf-8')
        self.assertEqual(self.publish('https://example.com/pull/1'), 0)
        self.assertNotEqual(self.git('rev-parse', f'origin/{branch}'), first_tip)

        self.git('reset', '--hard', 'main')
        self.snapshot.write_text('third update\n', encoding='utf-8')
        self.assertEqual(self.publish(), 0)
        self.assertEqual(self.log.read_text(encoding='utf-8').count('create\n'), 2)

    def test_publish_updates_licensing_metadata_only(self) -> None:
        """
        Publish date changes even when the snapshots are identical.
        """
        self.license_table.write_text('updated dates\n', encoding='utf-8')
        self.assertEqual(self.publish(), 0)
        branch = 'origin/chore/data/refresh'
        self.assertEqual(
            self.git('diff', '--name-only', 'main', branch),
            'LICENSES/README.markdown',
        )

    def test_failed_push_does_not_create_pr(self) -> None:
        """
        Stop before creating a PR if the remote rejects the branch.
        """
        hook = self.remote / 'hooks/pre-receive'
        hook.write_text('#!/bin/sh\nexit 1\n', encoding='utf-8')
        hook.chmod(0o755)
        self.snapshot.write_text('new data\n', encoding='utf-8')
        self.assertNotEqual(self.publish(), 0)
        self.assertIn('pre-receive hook declined', self.last_error)
        self.assertEqual(self.log.read_text(encoding='utf-8'), 'list\n')

    def test_backport_preserves_development_notes(self) -> None:
        """
        Preserve unreleased development while adopting production history.
        """
        self.changelog.write_text('# Changelog\n\n## [Unreleased]\n\n- nominated\n')
        self.git('add', 'CHANGELOG.markdown')
        self.git('commit', '-m', 'Shared notes')
        base = self.git('rev-parse', 'HEAD')
        self.changelog.write_text(
            '# Changelog\n\n## [Unreleased]\n\n- nominated\n- new development\n'
            '  with continued text.\n'
        )
        self.git('add', 'CHANGELOG.markdown')
        self.git('commit', '-m', 'Development notes')
        target = self.git('rev-parse', 'HEAD')
        self.git('checkout', '--detach', base)
        self.metadata.write_text('[project]\nversion = "1.1.0"\n')
        self.changelog.write_text(
            '# Changelog\n\n## [Unreleased]\n\n'
            '## [1.1.0] - 2026-12-19\n\n- nominated\n\n'
            '[Unreleased]: https://example.com/compare/v1.1.0...HEAD\n'
            '[1.1.0]: https://example.com/releases/v1.1.0\n'
        )
        self.git('add', 'pyproject.toml', 'CHANGELOG.markdown')
        self.git('commit', '-m', 'Production release')
        production = self.git('rev-parse', 'HEAD')
        self.git('checkout', '--detach', target)
        run(
            ('git', 'merge', '--no-commit', '--no-ff', production),
            cwd=self.repo,
            capture_output=True,
            check=False,
        )
        result = run(
            (
                sys.executable,
                '-B',
                '-c',
                'from release import reconcile_metadata; import sys; '
                'reconcile_metadata(sys.argv[1], sys.argv[2], False)',
                production,
                target,
            ),
            cwd=self.repo,
            env={**environ, 'PYTHONPATH': str(self.script.parent)},
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.changelog.read_text().count('- nominated'), 1)
        self.assertIn(
            '- new development\n  with continued text.', self.changelog.read_text()
        )
        self.assertTrue(
            self.changelog.read_text().endswith(
                '[Unreleased]: https://example.com/compare/v1.1.0...HEAD\n'
                '[1.1.0]: https://example.com/releases/v1.1.0\n'
            )
        )
        self.assertIn('1.1.0', self.metadata.read_text())

    def test_release_transitions(self) -> None:
        from release import ReleaseTransition
        from release import transition

        for head, base, expected in (
            ('release/prepare', 'release/candidate', 'nominate release candidate'),
            ('release/candidate', 'release/stable', 'promote release candidate'),
            ('release/hotfix/urgent', 'release/stable', 'escalate release candidate'),
            ('release/stable', 'main', 'backport release candidate'),
            ('release/stable', 'release/candidate', 'synchronize release candidate'),
            (
                'release/sync/example',
                'release/candidate',
                'synchronize release candidate',
            ),
            ('release/backport/example', 'main', 'backport release candidate'),
            ('release/sync/example', 'main', None),
            ('release/backport/example', 'release/candidate', None),
            ('feature', 'release/stable', None),
            ('feature/example', 'main', 'development'),
            ('release/prepare', 'main', None),
            ('feature/example', 'release/candidate', None),
        ):
            with self.subTest(head=head, base=base):
                kind = transition({'head': {'ref': head}, 'base': {'ref': base}})
                self.assertEqual(kind, expected)
                if expected is not None:
                    self.assertIsInstance(kind, ReleaseTransition)

    def test_publish_rejects_existing_staged_changes(self) -> None:
        """
        Preserve unrelated staged work for both publishers.
        """
        (self.repo / 'unrelated').write_text('staged change')
        self.git('add', 'unrelated')
        for operation in ('refresh.data', 'release.candidate'):
            with self.subTest(operation=operation):
                self.assertNotEqual(self.publish(operation=operation), 0)
                self.assertEqual(
                    self.git('diff', '--cached', '--name-only'), 'unrelated'
                )
                self.assertFalse(self.log.exists())


class MergeRequestTests(TestCase):
    """
    Verify rocket comment authorization.
    """

    def test_reconciliation_defers_unpublished_production(self) -> None:
        """
        Gate both integration branches on the current production snapshot.
        """
        for published in (False, True):
            with (
                self.subTest(published=published),
                patch(
                    'pull_request.remote_tip',
                    side_effect=('new-production', 'candidate', 'main'),
                ),
                patch('pull_request.git'),
                patch('pull_request.ancestor', return_value=False),
                patch(
                    'pull_request.published_release', return_value=published
                ) as verify,
                patch('pull_request.integrate') as integrate,
                patch('pull_request.open_pr') as open_pr,
            ):
                reconcile()
                verify.assert_called_once_with('new-production')
                if published:
                    integrate.assert_any_call('new-production', 'main', 'main')
                    integrate.assert_any_call(
                        'new-production', 'candidate', 'release/candidate'
                    )
                    self.assertEqual(integrate.call_count, 2)
                else:
                    integrate.assert_not_called()
                open_pr.assert_not_called()

    def test_integration_approval_requires_published_production(self) -> None:
        """
        Validate publication for direct and temporary integration branches.
        """
        for head, base in (
            ('release/stable', 'main'),
            ('release/stable', 'release/candidate'),
            ('release/backport/example', 'main'),
            ('release/sync/example', 'release/candidate'),
        ):
            pr = {
                'head': {'ref': head, 'sha': 'head'},
                'base': {'ref': base, 'sha': 'base'},
            }
            with (
                self.subTest(head=head, base=base),
                patch('pull_request.remote_tip', return_value='production'),
                patch('pull_request.git'),
                patch('pull_request.ancestor', return_value=True),
                patch(
                    'pull_request.published_release', side_effect=(False, True)
                ) as verify,
            ):
                with self.assertRaisesRegex(
                    ValueError, 'publication on PyPI is incomplete'
                ):
                    verify_transition(pr, 'merge')
                verify_transition(pr, 'merge')
                self.assertEqual(verify.call_count, 2)
                verify.assert_called_with('production')

    def test_push_branch_preserves_lease_and_atomic_tag(self) -> None:
        """
        Use the correct push options for creation, updates and production tags.
        """
        for previous, tag, options, tags in (
            (None, None, (), ()),
            ('', None, ('--force-with-lease=refs/heads/release/stable:',), ()),
            (
                'base',
                'v1.2.3',
                ('--atomic', '--force-with-lease=refs/heads/release/stable:base'),
                ('refs/tags/v1.2.3',),
            ),
        ):
            with (
                self.subTest(previous=previous, tag=tag),
                patch('pull_request.git') as git,
            ):
                push_branch('release/stable', previous, tag)
                git.assert_called_once_with(
                    'push',
                    *options,
                    'origin',
                    'HEAD:refs/heads/release/stable',
                    *tags,
                    remote=True,
                )

    def test_fetch_merge_rejects_changed_revision_and_parents(self) -> None:
        """
        Reject changed tested revisions and unexpected commit ancestry.
        """
        for outputs, expected, message in (
            (('', 'new'), 'tested', 'proposed merge changed'),
            (('', 'tested', 'other head'), 'tested', 'Unexpected merge parents'),
            (('', 'tested', 'other head'), None, 'proposed merge changed'),
        ):
            with (
                self.subTest(expected=expected, outputs=outputs),
                patch('pull_request.git', side_effect=outputs),
                self.assertRaisesRegex(ValueError, message),
            ):
                fetch_merge(23, 'base', 'head', expected)

    def test_open_pr_reuses_existing_pull_request(self) -> None:
        """
        Avoid creating a duplicate PR while preserving the title and body.
        """
        with (
            patch('pull_request.git_prs', side_effect=('https://example.com/1', '')),
            patch('pull_request.create_pr') as create,
        ):
            open_pr('head', 'base', 'Title')
            create.assert_not_called()
            open_pr('head', 'base', 'Title')
            create.assert_called_once_with('head', 'base', 'Title', 'Title')

    def test_only_exact_rocket(self) -> None:
        for body in (
            '🚀🚀',
            'go 🚀',
            '🚀!',
            ':rocket:!',
            'go :rocket:',
            ':rocket::rocket:',
            '🚀 :rocket:',
            ':ROCKET:',
            '',
        ):
            event = {
                'issue': {'pull_request': True},
                'comment': {'body': body},
            }
            with patch('pull_request.api') as api:
                self.assertIsNone(merge_request(event))
                api.assert_not_called()

    def test_authorized_comment(self) -> None:
        event = {
            'issue': {'pull_request': True, 'number': 23},
            'comment': {'body': ' \n🚀 ', 'user': {'login': 'maintainer'}},
            'repository': {'default_branch': 'main'},
        }
        pr = {
            'state': 'open',
            'draft': False,
            'base': {'ref': 'main'},
        }
        with patch.dict(environ, {'GH_REPO': 'test/repo'}):
            for body in ('🚀', ' \n🚀 ', ':rocket:', ' \n:rocket: '):
                with self.subTest(body=body):
                    event['comment']['body'] = body
                    with patch(
                        'pull_request.api', side_effect=({'permission': 'write'}, pr)
                    ):
                        self.assertEqual(merge_request(event), pr)
                    with patch('pull_request.api', return_value={'permission': 'read'}):
                        self.assertIsNone(merge_request(event))

    def test_merge_attribution(self) -> None:
        """
        Attribute the merge to the commenter and authenticated token owner.
        """
        author = {'login': 'maintainer', 'id': 42}
        event = {'comment': {'user': author}}
        pr = {
            'number': 23,
            'base': {'ref': 'main', 'sha': 'base'},
            'head': {'ref': 'feature', 'sha': 'head'},
        }
        variables = {
            'TESTED_BASE': 'base',
            'TESTED_HEAD': 'head',
            'TESTED_MERGE': 'merge',
        }
        for committer in (author, {'login': 'token-owner', 'id': 84}):
            with self.subTest(committer=committer):
                with (
                    patch.dict(environ, variables),
                    patch('pull_request.merge_request', return_value=pr),
                    patch('pull_request.api', return_value=committer) as api,
                    patch('pull_request.git') as git,
                ):
                    git.side_effect = (
                        '',
                        'merge',
                        'base head',
                        '- change',
                        '',
                        '',
                        'tree',
                        'tree',
                        '',
                    )
                    merge_pull_request(event)
                    api.assert_called_once_with('user')
                    args = git.call_args_list[5].args
                    self.assertIn('author.name=maintainer', args)
                    self.assertIn(
                        'author.email=42+maintainer@users.noreply.github.com', args
                    )
                    self.assertIn(f'committer.name={committer["login"]}', args)
                    self.assertIn(
                        f'committer.email={committer["id"]}+'
                        f'{committer["login"]}@users.noreply.github.com',
                        args,
                    )
