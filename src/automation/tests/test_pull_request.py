"""
Exercise pull request publishing against a local Git remote.
"""

import sys
from contextlib import chdir
from os import environ
from pathlib import Path
from subprocess import CalledProcessError
from subprocess import CompletedProcess
from subprocess import run
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from automation import pull_request
from automation.pull_request import check_hotfix_eligibility
from automation.pull_request import check_integration_pull_request
from automation.pull_request import check_nomination_eligibility
from automation.pull_request import ensure_pull_request
from automation.pull_request import fetch_proposed_merge
from automation.pull_request import get_approved_pull_request
from automation.pull_request import integrate_production
from automation.pull_request import merge_pull_request
from automation.pull_request import nominate_candidate
from automation.pull_request import prepare_candidate
from automation.pull_request import push_branch
from automation.pull_request import report_release_eligibility
from automation.pull_request import submit_release_pull_requests
from automation.pull_request import validate_candidate_metadata
from automation.pull_request import verify_transition
from automation.release import next_version


class PullRequestTests(TestCase):
    """
    Verify branch updates and PR creation with a fake GitHub CLI.
    """

    def setUp(self) -> None:
        self.enterContext(
            patch.dict(environ, {'GH_REPO': 'test/repo', 'GITHUB_ACTIONS': 'false'})
        )
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.remote = self.root / 'remote'
        self.source_root = Path(__file__).resolve().parents[2]
        self.gh = self.root / 'gh'
        self.gh.write_text(
            '#!/bin/sh\n'
            'echo "$2" >> "$GH_LOG"\n'
            'if [ "$2" = create ]; then printf "%s\\n" "${10}" > "$GH_LOG.title"; fi\n'
            'if [ "$2" = list ]; then printf "%s" "${OPEN_PR:-[]}"; fi\n',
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
        self.metadata.write_text(
            '[project]\nversion = "1.0.0"\n[project.urls]\n'
            'Repository = "https://example.com"\n'
        )
        self.changelog = self.repo / 'CHANGELOG.markdown'
        self.changelog.write_text('# Changelog\n')
        self.ci_changelog = self.repo / '.github/workflows/CHANGELOG.markdown'
        self.ci_changelog.parent.mkdir(parents=True)
        self.ci_changelog.write_text('# Changelog\n')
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
        existing_pr: str = '',
        *,
        operation: str = 'submit-data-refresh',
        actions: bool = False,
    ) -> int:
        """
        Run the publisher and return its exit status.
        """
        result = run(
            (
                sys.executable,
                '-B',
                '-m',
                'automation.pull_request',
                operation,
            ),
            cwd=self.repo,
            env={
                **environ,
                'PYTHONPATH': str(self.source_root),
                'PATH': f'{self.root}:{environ["PATH"]}',
                'BASE_BRANCH': 'main',
                'GH_REPO': 'test/repo',
                'GITHUB_ACTIONS': str(actions).lower(),
                'GH_LOG': str(self.log),
                'OPEN_PR': existing_pr,
            },
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode:
            self.last_error = result.stderr
        return result.returncode

    def test_pull_request_command_dispatch(self) -> None:
        """
        Dispatch renamed submission, eligibility, reconciliation and merge commands.
        """
        event = self.root / 'event.json'
        event.write_text('{}')
        for operation, function, expected in (
            (
                'submit-data-refresh',
                'submit_prepared_changes',
                (pull_request.PullRequestCommand.SUBMIT_DATA_REFRESH,),
            ),
            (
                'submit-candidate',
                'submit_prepared_changes',
                (pull_request.PullRequestCommand.SUBMIT_CANDIDATE,),
            ),
            ('check-release-eligibility', 'report_release_eligibility', ()),
            ('submit-release-prs', 'submit_release_pull_requests', ()),
            ('prepare-merge', 'prepare_merge', ({},)),
            ('merge-pull-request', 'merge_pull_request', ({},)),
        ):
            with (
                self.subTest(operation=operation),
                patch('sys.argv', ['pull_request.py', operation]),
                patch.dict(
                    environ,
                    {
                        'GH_REPO': 'test/repo',
                        'GITHUB_EVENT_PATH': str(event),
                        'GITHUB_OUTPUT': str(self.root / 'output'),
                        'TESTED_BASE': 'base',
                        'TESTED_HEAD': 'head',
                        'TESTED_MERGE': 'merge',
                    },
                ),
                patch(f'automation.pull_request.{function}') as command,
            ):
                pull_request.main()
                command.assert_called_once_with(*expected)
                if function == 'submit_prepared_changes':
                    self.assertIsInstance(
                        command.call_args.args[0], pull_request.PullRequestCommand
                    )

    def test_ci_automation_commit_identity(self) -> None:
        """
        Attribute generated commits to the authenticated account and recover them.
        """
        owner = {'login': 'token-owner', 'id': 84}
        email = '84+token-owner@users.noreply.github.com'
        with (
            chdir(self.repo),
            patch.dict(environ, {'GITHUB_ACTIONS': 'true'}),
            patch('automation.pull_request.github_api', return_value=owner) as api,
        ):
            parent = self.git('rev-parse', 'HEAD')
            self.metadata.write_text(self.metadata.read_text() + '# prepared\n')
            self.git('add', 'pyproject.toml')
            pull_request.commit_automation_changes(
                'chore(release): prepare release candidate, v1.0.0'
            )
            self.assertEqual(
                self.git('show', '-s', '--format=%an%n%ae%n%cn%n%ce'),
                f'token-owner\n{email}\ntoken-owner\n{email}',
            )
            self.assertTrue(pull_request.is_generated_preparation('HEAD', parent))
            self.git('checkout', '--detach', parent)
            self.git('merge', '--no-ff', '--no-commit', '@{-1}')
            pull_request.commit_automation_changes(
                'chore(release): synchronize release candidate, v1.0.0'
            )
            self.assertTrue(pull_request.is_generated_integration('HEAD'))
            self.assertEqual(
                self.git('show', '-s', '--format=%ae%n%ce'), f'{email}\n{email}'
            )
            self.assertTrue(all(call.args == ('user',) for call in api.call_args_list))

    def test_local_automation_commit_identity(self) -> None:
        """
        Use and recognize the configured Git identity for local release commits.
        """
        with (
            chdir(self.repo),
            patch('automation.pull_request.github_api') as api,
        ):
            parent = self.git('rev-parse', 'HEAD')
            self.metadata.write_text(self.metadata.read_text() + '# prepared\n')
            self.git('add', 'pyproject.toml')
            pull_request.commit_automation_changes(
                'chore(release): prepare release candidate, v1.0.0'
            )
            self.assertEqual(
                self.git('show', '-s', '--format=%an%n%ae%n%cn%n%ce'),
                'Test\ntest@example.com\nTest\ntest@example.com',
            )
            self.assertTrue(pull_request.is_generated_preparation('HEAD', parent))
            for subject in (
                'chore(release): prepare release candidate',
                'chore(release): prepare release candidate, v9.9.9',
            ):
                with self.subTest(subject=subject):
                    self.git('commit', '--amend', '-m', subject)
                    self.assertFalse(
                        pull_request.is_generated_preparation('HEAD', parent)
                    )
            self.git('checkout', '--detach', parent)
            self.git('merge', '--no-ff', '--no-commit', '@{-1}')
            pull_request.commit_automation_changes(
                'chore(release): reconcile release candidate, v1.0.0'
            )
            self.assertTrue(pull_request.is_generated_integration('HEAD'))
            self.assertEqual(
                self.git('show', '-s', '--format=%ae%n%ce'),
                'test@example.com\ntest@example.com',
            )
            self.git(
                'commit',
                '--amend',
                '-m',
                'chore(release): reconcile release candidate, v9.9.9',
            )
            self.assertFalse(pull_request.is_generated_integration('HEAD'))
            api.assert_not_called()

    def test_ci_refresh_commit_identity(self) -> None:
        """
        Attribute reference-data updates to the authenticated account.
        """
        self.snapshot.write_text('updated\n')
        with (
            chdir(self.repo),
            patch.dict(environ, {'GITHUB_ACTIONS': 'true', 'BASE_BRANCH': 'main'}),
            patch(
                'automation.pull_request.github_api',
                return_value={'login': 'token-owner', 'id': 84},
            ),
            patch('automation.pull_request.find_open_pull_requests', return_value=None),
            patch('automation.pull_request.create_pull_request'),
        ):
            pull_request.submit_prepared_changes(
                pull_request.PullRequestCommand.SUBMIT_DATA_REFRESH
            )
        email = '84+token-owner@users.noreply.github.com'
        self.assertEqual(
            self.git('show', '-s', '--format=%ae%n%ce'), f'{email}\n{email}'
        )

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
        branch = 'fix/data/refresh'
        self.git('tag', 'v1.0.0')
        self.snapshot.write_text('first update\n', encoding='utf-8')
        self.license_table.write_text('new metadata\n', encoding='utf-8')
        (self.repo / 'unrelated').write_text('unrelated edit\n', encoding='utf-8')
        self.assertEqual(self.publish(), 0)
        self.assertEqual(
            Path(f'{self.log}.title').read_text().strip(),
            'fix(data): refresh reference data',
        )
        first_tip = self.git('rev-parse', f'origin/{branch}')
        self.assertEqual(
            self.git('show', '-s', '--format=%s', first_tip),
            'fix(data): refresh reference data',
        )
        with chdir(self.repo):
            self.assertEqual(next_version(ref=first_tip), '1.0.1')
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
        self.assertEqual(self.publish('[{"number":1,"title":"old"}]'), 0)
        self.assertEqual(self.git('rev-parse', f'origin/{branch}'), first_tip)

        self.snapshot.write_text('second update\n', encoding='utf-8')
        self.assertEqual(self.publish('[{"number":1,"title":"old"}]'), 0)
        self.assertNotEqual(self.git('rev-parse', f'origin/{branch}'), first_tip)

        self.git('reset', '--hard', 'main')
        self.snapshot.write_text('third update\n', encoding='utf-8')
        self.assertEqual(self.publish(), 0)
        self.assertEqual(self.log.read_text(encoding='utf-8').count('create\n'), 2)

    def test_refresh_recovers_failed_creation(self) -> None:
        """
        Retry from both the pushed checkout and the original base.
        """
        self.snapshot.write_text('pending update')
        original = self.gh.read_text()
        self.gh.write_text(original + 'if [ "$2" = create ]; then exit 1; fi\n')
        self.assertNotEqual(self.publish(), 0)
        tip = self.git('rev-parse', 'origin/fix/data/refresh')
        self.gh.write_text(original)
        self.assertEqual(self.publish(), 0)
        self.git('checkout', '--detach', 'main')
        self.assertEqual(self.publish(), 0)
        self.assertEqual(self.git('rev-parse', 'origin/fix/data/refresh'), tip)
        self.git('push', 'origin', f'{tip}:main')
        creates = self.log.read_text().count('create\n')
        self.assertEqual(self.publish(), 0)
        self.assertEqual(self.log.read_text().count('create\n'), creates)

    def test_publish_updates_licensing_metadata_only(self) -> None:
        """
        Publish date changes even when the snapshots are identical.
        """
        self.license_table.write_text('updated dates\n', encoding='utf-8')
        self.assertEqual(self.publish(), 0)
        branch = 'origin/fix/data/refresh'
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

    def test_candidate_preparation_and_submission(self) -> None:
        """
        Publish and recover precisely the commit validated in isolation.
        """
        self.git('tag', 'v1.0.0')
        self.git(
            'push',
            'origin',
            'HEAD:refs/heads/release/stable',
            'HEAD:refs/heads/release/candidate',
        )
        self.git('commit', '--allow-empty', '-m', 'fix: bug')
        head = self.git('rev-parse', 'HEAD')
        original = self.metadata.read_text()
        with (
            chdir(self.repo),
            patch.dict(
                environ, {'GH_REPO': 'test/repo', 'HOTFIX_BRANCH': ''}, clear=True
            ),
            patch('automation.pull_request.find_open_pull_requests', return_value=''),
            patch('automation.pull_request.validate_distributions') as validate,
            patch(
                'automation.pull_request.ensure_pull_request',
                side_effect=(CalledProcessError(1, 'gh'), None, None),
            ) as create,
        ):
            prepare_candidate('patch')
            commit = validate.call_args.args[1]
            self.assertEqual(
                self.git('show', '-s', '--format=%s', commit),
                'chore(release): prepare release candidate, v1.0.1',
            )
            self.assertEqual(self.git('rev-parse', 'HEAD'), head)
            self.assertEqual(self.metadata.read_text(), original)
            self.assertEqual(self.git('diff', '--cached'), '')
            self.metadata.write_text(original + '# edited\n')
            with self.assertRaisesRegex(ValueError, 'Working tree changed'):
                nominate_candidate()
            self.metadata.write_text(original)
            with self.assertRaises(CalledProcessError):
                nominate_candidate()
            with patch.dict(environ, {'EXPECTED_TARGET': commit}):
                nominate_candidate()
            validate.assert_called_once()
            self.assertEqual(create.call_count, 2)
            # A fresh runner has no local evidence and validates the frozen SHA.
            pull_request.PREPARATION_RECORD_PATH.unlink()
            nominate_candidate()
            self.assertEqual(validate.call_count, 2)
            validate.assert_called_with('1.0.1', commit)
            self.assertEqual(create.call_count, 3)
            self.assertEqual(
                create.call_args.args[2],
                'chore(release): nominate release candidate, v1.0.1',
            )
            refs = self.git('ls-remote', '--heads', 'origin').splitlines()
            self.assertEqual(
                {line.split()[1] for line in refs},
                {
                    'refs/heads/main',
                    'refs/heads/release/stable',
                    'refs/heads/release/candidate',
                    'refs/heads/release/prepare',
                },
            )
            self.assertEqual(
                self.git('ls-remote', 'origin', 'refs/heads/release/prepare').split()[
                    0
                ],
                commit,
            )

    def test_failed_validation_cannot_submit_and_legacy_recovery(self) -> None:
        """
        Require successful validation before publishing a legacy nomination.
        """
        self.git('tag', 'v1.0.0')
        self.git(
            'push',
            'origin',
            'HEAD:refs/heads/release/stable',
            'HEAD:refs/heads/release/candidate',
        )
        self.metadata.write_text(self.metadata.read_text().replace('1.0.0', '1.0.1'))
        self.changelog.write_text('## [1.0.1]\n\n- Legacy notes.\n')
        self.ci_changelog.write_text(self.changelog.read_text())
        self.git(
            'add',
            'pyproject.toml',
            'CHANGELOG.markdown',
            '.github/workflows/CHANGELOG.markdown',
        )
        self.git('commit', '-m', 'Legacy candidate')
        commit = self.git('rev-parse', 'HEAD')
        self.git('push', 'origin', 'HEAD:refs/heads/release/prepare')
        with (
            chdir(self.repo),
            patch.dict(
                environ, {'GH_REPO': 'test/repo', 'HOTFIX_BRANCH': ''}, clear=True
            ),
            patch('automation.pull_request.find_open_pull_requests', return_value=''),
            patch(
                'automation.pull_request.validate_distributions',
                side_effect=(
                    ValueError('build failed'),
                    ValueError('build failed'),
                    None,
                ),
            ) as validate,
            patch('automation.pull_request.ensure_pull_request') as create,
        ):
            with self.assertRaisesRegex(ValueError, 'build failed'):
                prepare_candidate('patch')
            with self.assertRaisesRegex(ValueError, 'build failed'):
                nominate_candidate()
            create.assert_not_called()
            prepare_candidate('patch')
            nominate_candidate()
            self.assertEqual(validate.call_count, 3)
            create.assert_called_once()
            self.assertEqual(
                self.git('ls-remote', 'origin', 'refs/heads/release/prepare').split()[
                    0
                ],
                commit,
            )

    def test_hotfix_rejects_changed_head_and_recovers(self) -> None:
        """
        Submit an exact hotfix commit and rebuild it during fresh recovery.
        """
        branch = 'release/hotfix/example'
        self.git('tag', 'v1.0.0')
        self.git('push', 'origin', 'HEAD:refs/heads/release/stable')
        self.git('commit', '--allow-empty', '-m', 'fix: bug')
        head = self.git('rev-parse', 'HEAD')
        with (
            chdir(self.repo),
            patch.dict(
                environ, {'GH_REPO': 'test/repo', 'HOTFIX_BRANCH': branch}, clear=True
            ),
            patch('automation.pull_request.validate_distributions') as validate,
            patch('automation.pull_request.ensure_pull_request') as create,
        ):
            prepare_candidate('patch')
            self.git('commit', '--allow-empty', '-m', 'fix: another bug')
            with self.assertRaisesRegex(ValueError, 'Missing or stale preparation'):
                pull_request.escalate_hotfix(branch)
            create.assert_not_called()
            self.git('checkout', '--detach', head)
            pull_request.escalate_hotfix(branch)
            commit = validate.call_args.args[1]
            self.assertEqual(
                self.git('show', '-s', '--format=%s', commit),
                'chore(release): prepare release candidate, v1.0.1',
            )
            self.assertEqual(
                self.git('ls-remote', 'origin', f'refs/heads/{branch}').split()[0],
                commit,
            )
            pull_request.PREPARATION_RECORD_PATH.unlink()
            self.assertEqual(
                pull_request.check_release_eligibility(branch).status,
                pull_request.ReleaseEligibilityStatus.RECOVER,
            )
            pull_request.escalate_hotfix(branch)
            self.git('checkout', '--detach', commit)
            pull_request.escalate_hotfix(branch)
            self.assertEqual(validate.call_count, 3)
            validate.assert_called_with('1.0.1', commit)
            self.assertEqual(
                create.call_args.args[2],
                'chore(release): escalate release candidate, v1.0.1',
            )

    def test_candidate_push_failure_and_stale_target(self) -> None:
        """
        Reject a stale target and keep it unchanged on push failure.
        """
        self.git('tag', 'v1.0.0')
        self.git(
            'push',
            'origin',
            'HEAD:refs/heads/release/stable',
            'HEAD:refs/heads/release/candidate',
        )
        self.git('commit', '--allow-empty', '-m', 'fix: bug')
        target = 'refs/heads/release/prepare'
        with (
            chdir(self.repo),
            patch.dict(
                environ, {'GH_REPO': 'test/repo', 'HOTFIX_BRANCH': ''}, clear=True
            ),
            patch('automation.pull_request.find_open_pull_requests', return_value=''),
            patch('automation.pull_request.validate_distributions'),
            patch('automation.pull_request.ensure_pull_request') as create,
        ):
            prepare_candidate('patch')
            hook = self.remote / 'hooks/update'
            hook.write_text(f'#!/bin/sh\nif [ "$1" = "{target}" ]; then exit 1; fi\n')
            hook.chmod(0o755)
            with self.assertRaises(CalledProcessError):
                nominate_candidate()
            self.assertEqual(self.git('ls-remote', 'origin', target), '')
            hook.unlink()
            self.git('push', 'origin', f'HEAD:{target}')
            with self.assertRaisesRegex(ValueError, 'Missing or stale preparation'):
                nominate_candidate()
            self.assertEqual(
                self.git('ls-remote', 'origin', target).split()[0],
                self.git('rev-parse', 'HEAD'),
            )
            create.assert_not_called()

    def test_recovery_rejects_remote_changes_during_validation(self) -> None:
        """
        Recheck the frozen target after rebuilding it on a fresh runner.
        """
        self.git('tag', 'v1.0.0')
        self.git(
            'push',
            'origin',
            'HEAD:refs/heads/release/stable',
            'HEAD:refs/heads/release/candidate',
        )
        self.metadata.write_text(self.metadata.read_text().replace('1.0.0', '1.0.1'))
        self.changelog.write_text('## [1.0.1]\n\n- Prepared notes.\n')
        self.ci_changelog.write_text(self.changelog.read_text())
        self.git(
            'add',
            'pyproject.toml',
            'CHANGELOG.markdown',
            '.github/workflows/CHANGELOG.markdown',
        )
        self.git('commit', '-m', 'Prepared candidate')
        self.git('push', 'origin', 'HEAD:refs/heads/release/prepare')
        frozen = self.git('rev-parse', 'HEAD')
        self.git('commit', '--allow-empty', '-m', 'Changed remote candidate')
        updated = self.git('rev-parse', 'HEAD')

        def change_target(value: str, commit: str) -> None:
            self.assertEqual(value, '1.0.1')
            self.assertEqual(commit, frozen)
            self.git('push', 'origin', 'HEAD:refs/heads/release/prepare')

        with (
            chdir(self.repo),
            patch.dict(
                environ, {'GH_REPO': 'test/repo', 'HOTFIX_BRANCH': ''}, clear=True
            ),
            patch('automation.pull_request.find_open_pull_requests', return_value=''),
            patch(
                'automation.pull_request.validate_distributions',
                side_effect=change_target,
            ),
            patch('automation.pull_request.ensure_pull_request') as create,
        ):
            with self.assertRaisesRegex(ValueError, 'Release revisions changed'):
                nominate_candidate()
            create.assert_not_called()
            self.assertEqual(
                self.git('ls-remote', 'origin', 'refs/heads/release/prepare').split()[
                    0
                ],
                updated,
            )

    def test_noop_candidate_preparation(self) -> None:
        """
        Skip publishing when the source version already equals production.
        """
        self.git('tag', 'v1.0.0')
        self.git(
            'push',
            'origin',
            'HEAD:refs/heads/release/stable',
            'HEAD:refs/heads/release/candidate',
        )
        with (
            chdir(self.repo),
            patch.dict(
                environ, {'GH_REPO': 'test/repo', 'HOTFIX_BRANCH': ''}, clear=True
            ),
            patch('automation.pull_request.find_open_pull_requests', return_value=''),
            patch('automation.pull_request.validate_distributions') as validate,
            patch('automation.pull_request.ensure_pull_request') as create,
        ):
            prepare_candidate('auto')
            nominate_candidate()
            validate.assert_not_called()
            create.assert_not_called()

    def test_reconciliation_preserves_development_notes(self) -> None:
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
        self.metadata.write_text(
            '[project]\nversion = "1.1.0"\n[project.urls]\n'
            'Repository = "https://example.com"\n'
        )
        self.changelog.write_text(
            '# Changelog\n\n## [Unreleased]\n\n'
            '## [1.1.0] - 2026-12-19\n\n- nominated\n\n'
            '[Unreleased]: https://example.com/compare/v1.1.0...HEAD\n'
            '[1.1.0]: https://example.com/releases/v1.1.0\n'
        )
        self.ci_changelog.write_text(self.changelog.read_text())
        self.git(
            'add',
            'pyproject.toml',
            'CHANGELOG.markdown',
            '.github/workflows/CHANGELOG.markdown',
        )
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
                'import sys; '
                'from automation.release import reconcile_release_metadata; '
                'reconcile_release_metadata(sys.argv[1], sys.argv[2], False)',
                production,
                target,
            ),
            cwd=self.repo,
            env={
                **environ,
                'PYTHONPATH': str(self.source_root),
            },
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

    def test_reconciliation_rejects_local_changes(self) -> None:
        """
        Preserve staged, unstaged, and untracked changes before reconciliation.
        """
        head = self.git('rev-parse', 'HEAD')
        tracked = self.repo / 'unrelated'
        new = self.repo / 'new-notes.markdown'
        for change in ('staged', 'unstaged', 'untracked'):
            with self.subTest(change=change):
                if change == 'untracked':
                    path = new
                else:
                    path = tracked
                path.write_text(f'{change} local work\n')
                if change == 'staged':
                    self.git('add', 'unrelated')
                status = self.git('status', '--porcelain=v1')
                staged = self.git('diff', '--cached')
                with (
                    chdir(self.repo),
                    patch('automation.pull_request.remote_branch_tip') as remote,
                ):
                    with self.assertRaisesRegex(ValueError, 'git stash -u'):
                        submit_release_pull_requests()
                    with self.assertRaisesRegex(ValueError, 'git stash -u'):
                        integrate_production('production', 'target', 'main')
                    remote.assert_not_called()
                self.assertEqual(self.git('rev-parse', 'HEAD'), head)
                self.assertEqual(self.git('status', '--porcelain=v1'), status)
                self.assertEqual(self.git('diff', '--cached'), staged)
                self.assertEqual(path.read_text(), f'{change} local work\n')
                if change == 'untracked':
                    new.unlink()
                else:
                    self.git('restore', '--staged', '--worktree', 'unrelated')

    def test_integration_rechecks_local_changes_before_checkout(self) -> None:
        """
        Detect edits made while remote integration revisions are checked.
        """
        head = self.git('rev-parse', 'HEAD')
        tracked = self.repo / 'unrelated'

        def observe_remote(branch: str) -> str:
            tracked.write_text('new local work')
            return ''

        with (
            chdir(self.repo),
            patch(
                'automation.pull_request.check_integration_pull_request',
                return_value=False,
            ),
            patch(
                'automation.pull_request.remote_branch_tip', side_effect=observe_remote
            ),
            self.assertRaisesRegex(ValueError, 'git stash -u'),
        ):
            integrate_production('production', 'target', 'main')
        self.assertEqual(self.git('rev-parse', 'HEAD'), head)
        self.assertEqual(tracked.read_text(), 'new local work')
        self.assertEqual(self.git('diff', '--cached'), '')

    def test_reconciliation_allows_ignored_files(self) -> None:
        """
        Allow ignored development files in an otherwise clean checkout.
        """
        (self.repo / '.gitignore').write_text('var/\n')
        self.git('add', '.gitignore')
        self.git('commit', '-m', 'Ignore development artifacts')
        (self.repo / 'var').mkdir()
        (self.repo / 'var' / 'artifact').write_text('ignored development data')
        with (
            chdir(self.repo),
            patch(
                'automation.pull_request.remote_branch_tip', return_value=''
            ) as remote,
        ):
            submit_release_pull_requests()
            remote.assert_called()
        self.assertEqual(self.git('status', '--porcelain=v1'), '')

    def test_reuses_integration_pr_and_preserves_manual_edits(self) -> None:
        """
        Refresh the same reconciliation PR as production and development advance.
        """
        base = self.git('rev-parse', 'HEAD')
        self.metadata.write_text(
            '[project]\nversion = "1.1.0"\n[project.urls]\n'
            'Repository = "https://example.com"\n'
        )
        self.changelog.write_text(
            '# Changelog\n\n## [Unreleased]\n\n'
            '## [1.1.0] - 2026-12-20\n\n- Published.\n'
        )
        self.ci_changelog.write_text(self.changelog.read_text())
        self.git(
            'add',
            'pyproject.toml',
            'CHANGELOG.markdown',
            '.github/workflows/CHANGELOG.markdown',
        )
        self.git('commit', '-m', 'Production release')
        production = self.git('rev-parse', 'HEAD')
        self.git('push', 'origin', 'HEAD:refs/heads/release/stable')
        name = 'release/reconcile/current'
        opened = []

        def create(head: str, branch: str, title: str, body: str) -> None:
            opened.append({'number': 1, 'head': {'ref': head}, 'title': title})

        with (
            chdir(self.repo),
            patch.dict(environ, {'GITHUB_ACTIONS': 'false'}),
            patch(
                'automation.pull_request.find_integration_pull_requests',
                side_effect=lambda branch: opened,
            ),
            patch(
                'automation.pull_request.create_pull_request', side_effect=create
            ) as pr,
            patch('automation.pull_request.update_pull_request_title'),
        ):
            integrate_production(production, base, 'main')
            self.assertEqual(
                pr.call_args.args[2],
                'chore(release): reconcile release candidate, v1.1.0',
            )
            self.assertEqual(pr.call_args.args[3], 'Reconcile release candidate')
            first = self.git('rev-parse', f'origin/{name}')
            self.assertEqual(
                self.git('show', '-s', '--format=%s', first),
                'chore(release): reconcile release candidate, v1.1.0',
            )
            integrate_production(production, base, 'main')
            self.assertEqual(self.git('rev-parse', f'origin/{name}'), first)
            self.git('checkout', '--detach', base)
            (self.repo / 'unrelated').write_text('new development')
            self.git('add', 'unrelated')
            self.git('commit', '-m', 'Development')
            target = self.git('rev-parse', 'HEAD')
            self.git('push', 'origin', 'HEAD:main')
            integrate_production(production, target, 'main')
            refreshed = self.git('rev-parse', f'origin/{name}')
            self.assertNotEqual(first, refreshed)
            self.assertEqual(
                self.git('show', '-s', '--format=%P', refreshed),
                f'{target} {production}',
            )
            pr.assert_called_once()
            self.git('checkout', '--detach', production)
            self.metadata.write_text(
                '[project]\nversion = "1.1.1"\n[project.urls]\n'
                'Repository = "https://example.com"\n'
            )
            self.git('add', 'pyproject.toml')
            self.git('commit', '-m', 'New production')
            production = self.git('rev-parse', 'HEAD')
            self.git('push', 'origin', 'HEAD:refs/heads/release/stable')
            integrate_production(production, target, 'main')
            updated = self.git('rev-parse', f'origin/{name}')
            self.assertNotEqual(updated, refreshed)
            self.assertEqual(
                self.git('show', '-s', '--format=%s', updated),
                'chore(release): reconcile release candidate, v1.1.1',
            )
            self.assertEqual(
                self.git('show', '-s', '--format=%P', updated), f'{target} {production}'
            )
            pr.assert_called_once()
            self.git('checkout', '--detach', updated)
            self.git('commit', '--allow-empty', '-m', 'Manual resolution')
            manual = self.git('rev-parse', 'HEAD')
            self.git('push', 'origin', f'HEAD:{name}')
            self.git('checkout', '--detach', target)
            self.git('commit', '--allow-empty', '-m', 'More development')
            target = self.git('rev-parse', 'HEAD')
            self.git('push', 'origin', 'HEAD:main')
            with self.assertRaisesRegex(ValueError, 'Preserving manual changes'):
                integrate_production(production, target, 'main')
            self.assertEqual(self.git('rev-parse', f'origin/{name}'), manual)
            pr.assert_called_once()

    def test_overlapping_reconciliation_rejects_stale_lease(self) -> None:
        """
        Preserve the winning integration branch and create only one PR.
        """
        self.git('push', 'origin', 'HEAD:refs/heads/release/candidate')
        self.metadata.write_text(
            '[project]\nversion = "1.1.0"\n[project.urls]\n'
            'Repository = "https://example.com"\n'
        )
        self.changelog.write_text(
            '# Changelog\n\n## [Unreleased]\n\n'
            '## [1.1.0] - 2026-12-20\n\n- Published.\n'
        )
        self.ci_changelog.write_text(self.changelog.read_text())
        self.git(
            'add',
            'pyproject.toml',
            'CHANGELOG.markdown',
            '.github/workflows/CHANGELOG.markdown',
        )
        self.git('commit', '-m', 'Production release')
        self.git('push', 'origin', 'HEAD:refs/heads/release/stable')
        winner = self.root / 'winner'
        self.git('clone', '-b', 'main', str(self.remote), str(winner))
        self.git('-C', str(winner), 'config', 'user.name', 'Test')
        self.git('-C', str(winner), 'config', 'user.email', 'test@example.com')
        opened = []
        winning_revision = ''

        def create(head: str, branch: str, title: str, body: str) -> None:
            opened.append({'number': 1, 'head': {'ref': head}, 'title': title})

        def overlap(name: str, previous: str) -> None:
            nonlocal winning_revision
            with (
                chdir(winner),
                patch('automation.pull_request.push_branch', push_branch),
                patch.dict(environ, {'GIT_COMMITTER_DATE': '2026-01-01T00:00:00Z'}),
            ):
                submit_release_pull_requests()
                winning_revision = pull_request.remote_branch_tip(name)
            self.assertNotEqual(self.git('rev-parse', 'HEAD'), winning_revision)
            push_branch(name, previous)

        with (
            chdir(self.repo),
            patch.dict(environ, {'GITHUB_ACTIONS': 'false'}),
            patch('automation.pull_request.is_release_published', return_value=True),
            patch(
                'automation.pull_request.find_integration_pull_requests',
                return_value=opened,
            ),
            patch(
                'automation.pull_request.create_pull_request', side_effect=create
            ) as pr,
            patch('automation.pull_request.push_branch', side_effect=overlap),
        ):
            with self.assertRaises(CalledProcessError):
                submit_release_pull_requests()
            self.assertTrue(winning_revision)
            self.assertEqual(
                pull_request.remote_branch_tip('release/reconcile/current'),
                winning_revision,
            )
            pr.assert_called_once()

    def test_existing_legacy_integration_prevents_duplicate(self) -> None:
        """
        Preserve preexisting integration PRs targeting the same destination.
        """
        with (
            patch(
                'automation.pull_request.find_integration_pull_requests',
                return_value=[
                    {'number': 4, 'head': {'ref': 'release/reconcile/older'}}
                ],
            ),
            self.assertRaisesRegex(
                ValueError, 'Finish or close existing integration PRs'
            ),
        ):
            check_integration_pull_request('main', 'release/reconcile/current')

    def test_release_transitions(self) -> None:
        from automation.release import ReleaseTransition
        from automation.release import classify_transition

        for head, base, expected in (
            ('release/prepare', 'release/candidate', 'nominate release candidate'),
            ('release/candidate', 'release/stable', 'promote release candidate'),
            ('release/hotfix/urgent', 'release/stable', 'escalate release candidate'),
            ('release/stable', 'main', 'reconcile release candidate'),
            ('release/stable', 'release/candidate', 'synchronize release candidate'),
            (
                'release/sync/example',
                'release/candidate',
                'synchronize release candidate',
            ),
            ('release/reconcile/example', 'main', 'reconcile release candidate'),
            ('release/backport/current', 'main', None),
            ('release/backport/example', 'main', None),
            ('release/sync/example', 'main', None),
            ('release/reconcile/example', 'release/candidate', None),
            ('feature', 'release/stable', None),
            ('feature/example', 'main', 'development'),
            ('release/prepare', 'main', None),
            ('feature/example', 'release/candidate', None),
        ):
            with self.subTest(head=head, base=base):
                kind = classify_transition(
                    {'head': {'ref': head}, 'base': {'ref': base}}
                )
                self.assertEqual(kind, expected)
                if expected is not None:
                    self.assertIsInstance(kind, ReleaseTransition)

    def test_publish_rejects_existing_staged_changes(self) -> None:
        """
        Preserve unrelated staged work for both publishers.
        """
        (self.repo / 'unrelated').write_text('staged change')
        self.git('add', 'unrelated')
        for operation in ('submit-data-refresh', 'submit-candidate'):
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

    def setUp(self) -> None:
        self.enterContext(
            patch.dict(environ, {'GH_REPO': 'test/repo', 'GITHUB_ACTIONS': 'false'})
        )

    def test_required_configuration(self) -> None:
        """
        Reject missing and blank configuration before performing operations.
        """
        for value in (None, '', '  '):
            with self.subTest(value=value), patch.dict(environ, {}, clear=True):
                if value is not None:
                    environ['GH_REPO'] = value
                with (
                    patch('automation.pull_request.git') as git,
                    patch('automation.pull_request.PREPARATION_RECORD_PATH') as record,
                    self.assertRaisesRegex(ValueError, 'GH_REPO'),
                ):
                    prepare_candidate('auto')
                git.assert_not_called()
                record.unlink.assert_not_called()

    def test_command_configuration(self) -> None:
        """
        Validate each required variable before Git, API or event-file access.
        """
        for command, required in (
            ('submit-data-refresh', ('GH_REPO', 'BASE_BRANCH')),
            ('submit-candidate', ('GH_REPO',)),
            ('submit-release-prs', ('GH_REPO',)),
            ('check-release-eligibility', ('GH_REPO',)),
            ('prepare-merge', ('GH_REPO', 'GITHUB_EVENT_PATH', 'GITHUB_OUTPUT')),
            (
                'merge-pull-request',
                (
                    'GH_REPO',
                    'GITHUB_EVENT_PATH',
                    'TESTED_BASE',
                    'TESTED_HEAD',
                    'TESTED_MERGE',
                ),
            ),
        ):
            for name in required:
                for value in (None, '', '  '):
                    variables = {key: 'configured' for key in required if key != name}
                    if value is not None:
                        variables[name] = value
                    with (
                        self.subTest(command=command, name=name, value=value),
                        patch.dict(environ, variables, clear=True),
                        patch('sys.argv', ['pull_request.py', command]),
                        patch('automation.pull_request.git') as git,
                        patch('automation.pull_request.git_succeeds') as git_succeeds,
                        patch('automation.pull_request.github_api') as api,
                        patch('automation.pull_request.Path') as path,
                        self.assertRaisesRegex(SystemExit, name),
                    ):
                        pull_request.main()
                    git.assert_not_called()
                    git_succeeds.assert_not_called()
                    api.assert_not_called()
                    path.assert_not_called()

    def test_local_preflight_without_output(self) -> None:
        """
        Report locally without requiring a workflow output file.
        """
        with (
            patch.dict(environ, {'GH_REPO': 'test/repo'}, clear=True),
            patch(
                'automation.pull_request.check_release_eligibility',
                return_value=pull_request.SubmissionEligibility(
                    pull_request.ReleaseEligibilityStatus.READY,
                    pull_request.SubmissionContext(
                        'head', 'production', 'base', 'target', 'branch'
                    ),
                ),
            ),
            patch('builtins.print') as report,
            patch('automation.pull_request.Path') as path,
        ):
            report_release_eligibility()
        report.assert_called_once()
        self.assertIn('status=ready', report.call_args.args[0])
        path.assert_not_called()

    def test_missing_ci_output(self) -> None:
        """
        Require workflow output before contacting GitHub.
        """
        with (
            patch.dict(
                environ, {'GH_REPO': 'test/repo', 'GITHUB_ACTIONS': 'true'}, clear=True
            ),
            patch('automation.pull_request.check_release_eligibility') as check,
            self.assertRaisesRegex(ValueError, 'GITHUB_OUTPUT'),
        ):
            report_release_eligibility()
        check.assert_not_called()

    def test_empty_api_results_and_failures(self) -> None:
        """
        Distinguish a successful empty list from a failed request.
        """
        with patch(
            'automation.pull_request.subprocess.check_output', return_value='[]'
        ):
            self.assertIsNone(pull_request.find_open_pull_requests('head', 'base'))
            self.assertEqual(pull_request.find_integration_pull_requests('main'), [])
        with patch(
            'automation.pull_request.subprocess.check_output',
            side_effect=CalledProcessError(1, 'gh'),
        ):
            for operation, args in (
                (pull_request.find_open_pull_requests, ('head', 'base')),
                (pull_request.find_integration_pull_requests, ('main',)),
                (pull_request.github_api, ('user',)),
            ):
                with self.assertRaises(CalledProcessError):
                    operation(*args)

    def test_nomination_eligibility(self) -> None:
        """
        Skip active candidates, open nominations and pending reconciliation PRs.
        """
        for refs, ancestors, pr, expected in (
            (
                ('production', 'candidate'),
                (False,),
                '',
                pull_request.NominationEligibility(
                    pull_request.ReleaseEligibilityStatus.BLOCKED, ''
                ),
            ),
            (
                ('production', 'candidate', 'prepared'),
                (True,),
                {'number': 1, 'title': 'old'},
                pull_request.NominationEligibility(
                    pull_request.ReleaseEligibilityStatus.BLOCKED, ''
                ),
            ),
            (
                ('production', 'candidate', 'prepared'),
                (True, False),
                '',
                pull_request.NominationEligibility(
                    pull_request.ReleaseEligibilityStatus.RECOVER, 'prepared'
                ),
            ),
            (
                ('production', 'candidate', ''),
                (True, False),
                '',
                pull_request.NominationEligibility(
                    pull_request.ReleaseEligibilityStatus.BLOCKED, ''
                ),
            ),
            (
                ('production', 'candidate', 'previous'),
                (True, True, True),
                '',
                pull_request.NominationEligibility(
                    pull_request.ReleaseEligibilityStatus.READY, 'previous'
                ),
            ),
        ):
            with (
                self.subTest(expected=expected, refs=refs),
                patch('automation.pull_request.diff_is_empty', return_value=True),
                patch('automation.pull_request.remote_branch_tip', side_effect=refs),
                patch('automation.pull_request.git'),
                patch('automation.pull_request.is_ancestor', side_effect=ancestors),
                patch(
                    'automation.pull_request.find_open_pull_requests', return_value=pr
                ),
                patch('automation.pull_request.update_pull_request_title'),
                patch('automation.pull_request.revision_version', return_value='1.0.1'),
                patch('automation.pull_request.ensure_pull_request') as create,
            ):
                result = check_nomination_eligibility()
                self.assertIsInstance(
                    result.status, pull_request.ReleaseEligibilityStatus
                )
                self.assertEqual(result, expected)
                create.assert_not_called()

    def test_hotfix_eligibility_checks_current_production_and_remote_head(self) -> None:
        """
        Reject stale hotfixes independently of regular candidate eligibility.
        """
        for refs, ancestors, expected in (
            (('production',), (False,), None),
            (('production', 'remote'), (True, False), None),
            (
                ('production', 'remote'),
                (True, True),
                pull_request.HotfixEligibility('head', 'production', 'remote'),
            ),
            (
                ('production', ''),
                (True,),
                pull_request.HotfixEligibility('head', 'production', ''),
            ),
        ):
            with (
                self.subTest(refs=refs, ancestors=ancestors),
                patch('automation.pull_request.diff_is_empty', return_value=True),
                patch('automation.pull_request.remote_branch_tip', side_effect=refs),
                patch('automation.pull_request.git', return_value='head'),
                patch('automation.pull_request.is_ancestor', side_effect=ancestors),
                patch(
                    'automation.pull_request.is_generated_preparation',
                    return_value=False,
                ),
                patch(
                    'automation.pull_request.check_nomination_eligibility'
                ) as regular,
            ):
                self.assertEqual(
                    check_hotfix_eligibility('release/hotfix/example'), expected
                )
                regular.assert_not_called()

    def test_release_workflows_share_queued_concurrency(self) -> None:
        """
        Serialize preparation, merge, and reconciliation jobs across workflows.
        """
        workflows = Path(__file__).resolve().parents[3] / '.github/workflows'
        for filename, job in (
            ('version.yml', 'prepare'),
            ('merge.yml', 'merge'),
            ('publish.yml', 'submit-release-prs'),
        ):
            with self.subTest(filename=filename):
                self.assertIn(
                    f'  {job}:\n    concurrency:\n'
                    '      group: release-production\n      queue: max\n',
                    (workflows / filename).read_text(),
                )

    def test_submission_validates_metadata(self) -> None:
        """
        Require an increasing untagged version with unique release notes.
        """
        for value, notes, tag, expected in (
            ('1.0.0', '', '', False),
            ('0.9.0', '', '', None),
            ('invalid', '', '', None),
            ('1.1.0', '## [Unreleased]\n', '', None),
            ('1.1.0', '## [1.1.0]\n## [1.1.0]\n', '', None),
            ('1.1.0', '## [1.1.0]\n', 'tag', None),
            ('1.1.0', '## [1.1.0]\n', '', True),
        ):
            with (
                self.subTest(value=value, notes=notes, tag=tag),
                patch('automation.pull_request.revision_version', return_value='1.0.0'),
                patch(
                    'automation.pull_request.working_tree_version', return_value=value
                ),
                patch('automation.pull_request.CHANGELOG_PATH') as changelog,
                patch('automation.pull_request.CI_CHANGELOG_PATH') as ci_changelog,
                patch('automation.pull_request.git', return_value=tag),
            ):
                changelog.read_text.return_value = notes
                ci_changelog.read_text.return_value = notes
                if expected is None:
                    with self.assertRaises(ValueError):
                        validate_candidate_metadata('production')
                else:
                    self.assertEqual(
                        validate_candidate_metadata('production'), expected
                    )

    def test_production_approval_checks_release_notes(self) -> None:
        """
        Reject production merges with missing release notes.
        """
        for head in ('release/candidate', 'release/hotfix/example'):
            pr = {
                'head': {'ref': head, 'sha': 'head'},
                'base': {'ref': 'release/stable', 'sha': 'production'},
            }
            with (
                self.subTest(head=head),
                patch(
                    'automation.pull_request.remote_branch_tip',
                    return_value='production',
                ),
                patch('automation.pull_request.is_ancestor', return_value=True),
                patch(
                    'automation.pull_request.revision_version',
                    side_effect=('1.0.0', '1.1.0'),
                ),
                patch('automation.pull_request.git', return_value='## [Unreleased]\n'),
                self.assertRaisesRegex(ValueError, 'changelog entry'),
            ):
                verify_transition(pr, 'merge')

    def test_approval_requests_validation_for_pinned_release_head(self) -> None:
        """
        Rebuild release PR heads during approval, including reused test runs.
        """
        for branch, base, expected in (
            ('release/prepare', 'release/candidate', 'true'),
            ('release/hotfix/example', 'release/stable', 'true'),
            ('feature/example', 'main', 'false'),
            ('release/candidate', 'release/stable', 'false'),
        ):
            with (
                self.subTest(branch=branch),
                TemporaryDirectory() as directory,
                patch.dict(
                    environ,
                    {
                        'GH_REPO': 'test/repo',
                        'GITHUB_OUTPUT': str(Path(directory) / 'output'),
                    },
                ),
                patch(
                    'automation.pull_request.get_approved_pull_request',
                    return_value={
                        'number': 1,
                        'head': {'ref': branch, 'sha': 'pinned-head'},
                        'base': {'ref': base, 'sha': 'pinned-base'},
                    },
                ),
                patch(
                    'automation.pull_request.fetch_proposed_merge',
                    return_value='pinned-merge',
                ),
                patch('automation.pull_request.verify_transition'),
                patch('automation.pull_request.diff_is_empty', return_value=False),
            ):
                pull_request.prepare_merge({})
                output = (Path(directory) / 'output').read_text()
                self.assertIn('head=pinned-head\n', output)
                self.assertIn(f'validate_release={expected}\n', output)

    def test_unknown_workflow_conclusion_is_rejected(self) -> None:
        """
        Reject an unrecognized conclusion from a completed test run.
        """
        with (
            patch.dict(environ, {'GH_REPO': 'test/repo', 'GITHUB_OUTPUT': 'unused'}),
            patch(
                'automation.pull_request.get_approved_pull_request',
                return_value={
                    'number': 1,
                    'head': {'sha': 'head'},
                    'base': {'sha': 'base'},
                },
            ),
            patch('automation.pull_request.fetch_proposed_merge', return_value='merge'),
            patch('automation.pull_request.verify_transition'),
            patch('automation.pull_request.diff_is_empty', return_value=True),
            patch(
                'automation.pull_request.github_api',
                return_value={
                    'workflow_runs': [
                        {
                            'display_title': 'Tests merge',
                            'status': 'completed',
                            'conclusion': 'unknown',
                        },
                    ],
                },
            ),
            self.assertRaisesRegex(ValueError, 'tests did not pass'),
        ):
            pull_request.prepare_merge({})

    def test_approval_rejects_head_changed_after_validation(self) -> None:
        """
        Preserve the pinned release head across validation and merge.
        """
        with (
            patch.dict(
                environ,
                {
                    'TESTED_BASE': 'base',
                    'TESTED_HEAD': 'validated-head',
                    'TESTED_MERGE': 'merge',
                },
            ),
            patch(
                'automation.pull_request.get_approved_pull_request',
                return_value={
                    'number': 1,
                    'head': {'ref': 'release/prepare', 'sha': 'changed-head'},
                    'base': {'ref': 'release/candidate', 'sha': 'base'},
                },
            ),
            patch('automation.pull_request.git') as git,
        ):
            with self.assertRaisesRegex(ValueError, 'pull request changed'):
                merge_pull_request({})
            git.assert_not_called()

    def test_preflight_reports_workflow_status(self) -> None:
        """
        Expose pinned revisions to the workflow.
        """
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'output'
            with (
                patch.dict(
                    environ,
                    {
                        'GH_REPO': 'test/repo',
                        'HOTFIX_BRANCH': '',
                        'GITHUB_OUTPUT': str(output),
                    },
                ),
                patch(
                    'automation.pull_request.check_release_eligibility',
                    return_value=pull_request.SubmissionEligibility(
                        pull_request.ReleaseEligibilityStatus.READY,
                        pull_request.SubmissionContext(
                            'commit', 'production', 'base', 'target', 'branch'
                        ),
                    ),
                ),
            ):
                report_release_eligibility()
            self.assertEqual(
                output.read_text(),
                'status=ready\nhead=commit\nproduction=production\n'
                'base=base\ntarget=target\nbranch=branch\n',
            )

    def test_integration_recovers_missing_pr_without_rebuilding(self) -> None:
        """
        Recover a successfully pushed branch after PR creation failed.
        """
        with (
            patch(
                'automation.pull_request.check_integration_pull_request',
                return_value=False,
            ),
            patch(
                'automation.pull_request.remote_branch_tip',
                side_effect=('existing', 'production', 'target') * 2,
            ),
            patch('automation.pull_request.git', return_value=''),
            patch(
                'automation.pull_request.revision_version',
                side_effect=('1.2.0', '1.1.0') * 2,
            ),
            patch('automation.pull_request.is_ancestor', return_value=True),
            patch('automation.pull_request.push_branch') as push,
            patch(
                'automation.pull_request.create_pull_request',
                side_effect=(CalledProcessError(1, 'gh'), None),
            ) as create,
        ):
            with self.assertRaises(CalledProcessError):
                integrate_production('production', 'target', 'release/candidate')
            integrate_production('production', 'target', 'release/candidate')
            push.assert_not_called()
            self.assertEqual(create.call_count, 2)
            self.assertEqual(
                create.call_args.args,
                (
                    'release/sync/current',
                    'release/candidate',
                    'chore(release): synchronize release candidate, v1.2.0 with v1.1.0',
                    'Synchronize release candidate',
                ),
            )

    def test_integration_preserves_branch_on_conflict_or_concurrent_change(
        self,
    ) -> None:
        """
        Leave the remote branch untouched when preparation becomes invalid.
        """

        def run_git(command: str, *args: str, **kwargs: object) -> str:
            """
            Report a conflicting file only for the simulated failed merge.
            """
            if conflict and command == 'diff':
                return 'application.py'
            return ''

        for conflict in (False, True):
            with (
                self.subTest(conflict=conflict),
                patch(
                    'automation.pull_request.check_integration_pull_request',
                    return_value=True,
                ),
                patch(
                    'automation.pull_request.remote_branch_tip',
                    side_effect=('', 'new-production', 'target'),
                ),
                patch('automation.pull_request.git', side_effect=run_git) as git,
                patch(
                    'automation.pull_request.subprocess.run',
                    return_value=CompletedProcess(('git', 'merge'), int(conflict)),
                ),
                patch('automation.release.reconcile_release_metadata'),
                patch(
                    'automation.pull_request.working_tree_version', return_value='1.1.0'
                ),
                patch('automation.pull_request.commit_automation_changes'),
                patch('automation.pull_request.push_branch') as push,
                patch('automation.pull_request.create_pull_request') as create,
                self.assertRaises(ValueError),
            ):
                integrate_production('production', 'target', 'main')
            if conflict:
                git.assert_any_call('merge', '--abort')
            push.assert_not_called()
            create.assert_not_called()

    def test_integration_uses_lease_after_branch_deletion(self) -> None:
        """
        Recreate a deleted integration branch without overriding a concurrent push.
        """
        with (
            patch(
                'automation.pull_request.check_integration_pull_request',
                return_value=False,
            ),
            patch(
                'automation.pull_request.remote_branch_tip',
                side_effect=('', 'production', 'target'),
            ),
            patch('automation.pull_request.git', return_value=''),
            patch(
                'automation.pull_request.subprocess.run',
                return_value=CompletedProcess(('git', 'merge'), 0),
            ),
            patch('automation.release.reconcile_release_metadata'),
            patch('automation.pull_request.working_tree_version', return_value='1.2.2'),
            patch('automation.pull_request.commit_automation_changes'),
            patch(
                'automation.pull_request.push_branch',
                side_effect=CalledProcessError(1, 'git push'),
            ) as push,
            patch('automation.pull_request.create_pull_request') as create,
            self.assertRaises(CalledProcessError),
        ):
            integrate_production('production', 'target', 'main')
        push.assert_called_once_with('release/reconcile/current', '')
        create.assert_not_called()

    def test_promotion_title_uses_candidate_revision(self) -> None:
        """
        Name promotion after the pinned candidate.
        """
        with (
            patch('automation.pull_request.require_clean_worktree'),
            patch(
                'automation.pull_request.remote_branch_tip',
                side_effect=('production', 'candidate', 'main'),
            ),
            patch('automation.pull_request.git'),
            patch(
                'automation.pull_request.is_ancestor', side_effect=(True, False, True)
            ),
            patch(
                'automation.pull_request.revision_version', return_value='1.2.0'
            ) as version,
            patch('automation.pull_request.ensure_pull_request') as ensure,
        ):
            submit_release_pull_requests()
            version.assert_called_once_with('candidate')
            ensure.assert_called_once_with(
                'release/candidate',
                'release/stable',
                'chore(release): promote release candidate, v1.2.0',
                'Promote release candidate',
            )

    def test_synchronization_title_uses_resulting_version(self) -> None:
        """
        Use the increased version from the integration commit.
        """
        with (
            patch('automation.pull_request.require_clean_worktree'),
            patch(
                'automation.pull_request.check_integration_pull_request',
                return_value=None,
            ),
            patch(
                'automation.pull_request.remote_branch_tip',
                side_effect=('', 'production', 'target'),
            ),
            patch(
                'automation.pull_request.git', side_effect=('', '', '', 'integrated')
            ),
            patch(
                'automation.pull_request.subprocess.run',
                return_value=CompletedProcess(('git', 'merge'), 0),
            ),
            patch('automation.release.reconcile_release_metadata'),
            patch('automation.pull_request.working_tree_version', return_value='1.2.2'),
            patch('automation.pull_request.commit_automation_changes') as commit,
            patch('automation.pull_request.push_branch'),
            patch(
                'automation.pull_request.revision_version',
                side_effect=lambda ref: {
                    'integrated': '1.2.2',
                    'production': '1.2.1',
                    'target': '1.2.1',
                }[ref],
            ),
            patch('automation.pull_request.create_pull_request') as create,
        ):
            integrate_production('production', 'target', 'release/candidate')
            commit.assert_called_once_with(
                'chore(release): synchronize release candidate, v1.2.2'
            )
            self.assertEqual(
                create.call_args.args[2],
                'chore(release): synchronize release candidate, v1.2.2 with v1.2.1',
            )

    def test_reconciliation_defers_unpublished_production(self) -> None:
        """
        Gate both integration branches on the current production snapshot.
        """
        for published in (False, True):
            with (
                self.subTest(published=published),
                patch(
                    'automation.pull_request.remote_branch_tip',
                    side_effect=('new-production', 'candidate', 'main'),
                ),
                patch('automation.pull_request.git', return_value=''),
                patch('automation.pull_request.is_ancestor', return_value=False),
                patch(
                    'automation.pull_request.is_release_published',
                    return_value=published,
                ) as verify,
                patch('automation.pull_request.integrate_production') as integrate,
                patch(
                    'automation.pull_request.ensure_pull_request'
                ) as ensure_pull_request,
            ):
                submit_release_pull_requests()
                verify.assert_called_once_with('new-production')
                if published:
                    integrate.assert_any_call('new-production', 'main', 'main')
                    integrate.assert_any_call(
                        'new-production', 'candidate', 'release/candidate'
                    )
                    self.assertEqual(integrate.call_count, 2)
                else:
                    integrate.assert_not_called()
                ensure_pull_request.assert_not_called()

    def test_integration_approval_requires_published_production(self) -> None:
        """
        Validate publication for direct and temporary integration branches.
        """
        for head, base in (
            ('release/stable', 'main'),
            ('release/stable', 'release/candidate'),
            ('release/reconcile/example', 'main'),
            ('release/sync/example', 'release/candidate'),
        ):
            pr = {
                'head': {'ref': head, 'sha': 'head'},
                'base': {'ref': base, 'sha': 'base'},
            }
            with (
                self.subTest(head=head, base=base),
                patch(
                    'automation.pull_request.remote_branch_tip',
                    return_value='production',
                ),
                patch('automation.pull_request.git'),
                patch('automation.pull_request.is_ancestor', return_value=True),
                patch(
                    'automation.pull_request.is_release_published',
                    side_effect=(False, True),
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
                patch('automation.pull_request.git') as git,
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
                patch('automation.pull_request.git', side_effect=outputs),
                self.assertRaisesRegex(ValueError, message),
            ):
                fetch_proposed_merge(23, 'base', 'head', expected)

    def test_open_pr_reuses_existing_pull_request(self) -> None:
        """
        Avoid creating a duplicate PR while preserving the title and body.
        """
        with (
            patch(
                'automation.pull_request.find_open_pull_requests',
                side_effect=({'number': 1, 'title': 'Title'}, None),
            ),
            patch('automation.pull_request.create_pull_request') as create,
        ):
            ensure_pull_request('head', 'base', 'Title')
            create.assert_not_called()
            ensure_pull_request('head', 'base', 'Title')
            create.assert_called_once_with('head', 'base', 'Title', 'Title')

    def test_ambiguous_creation_failure(self) -> None:
        """
        Reuse a PR created before the CLI reported failure.
        """
        with (
            patch(
                'automation.pull_request.find_open_pull_requests',
                side_effect=(None, {'number': 1, 'title': 'Old'}),
            ),
            patch(
                'automation.pull_request.create_pull_request',
                side_effect=CalledProcessError(1, 'gh'),
            ) as create,
        ):
            with (
                patch.dict(environ, {'GH_REPO': 'test/repo'}),
                patch('automation.pull_request.subprocess.run') as edit,
            ):
                ensure_pull_request('head', 'base', 'Title', 'Custom body')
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
                    check=True,
                )
            create.assert_called_once_with('head', 'base', 'Title', 'Custom body')

    def test_integration_descriptions_on_reuse_and_recovery(self) -> None:
        """
        Preserve existing descriptions during reuse and ambiguous creation recovery.
        """
        for branch, body in (
            ('main', 'Reconcile release candidate'),
            ('release/candidate', 'Synchronize release candidate'),
        ):
            for recover in (False, True):
                existing = {'number': 1, 'title': 'Title', 'body': 'Manual description'}
                responses = [
                    existing,
                ]
                if recover:
                    responses.insert(0, None)
                with (
                    self.subTest(branch=branch, recover=recover),
                    patch(
                        'automation.pull_request.find_open_pull_requests',
                        side_effect=responses,
                    ),
                    patch(
                        'automation.pull_request.create_pull_request',
                        side_effect=CalledProcessError(1, 'gh'),
                    ) as create,
                    patch('automation.pull_request.subprocess.run') as edit,
                ):
                    ensure_pull_request('head', branch, 'Title', body)
                    if recover:
                        create.assert_called_once_with('head', branch, 'Title', body)
                    else:
                        create.assert_not_called()
                    edit.assert_not_called()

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
            with patch('automation.pull_request.github_api') as api:
                self.assertIsNone(get_approved_pull_request(event))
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
            'head': {'ref': 'feature', 'repo': {'full_name': 'fork/repo'}},
        }
        with patch.dict(environ, {'GH_REPO': 'test/repo'}):
            for body in ('🚀', ' \n🚀 ', ':rocket:', ' \n:rocket: '):
                with self.subTest(body=body):
                    event['comment']['body'] = body
                    with patch(
                        'automation.pull_request.github_api',
                        side_effect=({'permission': 'write'}, pr),
                    ):
                        self.assertEqual(get_approved_pull_request(event), pr)
                    with patch(
                        'automation.pull_request.github_api',
                        side_effect=(
                            {'permission': 'write'},
                            dict(pr, head={'ref': 'feature', 'repo': None}),
                        ),
                    ):
                        self.assertIsNone(get_approved_pull_request(event))
                    for permission in ('read', 'unknown'):
                        with patch(
                            'automation.pull_request.github_api',
                            return_value={'permission': permission},
                        ):
                            self.assertIsNone(get_approved_pull_request(event))
                    with patch(
                        'automation.pull_request.github_api',
                        side_effect=(
                            {'permission': 'write'},
                            dict(pr, state='unknown'),
                        ),
                    ):
                        self.assertIsNone(get_approved_pull_request(event))

    def test_reconciliation_merge_subject(self) -> None:
        """
        Use the published production version and preserve the commit list.
        """
        pr = {
            'number': 123,
            'base': {'ref': 'main', 'sha': 'base'},
            'head': {'ref': 'release/reconcile/current', 'sha': 'head'},
        }
        user = {'login': 'maintainer', 'id': 42}
        with (
            patch.dict(
                environ,
                {
                    'TESTED_BASE': 'base',
                    'TESTED_HEAD': 'head',
                    'TESTED_MERGE': 'merge',
                },
            ),
            patch('automation.pull_request.get_approved_pull_request', return_value=pr),
            patch('automation.pull_request.github_api', return_value=user),
            patch('automation.pull_request.fetch_proposed_merge'),
            patch('automation.pull_request.verify_transition'),
            patch(
                'automation.pull_request.remote_branch_tip', return_value='production'
            ),
            patch(
                'automation.pull_request.revision_version', return_value='0.3.0'
            ) as version,
            patch('automation.pull_request.git', return_value='- change') as git,
            patch('automation.pull_request.push_branch'),
        ):
            merge_pull_request({'comment': {'user': user}})
            version.assert_called_once_with('production')
            message = (
                'merge(#123): reconcile release candidate, v0.3.0'
                '\n\ncommits\n=======\n- change'
            )
            self.assertTrue(any(message in call.args for call in git.call_args_list))

    def test_merge_attribution(self) -> None:
        """
        Attribute the merge author to the token owner and committer to the commenter.
        """
        committer = {'login': 'maintainer', 'id': 42}
        event = {'comment': {'user': committer}}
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
        for author in (None, committer, {'login': 'token-owner', 'id': 84}):
            with self.subTest(author=author):
                with (
                    patch.dict(
                        environ,
                        {
                            **variables,
                            'GITHUB_ACTIONS': str(bool(author)).lower(),
                        },
                    ),
                    patch(
                        'automation.pull_request.get_approved_pull_request',
                        return_value=pr,
                    ),
                    patch(
                        'automation.pull_request.github_api', return_value=author
                    ) as api,
                    patch('automation.pull_request.git') as git,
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
                    args = git.call_args_list[5].args
                    if author is None:
                        api.assert_not_called()
                        self.assertEqual(
                            args[:3], ('-c', 'core.hooksPath=/dev/null', 'merge')
                        )
                        continue
                    api.assert_called_once_with('user')
                    self.assertIn('committer.name=maintainer', args)
                    self.assertIn(
                        'committer.email=42+maintainer@users.noreply.github.com', args
                    )
                    self.assertIn(f'author.name={author["login"]}', args)
                    self.assertIn(
                        f'author.email={author["id"]}+'
                        f'{author["login"]}@users.noreply.github.com',
                        args,
                    )
