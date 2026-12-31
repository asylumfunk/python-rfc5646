"""
Test release versioning, candidate validation, and upload gating.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import chdir
from contextlib import redirect_stderr
from io import BytesIO
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.error import URLError

from automation import release


class ReleaseTests(unittest.TestCase):
    """
    Exercise release validation without contacting PyPI.
    """

    def test_unreleased_notes_match_complete_entries_in_category(self) -> None:
        """
        Preserve distinct entries and remove only complete category matches.
        """
        notes = (
            '- uncategorized\n\n'
            '### Added\n\n'
            '- exact\n\n'
            '- short\n'
            '- multiline\n  different continuation\n'
            '- identical\n  continuation\n\n'
            '### Fixed\n\n'
            '- exact\n'
            '- another release\n'
            '- new development\n'
        )
        published = [
            '- uncategorized\n\n'
            '### Added\n\n'
            '- exact\n'
            '- short extension\n'
            '- multiline\n  original continuation\n'
            '- identical\n  continuation\n',
            '### Fixed\n\n- another release\n',
        ]
        self.assertEqual(
            release.remove_published_notes(notes, published),
            '### Added\n\n'
            '- short\n'
            '- multiline\n  different continuation\n\n'
            '### Fixed\n\n'
            '- exact\n'
            '- new development',
        )

    def test_unreleased_notes_reset_category_between_releases(self) -> None:
        """
        Keep an uncategorized entry distinct from a categorized one.
        """
        self.assertEqual(
            release.remove_published_notes(
                '### Fixed\n\n- same\n',
                [
                    '### Fixed\n\n- other\n',
                    '- same\n',
                ],
            ),
            '### Fixed\n\n- same',
        )

    def test_published_release_requires_both_distributions(self) -> None:
        """
        Check exact-tag metadata and available distribution types.
        """
        wheel = {'packagetype': 'bdist_wheel', 'yanked': False}
        source = {'packagetype': 'sdist', 'yanked': False}
        for files, expected in (
            ([wheel, source], True),
            ([wheel], False),
            ([source], False),
            ([], False),
            ([wheel, {**source, 'yanked': True}], False),
        ):
            payload = {
                'info': {'name': 'rfc5646', 'version': '1.2.3'},
                'urls': files,
            }
            with (
                self.subTest(files=files),
                patch(
                    'automation.release.git',
                    side_effect=(
                        b'[project]\nname="rfc5646"\nversion="1.2.3"',
                        b'annotation\trefs/tags/v1.2.3\ncommit\trefs/tags/v1.2.3^{}\n',
                    ),
                ),
                patch(
                    'automation.release.urlopen',
                    return_value=BytesIO(json.dumps(payload).encode()),
                ) as request,
            ):
                self.assertEqual(release.is_release_published('commit'), expected)
                request.assert_called_once_with(
                    'https://pypi.org/pypi/rfc5646/1.2.3/json', timeout=15
                )

    def test_published_release_rejects_missing_or_wrong_tag(self) -> None:
        """
        Never consult PyPI for a tag unrelated to the production revision.
        """
        for refs in (b'', b'other\trefs/tags/v1.2.3\n'):
            with (
                self.subTest(refs=refs),
                patch(
                    'automation.release.git',
                    side_effect=(b'[project]\nname="rfc5646"\nversion="1.2.3"', refs),
                ),
                patch('automation.release.urlopen') as request,
                self.assertRaisesRegex(ValueError, 'must point to'),
            ):
                release.is_release_published('commit')
            request.assert_not_called()

    def test_published_release_handles_pending_and_api_errors(self) -> None:
        """
        Distinguish missing releases from unavailable or malformed verification.
        """
        for code in (404, 503):
            with (
                self.subTest(code=code),
                patch(
                    'automation.release.git',
                    side_effect=(
                        b'[project]\nname="rfc5646"\nversion="1.2.3"',
                        b'commit\trefs/tags/v1.2.3\n',
                    ),
                ),
                patch(
                    'automation.release.urlopen',
                    side_effect=HTTPError(
                        'https://pypi.org', code, 'error', None, None
                    ),
                ),
            ):
                if code == 404:
                    self.assertFalse(release.is_release_published('commit'))
                else:
                    with self.assertRaisesRegex(ValueError, 'Unable to verify'):
                        release.is_release_published('commit')
        for response in (
            URLError('offline'),
            BytesIO(b'bad json'),
            BytesIO(b'{}'),
            BytesIO(b'{"info":{"name":"rfc5646","version":"1.2.4"},"urls":[]}'),
        ):
            with (
                self.subTest(response=response),
                patch(
                    'automation.release.git',
                    side_effect=(
                        b'[project]\nname="rfc5646"\nversion="1.2.3"',
                        b'commit\trefs/tags/v1.2.3\n',
                    ),
                ),
                patch('automation.release.urlopen') as request,
                self.assertRaises(ValueError),
            ):
                if isinstance(response, URLError):
                    request.side_effect = response
                else:
                    request.return_value = response
                release.is_release_published('commit')

    def test_git_uses_ci_credentials_for_remote_operations(self) -> None:
        """
        Apply the CI credential helper only to remote calls and preserve output.
        """
        for actions, remote in (
            ('true', True),
            ('true', False),
            ('false', True),
        ):
            with (
                self.subTest(actions=actions, remote=remote),
                patch.dict('os.environ', {'GITHUB_ACTIONS': actions}),
                patch(
                    'automation.release.subprocess.check_output',
                    return_value=b' output\n',
                ) as command,
            ):
                self.assertEqual(release.git('show', remote=remote), b' output\n')
                self.assertEqual(release.git_text('show', remote=remote), 'output')
                options = ()
                if actions == 'true' and remote:
                    options = (
                        '-c',
                        'credential.helper=',
                        '-c',
                        'credential.helper=!gh auth git-credential',
                    )
                command.assert_called_with(('git', *options, 'show'))

    def test_git_predicate_distinguishes_command_errors(self) -> None:
        """
        Only statuses zero and one are valid predicate results.
        """
        for status in (0, 1, 128):
            with (
                self.subTest(status=status),
                patch(
                    'automation.release.subprocess.run',
                    return_value=subprocess.CompletedProcess(('git', 'diff'), status),
                ),
            ):
                if status == 128:
                    with self.assertRaises(subprocess.CalledProcessError):
                        release.git_succeeds('diff', '--quiet')
                else:
                    self.assertEqual(
                        release.git_succeeds('diff', '--quiet'), status == 0
                    )

    def test_release_command_dispatch(self) -> None:
        """
        Dispatch each renamed release command with its original arguments.
        """
        for arguments, function, expected in (
            (
                ('next-version', 'minor', '--ref', 'main'),
                'next_version',
                (release.VersionBumpMode.MINOR, 'main'),
            ),
            (('update-version', '1.2.3'), 'update_version', ('1.2.3',)),
            (('update-changelog', '1.2.3'), 'update_changelog', ('1.2.3',)),
            (
                ('prepare-candidate', 'patch'),
                'prepare_candidate',
                (release.VersionBumpMode.PATCH, None),
            ),
            (('publish-pypi',), 'publish_pypi', ('v1.2.3', '1')),
        ):
            if function == 'prepare_candidate':
                target = 'automation.pull_request.prepare_candidate'
            else:
                target = f'automation.release.{function}'
            with (
                self.subTest(arguments=arguments),
                patch('sys.argv', ['release.py', *arguments]),
                patch.dict(
                    os.environ, {'RELEASE_TAG': 'v1.2.3', 'PUBLISH_CHECK_ONLY': '1'}
                ),
                patch(target) as command,
                patch('builtins.print'),
            ):
                release.main()
                command.assert_called_once_with(*expected)
                if function in ('next_version', 'prepare_candidate'):
                    self.assertIsInstance(
                        command.call_args.args[0], release.VersionBumpMode
                    )

    def test_validate_revision_uses_resolved_commit(self) -> None:
        """
        Validate the precise revision selected for release approval.
        """
        with (
            patch('sys.argv', ['release.py', 'validate-revision', 'pinned-head']),
            patch(
                'automation.release.git_text', return_value='resolved-sha'
            ) as resolve,
            patch(
                'automation.release.revision_version', return_value='1.2.3'
            ) as version,
            patch('automation.release.validate_distributions') as validate,
        ):
            release.main()
            resolve.assert_called_once_with(
                'rev-parse', '--verify', '--end-of-options', 'pinned-head^{commit}'
            )
            version.assert_called_once_with('resolved-sha')
            validate.assert_called_once_with('1.2.3', 'resolved-sha')

    def test_publish_requires_explicit_subcommand(self) -> None:
        """
        Reject a missing subcommand even when upload is enabled.
        """
        with (
            patch('sys.argv', ['release.py']),
            patch.dict(
                'os.environ', {'RELEASE_TAG': 'v1.2.3', 'PUBLISH_CHECK_ONLY': '0'}
            ),
            patch('automation.release.publish_pypi') as publish,
            redirect_stderr(StringIO()),
            self.assertRaises(SystemExit) as error,
        ):
            release.main()
        self.assertEqual(error.exception.code, 2)
        publish.assert_not_called()

    def test_release_log_and_tag_share_notes_and_links(self) -> None:
        """
        Move unreleased notes into a release and annotate the same content.
        """
        with tempfile.TemporaryDirectory() as temporary, chdir(temporary):
            release.PROJECT_METADATA_PATH.write_text(
                '[project]\nversion = "0.3.0"\n[project.urls]\n'
                'Repository = "https://example.com/repo"\n'
            )
            release.CHANGELOG_PATH.write_text(
                '# Changelog\n\nIntroductory text.\n\n'
                '## [Unreleased]\n\n### Added\n\n### Removed\n\n### Changed\n\n'
                '- Locale support with\n  continued text.\n\n'
                '### Fixed\n\n'
                '## [0.2.0] - 2026-12-19\n\n- Older release.\n\n'
                '[Unreleased]: https://example.com/repo/compare/v0.2.0...HEAD\n'
                '[0.2.0]: https://example.com/repo/releases/tag/v0.2.0\n'
            )
            release.CI_CHANGELOG_PATH.parent.mkdir(parents=True)
            release.CI_CHANGELOG_PATH.write_text(
                '# Changelog\n\n## [Unreleased]\n\n### Fixed\n'
            )
            with patch(
                'automation.release.get_release_history',
                return_value=('0.2.0', ['feat: new']),
            ):
                release.update_changelog('0.3.0')
            text = release.CHANGELOG_PATH.read_text()
            self.assertIn('Introductory text.', text)
            self.assertIn('## [Unreleased]\n\n## [0.3.0]', text)
            self.assertIn('## [0.2.0] - 2026-12-19\n\n- Older release.', text)
            ci = release.CI_CHANGELOG_PATH.read_text()
            release.validate_changelogs('0.3.0', text, ci)
            self.assertEqual(release.parse_changelog(ci)[2][1]['notes'].strip(), '')
            self.assertTrue(
                text.endswith(
                    '[Unreleased]: https://example.com/repo/compare/v0.3.0...HEAD\n'
                    '[0.3.0]: https://example.com/repo/compare/v0.2.0...v0.3.0\n'
                    '[0.2.0]: https://example.com/repo/releases/tag/v0.2.0\n'
                )
            )
            with patch('automation.release.git', return_value=text.encode()):
                self.assertEqual(
                    release.release_notes('v0.3.0'),
                    '### Changed\n\n- Locale support with\n  continued text.',
                )
                self.assertEqual(
                    release.format_tag_message('v0.3.0'),
                    'chore(release): v0.3.0\n\nChanged\n=======\n'
                    '- Locale support with\n  continued text.',
                )

    def test_workflow_commits_require_an_exact_type_or_scope(self) -> None:
        """
        Distinguish contributor tools from tests of library components.
        """
        workflow_messages = (
            'ci: run checks',
            'ci(linux): expand matrix',
            'build(ci): update runner',
            'docs(agents): explain review',
            'docs(agents): explain build(test): examples',
            'docs(agents): explain build(test)!: examples',
            'refactor(skill): simplify planning',
            'chore(dev): measure performance',
            'build(test): select suites',
            'test(style): enforce conventions',
            'build(make): add targets',
            'build(venv): install tools',
        )
        for message in workflow_messages:
            with self.subTest(message=message):
                self.assertTrue(release.is_workflow_commit(message))

        package_messages = (
            'test: exercise parser',
            'test(whole-tag): validate registrations',
            'docs(skills): explain the API',
            'build(test-data): refresh fixtures',
            'Update documentation',
            'fix(test): repair discovery',
            'feat(dev): add command',
            'refactor(skill)!: change format',
            'docs(agents): change rules\n\nBREAKING CHANGE: new contract',
            'build(make): rename target\n\nBREAKING-CHANGE: remove target',
        )
        for message in package_messages:
            with self.subTest(message=message):
                self.assertFalse(release.is_workflow_commit(message))

    def test_manual_workflow_notes_allow_package_history_fallback(self) -> None:
        """
        Preserve authored workflow notes when only package notes are empty.
        """
        with tempfile.TemporaryDirectory() as temporary, chdir(temporary):
            release.PROJECT_METADATA_PATH.write_text(
                '[project.urls]\nRepository = "https://example.com/repo"\n'
            )
            release.CI_CHANGELOG_PATH.parent.mkdir(parents=True)
            release.CI_CHANGELOG_PATH.write_text(
                '# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Test selectors.\n'
            )
            messages = [
                'build(test): select modules',
                'fix(region): validate codes',
            ]
            with patch(
                'automation.release.get_release_history',
                return_value=('0.0.0', messages),
            ):
                release.update_changelog('0.1.0')
            root = release.CHANGELOG_PATH.read_text()
            workflows = release.CI_CHANGELOG_PATH.read_text()
            release.validate_changelogs('0.1.0', root, workflows)
            self.assertEqual(
                release.parse_changelog(root)[2][1]['notes'].strip(),
                '- fix(region): validate codes',
            )
            self.assertEqual(
                release.parse_changelog(workflows)[2][1]['notes'].strip(),
                '### Added\n\n- Test selectors.',
            )

    def test_release_log_falls_back_to_commit_history(self) -> None:
        """
        Insert release notes from history when there are no unreleased notes.
        """
        with tempfile.TemporaryDirectory() as temporary, chdir(temporary):
            release.PROJECT_METADATA_PATH.write_text(
                '[project]\nversion = "0.1.0"\n[project.urls]\n'
                'Repository = "https://example.com/repo"\n'
            )
            release.CHANGELOG_PATH.write_text(
                '# Changelog\n\n## [Unreleased]\n\n### Added\n\n### Fixed\n'
            )
            with patch(
                'automation.release.get_release_history',
                return_value=(
                    '0.0.0',
                    [
                        'feat: new',
                        'ci: workflow',
                        'build(ci): tools',
                        'refactor(skill): simplify planning',
                        'test(whole-tag): verify rendering',
                        'fix(ci): bug',
                        'ci!: incompatible',
                        'ci: change\n\nBREAKING CHANGE: API',
                    ],
                ),
            ):
                release.update_changelog('0.1.0')
                with self.assertRaisesRegex(ValueError, 'already contains'):
                    release.update_changelog('0.1.0')
            text = release.CHANGELOG_PATH.read_text()
            self.assertIn('## [Unreleased]\n\n## [0.1.0]', text)
            self.assertIn('- feat: new', text)
            self.assertNotIn('### ', text)
            ci = release.CI_CHANGELOG_PATH.read_text()
            self.assertIn('- ci: workflow', ci)
            self.assertIn('- build(ci): tools', ci)
            self.assertIn('- refactor(skill): simplify planning', ci)
            self.assertNotIn('test(whole-tag)', ci)
            self.assertIn('- test(whole-tag): verify rendering', text)
            self.assertNotIn('- ci: workflow', text)
            self.assertNotIn('- fix(ci): bug', ci)
            self.assertIn('- fix(ci): bug', text)
            self.assertIn('- ci!: incompatible', text)
            self.assertIn('- ci: change', text)
            with patch('automation.release.git', return_value=text.encode()):
                self.assertNotIn('refactor(skill)', release.release_notes('v0.1.0'))
                self.assertNotIn(
                    'refactor(skill)', release.format_tag_message('v0.1.0')
                )
                self.assertNotIn('ci: workflow', release.release_notes('v0.1.0'))
                self.assertNotIn('ci: workflow', release.format_tag_message('v0.1.0'))
            self.assertEqual(
                [section['heading'] for section in release.parse_changelog(text)[2]],
                [section['heading'] for section in release.parse_changelog(ci)[2]],
            )
            self.assertEqual(
                release.parse_changelog(text)[1], release.parse_changelog(ci)[1]
            )
            self.assertIn('[0.1.0]: https://example.com/repo/releases/tag/v0.1.0', text)

    def test_changelog_validation_checks_dates_and_links(self) -> None:
        """
        Reject differing release metadata while allowing different notes.
        """
        root = '## [1.0.0] - 2026-12-19\n\n- Root.\n[1.0.0]: example\n'
        ci = root.replace('Root.', 'CI.')
        release.validate_changelogs('1.0.0', root, ci)
        for changed in (
            ci.replace('2026-12-19', '2026-12-20'),
            ci.replace('example', 'different'),
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                release.validate_changelogs('1.0.0', root, changed)

    def test_tag_message_from_matching_release(self) -> None:
        """
        Preserve release notes and format category headings.
        """
        changelog = (
            '# Changelog\n\n## [Unreleased]\n\n- Pending\n\n'
            '## [0.3.0] - 2026-12-20\n\n### Added\n\n'
            '- Locale support with\n  continued text.\n\n'
            '### Fixed\n\n- Validation.\n\n'
            '## [0.2.0] - 2026-12-19\n\n- Older release.\n'
        )
        with patch('automation.release.git', return_value=changelog.encode()) as git:
            self.assertEqual(
                release.format_tag_message('v0.3.0', 'production'),
                'chore(release): v0.3.0\n\nAdded\n=====\n'
                '- Locale support with\n  continued text.\n\n'
                'Fixed\n=====\n- Validation.',
            )
        git.assert_called_once_with('show', 'production:CHANGELOG.markdown')

    def test_tag_message_last_release_excludes_links(self) -> None:
        """
        Exclude comparison references following the final release.
        """
        changelog = (
            '## [0.1.0] - 2026-12-19\n\n- Initial release.\n\n'
            '[0.1.0]: https://example.com/releases/v0.1.0\n'
        )
        with patch('automation.release.git', return_value=changelog.encode()):
            self.assertEqual(
                release.format_tag_message('v0.1.0'),
                'chore(release): v0.1.0\n\n- Initial release.',
            )

    def test_tag_message_rejects_missing_or_duplicate_release(self) -> None:
        """
        Require an unambiguous changelog release section.
        """
        entry = '## [0.3.0] - 2026-12-20\n\n- Notes.\n'
        for changelog in ('## [Unreleased]\n', entry + entry):
            with (
                self.subTest(changelog=changelog),
                patch('automation.release.git', return_value=changelog.encode()),
                self.assertRaisesRegex(ValueError, 'exactly one changelog entry'),
            ):
                release.format_tag_message('v0.3.0')

    def test_version_matches_head_tag(self) -> None:
        for actions in ('false', 'true'):
            outputs = [
                b'commit\n',
                b'commit\n',
            ]
            if actions == 'true':
                outputs.append(b'')
            outputs.append(b'[project]\nversion = "0.1.0"\n')
            with (
                self.subTest(actions=actions),
                patch.dict('os.environ', {'GITHUB_ACTIONS': actions}),
                patch('automation.release.git', side_effect=outputs) as git,
            ):
                self.assertEqual(release.resolve_release_commit('v0.1.0'), 'commit')
                if actions == 'true':
                    git.assert_any_call(
                        'merge-base', '--is-ancestor', 'commit', 'origin/release/stable'
                    )
                self.assertEqual(git.call_count, len(outputs))

    def test_ci_rejects_tag_outside_production(self) -> None:
        """
        Reject a tag whose commit is outside the production branch in CI.
        """
        with (
            patch.dict('os.environ', {'GITHUB_ACTIONS': 'true'}),
            patch(
                'automation.release.git',
                side_effect=[
                    b'commit',
                    b'commit',
                    subprocess.CalledProcessError(1, 'git merge-base'),
                ],
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            release.resolve_release_commit('v0.1.0')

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
                release.resolve_release_commit(tag)

    def test_tag_at_another_commit(self) -> None:
        with patch(
            'automation.release.git',
            side_effect=[
                b'tag',
                b'head',
            ],
        ):
            with self.assertRaisesRegex(ValueError, 'point to HEAD'):
                release.resolve_release_commit('v0.1.0')

    def test_version_mismatch(self) -> None:
        for actions in ('false', 'true'):
            outputs = [
                b'commit',
                b'commit',
            ]
            if actions == 'true':
                outputs.append(b'')
            outputs.append(b'[project]\nversion = "0.2.0"\n')
            with (
                self.subTest(actions=actions),
                patch.dict('os.environ', {'GITHUB_ACTIONS': actions}),
                patch('automation.release.git', side_effect=outputs),
                self.assertRaisesRegex(ValueError, 'must match'),
            ):
                release.resolve_release_commit('v0.1.0')

    def test_invalid_check_only_values(self) -> None:
        for value in (
            '',
            'yes',
        ):
            with (
                self.subTest(value=value),
                self.assertRaisesRegex(ValueError, '0 or 1'),
            ):
                release.publish_pypi('v0.1.0', value)

    def test_upload_requires_opt_in_and_successful_checks(self) -> None:
        for mode, failure, expected in (
            ('1', None, False),
            ('0', None, True),
            ('0', 'build', False),
            ('0', 'check', False),
            ('0', 'upload', True),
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

                    def resolve_path(path: str) -> Path:
                        """
                        Redirect release artifacts to the temporary directory.
                        """
                        if path == 'var/release':
                            return output
                        return Path(path)

                    with (
                        patch(
                            'automation.release.resolve_release_commit',
                            return_value='commit',
                        ),
                        patch('automation.release.Path', side_effect=resolve_path),
                        patch(
                            'automation.release.subprocess.run', side_effect=run
                        ) as command,
                        patch('builtins.print'),
                    ):
                        if failure:
                            with self.assertRaises(subprocess.CalledProcessError):
                                release.publish_pypi('v0.1.0', mode)
                        else:
                            release.publish_pypi('v0.1.0', mode)
                    uploads = [
                        call.args[0]
                        for call in command.call_args_list
                        if 'upload' in call.args[0]
                    ]
                    self.assertEqual(len(uploads), int(expected))
                    if expected:
                        self.assertIn('--skip-existing', uploads[0])
                        self.assertEqual(uploads[0][-2].name, 'package.whl')
                        self.assertEqual(uploads[0][-1].name, 'package.tar.gz')

    def test_candidate_build_and_install_checks(self) -> None:
        """
        Build and install both artifacts from the requested commit.
        """
        with tempfile.TemporaryDirectory() as temporary, chdir(temporary):
            output = Path(temporary)
            artifacts = (
                output / 'package.whl',
                output / 'package.tar.gz',
            )
            with (
                patch(
                    'automation.release.build_distributions', return_value=artifacts
                ) as build,
                patch('automation.release.subprocess.run') as command,
            ):
                release.validate_distributions('1.2.3', 'validated-commit')
            build.assert_called_once_with('validated-commit', 'v1.2.3')
            calls = [call.args[0] for call in command.call_args_list]
            self.assertEqual(sum('install' in args for args in calls), 2)
            self.assertEqual(sum('-I' in args for args in calls), 2)
            self.assertFalse(any('upload' in args for args in calls))


class VersionTests(unittest.TestCase):
    """
    Verify automatic and explicit increments.
    """

    def test_version_replacement_preserves_metadata(self) -> None:
        """
        Preserve comments, quotes, whitespace and unrelated version fields.
        """
        for quote in ("'", '"'):
            with self.subTest(quote=quote):
                text = (
                    '[tool.example]\nversion = "9.0.0"\n\n'
                    '[project] # metadata\n'
                    f'  version  = {quote}2.0.0{quote} # release\n'
                    'name = "example"\n'
                )
                self.assertEqual(
                    release.replace_project_version(text, '1.2.3'),
                    text.replace('2.0.0', '1.2.3'),
                )
                self.assertEqual(release.replace_project_version(text, '2.0.0'), text)

    def test_version_replacement_rejects_invalid_metadata(self) -> None:
        """
        Reject missing, invalid and unsupported project version assignments.
        """
        for text in (
            '[project]\nname = "example"\n',
            '[project]\nversion = 123\n',
            '[project]\nversion = "1.0"\n',
            '[project]\nversion = "1.2.3"\nversion = "2.0.0"\n',
            'project.version = "1.2.3"\n',
            '[project]\n"version" = "1.2.3"\n',
            '[tool.example]\nversion = "1.2.3"\n',
        ):
            with self.subTest(text=text), self.assertRaises(ValueError):
                release.replace_project_version(text, '2.0.0')

    def test_change_preserves_file_on_validation_failure(self) -> None:
        """
        Require an increasing valid version before writing metadata.
        """
        with tempfile.TemporaryDirectory() as temporary, chdir(temporary):
            text = '[project]\nversion = "1.2.3"\n'
            release.PROJECT_METADATA_PATH.write_text(text)
            for value in ('1.2.3', '1.2.2', 'invalid'):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    release.update_version(value)
                self.assertEqual(release.PROJECT_METADATA_PATH.read_text(), text)
            release.update_version('1.2.4')
            self.assertEqual(
                release.PROJECT_METADATA_PATH.read_text(),
                text.replace('1.2.3', '1.2.4'),
            )

    def test_reconcile_missing_unreleased(self) -> None:
        """
        Restore pending notes and links above production history.
        """
        metadata = (
            '[project]\nversion = "1.2.0"\n[project.urls]\n'
            'Repository = "https://example.com/repo"\n'
        )
        history = '## [1.1.0] - 2026-12-19\n\n### Fixed\n\n- Published.\n'
        intro = '# Changelog\n\nIntroductory text.\n\n'
        link = '[1.1.0]: https://example.com/releases/v1.1.0\n'
        published = intro + history + '\n' + link
        notes = '### Added\n\n- Pending\n  continuation.\n'
        for candidate, pending in (
            (False, notes),
            (False, ''),
            (True, notes),
        ):
            if candidate:
                heading = '1.2.0'
                target_version = '1.2.0'
                expected_version = '1.2.0'
            else:
                heading = 'Unreleased'
                target_version = '1.0.0'
                expected_version = '1.1.0'
            destination = f'{intro}## [{heading}]\n\n{pending}'
            ci_published = published.replace('Published.', 'Published CI.')
            ci_destination = destination.replace('Pending', 'Pending CI')
            snapshots = {
                'production:CHANGELOG.markdown': published.encode(),
                'target:CHANGELOG.markdown': destination.encode(),
                f'production:{release.CI_CHANGELOG_PATH}': ci_published.encode(),
                'target:.github/workflows/CHANGELOG.markdown': ci_destination.encode(),
            }

            def run_git(command: str, *args: str) -> bytes:
                """
                Return the requested changelog snapshot for git show.
                """
                if command == 'show':
                    return snapshots[args[0]]
                return b''

            with (
                self.subTest(candidate=candidate, pending=pending),
                tempfile.TemporaryDirectory() as temporary,
                chdir(temporary),
                patch('automation.release.git', side_effect=run_git),
                patch(
                    'automation.release.revision_version',
                    side_effect=(
                        '1.1.0',
                        target_version,
                    ),
                ),
                patch(
                    'automation.release.get_release_history', return_value=('1.1.0', [])
                ),
            ):
                release.PROJECT_METADATA_PATH.write_text(metadata)
                release.CHANGELOG_PATH.write_text(destination)
                release.reconcile_release_metadata('production', 'target', candidate)
                result = release.CHANGELOG_PATH.read_text()
                ci_result = release.CI_CHANGELOG_PATH.read_text()
                self.assertIn('Published CI.', ci_result)
                self.assertNotIn('Published CI.', result)
                if pending:
                    self.assertIn('Pending CI', ci_result)
                    self.assertNotIn('Pending CI', result)
                self.assertEqual(
                    release.parse_changelog(result)[1],
                    release.parse_changelog(ci_result)[1],
                )
                self.assertTrue(result.startswith(intro + '## [Unreleased]\n\n'))
                self.assertIn(history, result)
                self.assertTrue(result.endswith(link))
                self.assertIn(
                    f'[Unreleased]: https://example.com/repo/compare/v{expected_version}...HEAD',
                    result,
                )
                if pending:
                    self.assertIn(pending, result)
                else:
                    self.assertIn('## [Unreleased]\n\n' + history, result)
                if candidate:
                    self.assertIn('## [1.2.0] - ', result)

    def test_reconcile_rejects_duplicate_sections_before_writes(self) -> None:
        """
        Reject duplicate versions from either snapshot without changing files.
        """
        for version in ('Unreleased', '1.1.0'):
            for ref in ('production', 'target'):
                section = f'## [{version}]\n\n'
                snapshots = {
                    'production:CHANGELOG.markdown': section.encode(),
                    'target:CHANGELOG.markdown': section.encode(),
                }
                snapshots[f'{ref}:CHANGELOG.markdown'] = (section * 2).encode()
                with (
                    self.subTest(version=version, ref=ref),
                    tempfile.TemporaryDirectory() as temporary,
                    chdir(temporary),
                    patch(
                        'automation.release.git',
                        side_effect=lambda *args: snapshots[args[1]],
                    ),
                    patch('automation.release.revision_version', return_value='1.1.0'),
                ):
                    release.PROJECT_METADATA_PATH.write_text('original metadata')
                    release.CHANGELOG_PATH.write_text('original notes')
                    with self.assertRaisesRegex(ValueError, 'duplicate section'):
                        release.reconcile_release_metadata(
                            'production', 'target', False
                        )
                    self.assertEqual(
                        release.PROJECT_METADATA_PATH.read_text(), 'original metadata'
                    )
                    self.assertEqual(
                        release.CHANGELOG_PATH.read_text(), 'original notes'
                    )

    def test_reconcile_metadata_validates_conflict_resolution(self) -> None:
        """
        Validate merged metadata before writing it during reconciliation.
        """
        notes = (
            b'# Changelog\n\n## [Unreleased]\n\n'
            b'[Unreleased]: https://example.com/compare/v2.0.0...HEAD\n'
        )
        snapshots = {
            'production:pyproject.toml': b'[project]\nversion = "2.0.0"\n',
            'target:pyproject.toml': b'[project]\nversion = "1.1.0"\n',
            'base:pyproject.toml': b'[project]\nversion = "1.0.0"\n',
            'production:CHANGELOG.markdown': notes,
            'target:CHANGELOG.markdown': notes,
        }

        def git(*args: str) -> bytes:
            if args[0] == 'show':
                return snapshots[args[1].replace('.github/workflows/', '')]
            if args[0] == 'diff':
                return b'pyproject.toml'
            return b'base'

        valid = '[project]\nversion = "2.0.0"\nname = "merged"\n'
        for status, merged in (
            (0, valid),
            (0, '[project]\nversion = "1.0.0"\n'),
            (0, '[project]\nversion = invalid\n'),
            (1, 'conflict'),
        ):
            with (
                self.subTest(status=status, merged=merged),
                tempfile.TemporaryDirectory() as temporary,
                chdir(temporary),
                patch('automation.release.git', side_effect=git),
                patch(
                    'automation.release.subprocess.run',
                    return_value=subprocess.CompletedProcess(
                        ('git', 'merge-file'),
                        status,
                        stdout=merged,
                    ),
                ),
            ):
                release.PROJECT_METADATA_PATH.write_text('original')
                release.CHANGELOG_PATH.write_text('original notes')
                if merged == valid:
                    release.reconcile_release_metadata('production', 'target', False)
                    self.assertEqual(release.PROJECT_METADATA_PATH.read_text(), valid)
                else:
                    with self.assertRaises(ValueError):
                        release.reconcile_release_metadata(
                            'production', 'target', False
                        )
                    self.assertEqual(
                        release.PROJECT_METADATA_PATH.read_text(), 'original'
                    )
                    self.assertEqual(
                        release.CHANGELOG_PATH.read_text(), 'original notes'
                    )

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
                patch(
                    'automation.release.get_release_history',
                    return_value=('1.2.3', [message]),
                ),
            ):
                self.assertEqual(release.next_version(), expected)

    def test_explicit(self) -> None:
        with patch(
            'automation.release.get_release_history', return_value=('1.2.3', [])
        ):
            self.assertEqual(release.next_version('major'), '2.0.0')
            self.assertEqual(release.next_version('minor'), '1.3.0')
            self.assertEqual(release.next_version('patch'), '1.2.4')

    def test_invalid_versions(self) -> None:
        for value in ('1.0', '01.2.3', '1.2.3-rc1'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                release.parse_version(value)

    def release_repository(self) -> Path:
        """
        Create a known release history with the actual build entry points.
        """
        root = Path(__file__).resolve().parents[2]
        repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (repo / 'src/automation').mkdir(parents=True)
        for filename in (
            'Makefile',
            'src/automation/__init__.py',
            'src/automation/release.py',
        ):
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
                            'release.version.next',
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
                        'release.version.next',
                        f'PYTHON={sys.executable}',
                        argument,
                    ),
                    cwd=root,
                    capture_output=True,
                    text=True,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, '')

    def test_venv_reuses_successful_dependency_installation(self) -> None:
        """
        Reuse development dependencies and retry failed or stale installs.
        """
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repository = Path(__file__).resolve().parents[2]
        shutil.copyfile(repository / 'Makefile', root / 'Makefile')
        inputs = (
            'requirements-dev.txt',
            'requirements.txt',
            'pyproject.toml',
        )
        for name in inputs:
            (root / name).touch()
            os.utime(root / name, (1, 1))
        interpreter = root / '.venv/bin/python'
        interpreter.parent.mkdir(parents=True)
        interpreter.write_text(
            '#!/bin/sh\n'
            'case "$*" in\n'
            '  "-m pip install -r requirements-dev.txt")\n'
            '    echo install >> attempts\n'
            '    [ ! -f fail-install ] ;;\n'
            '  *) exit 0 ;;\n'
            'esac\n'
        )
        interpreter.chmod(0o755)
        marker = root / '.venv/.requirements-installed'
        attempts = root / 'attempts'

        def make(target: str, *, check: bool = True) -> subprocess.CompletedProcess:
            return subprocess.run(
                ('make', '--no-print-directory', target),
                cwd=root,
                capture_output=True,
                check=check,
            )

        make('test')
        self.assertTrue(marker.exists())
        self.assertEqual(attempts.read_text().splitlines(), ['install'])
        (root / 'src').mkdir()
        (root / 'src/example.py').write_text('value = 1\n')
        make('test')
        self.assertEqual(attempts.read_text().splitlines(), ['install'])
        for count, name in enumerate(inputs, start=2):
            os.utime(marker, (2, 2))
            os.utime(root / name, (3, 3))
            make('venv.ensure')
            self.assertEqual(len(attempts.read_text().splitlines()), count)
            make('venv.ensure')
            self.assertEqual(len(attempts.read_text().splitlines()), count)
            os.utime(root / name, (1, 1))

        make('venv.install')
        self.assertEqual(len(attempts.read_text().splitlines()), 5)
        (root / 'fail-install').touch()
        self.assertNotEqual(make('venv.install', check=False).returncode, 0)
        self.assertFalse(marker.exists())
        (root / 'fail-install').unlink()
        make('venv.ensure')
        self.assertTrue(marker.exists())
        self.assertEqual(len(attempts.read_text().splitlines()), 7)

        shutil.copy2(interpreter, root / 'python-template')
        interpreter.unlink()
        bootstrap = root / 'bootstrap'
        bootstrap.write_text(
            '#!/bin/sh\nmkdir -p "$3/bin"\ncp python-template "$3/bin/python"\n'
        )
        bootstrap.chmod(0o755)
        subprocess.run(
            (
                'make',
                '--no-print-directory',
                'venv.ensure',
                'BOOTSTRAP_PYTHON=./bootstrap',
            ),
            cwd=root,
            capture_output=True,
            check=True,
        )
        self.assertTrue(marker.exists())
        self.assertEqual(len(attempts.read_text().splitlines()), 8)

    def test_format_target_checks_or_formats_source(self) -> None:
        """
        Check-only mode rejects formatting differences without rewriting source.
        """
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        repository = Path(__file__).resolve().parents[2]
        shutil.copyfile(repository / 'Makefile', root / 'Makefile')
        (root / 'pyproject.toml').write_text('[tool.ruff]\n')
        source = root / 'src' / 'example.py'
        source.parent.mkdir()
        original = 'value=1\n'
        source.write_text(original)
        command = (
            'make',
            '--no-print-directory',
            '-o',
            'venv.ensure',
            'test.format',
            'TEST_FILES=',
            f'PYTHON={sys.executable}',
        )
        result = subprocess.run(
            (*command, 'FORMAT_CHECK_ONLY=1'),
            cwd=root,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(source.read_text(), original)
        subprocess.run(
            (*command, 'FORMAT_CHECK_ONLY=0'),
            cwd=root,
            capture_output=True,
            check=True,
        )
        self.assertEqual(source.read_text(), 'value = 1\n')
        subprocess.run(
            (*command, 'FORMAT_CHECK_ONLY=1'),
            cwd=root,
            capture_output=True,
            check=True,
        )
        self.assertEqual(source.read_text(), 'value = 1\n')

    def test_candidate_target_uses_local_release_preparation(self) -> None:
        """
        Candidate preparation invokes the local release command with its arguments.
        """
        root = self.release_repository()
        command = subprocess.check_output(
            (
                'make',
                '--no-print-directory',
                '-n',
                '-o',
                'venv.ensure',
                'release.candidate.prepare',
                f'PYTHON={sys.executable}',
                'VERSION_BUMP=minor',
                'VERSION_ARGS=--minimum-version 2.0.0',
            ),
            cwd=root,
            text=True,
        )
        self.assertIn(
            f'PYTHONPATH=src "{sys.executable}" -B -m automation.release '
            'prepare-candidate minor --minimum-version 2.0.0',
            command,
        )
        self.assertNotIn('automation.pull_request', command)
