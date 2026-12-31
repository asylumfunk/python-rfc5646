"""
Publish prepared reference data and release metadata through pull requests.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from contextlib import chdir
from dataclasses import asdict
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import NamedTuple

from automation.release import BRANCH_REF_FORMAT
from automation.release import CANDIDATE_BRANCH
from automation.release import CHANGELOG_PATH
from automation.release import CI_CHANGELOG_PATH
from automation.release import COMMIT_IDENTITY_LOG_FORMAT
from automation.release import DATA_REFRESH_BODY
from automation.release import DATA_REFRESH_BRANCH
from automation.release import DATA_REFRESH_MESSAGE
from automation.release import DEVELOPMENT_MERGE_MESSAGE_FORMAT
from automation.release import HOTFIX_BRANCH_PREFIX
from automation.release import MAIN_BRANCH
from automation.release import MERGE_COMMIT_SUBJECT_FORMAT
from automation.release import NOMINATION_BRANCH
from automation.release import PREPARATION_MESSAGE_FORMAT
from automation.release import PRODUCTION_BRANCH
from automation.release import PROJECT_METADATA_PATH
from automation.release import PULL_REQUEST_MERGE_REF_FORMAT
from automation.release import RECONCILE_BRANCH
from automation.release import RECONCILE_BRANCH_PREFIX
from automation.release import RECONCILE_PR_BODY
from automation.release import RELEASE_MERGE_MESSAGE_FORMAT
from automation.release import RELEASE_PR_TITLE_FORMAT
from automation.release import SYNC_BRANCH
from automation.release import SYNC_BRANCH_PREFIX
from automation.release import SYNC_PR_BODY
from automation.release import SYNC_PR_TITLE_SUFFIX_FORMAT
from automation.release import TAG_REF_FORMAT
from automation.release import TEST_WORKFLOW_TITLE_FORMAT
from automation.release import VERSION_TAG_FORMAT
from automation.release import ReleaseTransition
from automation.release import VersionBumpMode
from automation.release import classify_transition
from automation.release import format_tag_message
from automation.release import git_succeeds
from automation.release import git_text as git
from automation.release import is_release_published
from automation.release import parse_version
from automation.release import prepare_release_metadata
from automation.release import revision_version
from automation.release import validate_changelogs
from automation.release import validate_distributions
from automation.release import working_tree_version

BOT_EMAIL = '41898282+github-actions[bot]@users.noreply.github.com'
DATA_REFRESH_PATHS = ('src/rfc5646/data/', 'LICENSES/README.markdown')


class ReleaseEligibilityStatus(StrEnum):
    """
    Disposition of a candidate preparation request.
    """

    READY = 'ready'
    BLOCKED = 'blocked'
    RECOVER = 'recover'


class PullRequestCommand(StrEnum):
    """
    Commands accepted by the pull request automation CLI.
    """

    SUBMIT_DATA_REFRESH = 'submit-data-refresh'
    SUBMIT_CANDIDATE = 'submit-candidate'
    PREPARE_MERGE = 'prepare-merge'
    MERGE_PULL_REQUEST = 'merge-pull-request'
    SUBMIT_RELEASE_PRS = 'submit-release-prs'
    CHECK_RELEASE_ELIGIBILITY = 'check-release-eligibility'


class PullRequestState(StrEnum):
    """
    GitHub pull request states.
    """

    OPEN = 'open'
    CLOSED = 'closed'


class CollaboratorPermission(StrEnum):
    """
    GitHub collaborator permissions.
    """

    WRITE = 'write'
    ADMIN = 'admin'
    READ = 'read'
    TRIAGE = 'triage'
    MAINTAIN = 'maintain'
    NONE = 'none'


class WorkflowRunStatus(StrEnum):
    """
    GitHub workflow run statuses.
    """

    COMPLETED = 'completed'
    QUEUED = 'queued'
    IN_PROGRESS = 'in_progress'
    REQUESTED = 'requested'
    WAITING = 'waiting'
    PENDING = 'pending'


class WorkflowRunConclusion(StrEnum):
    """
    GitHub workflow run conclusions.
    """

    SUCCESS = 'success'
    FAILURE = 'failure'
    CANCELLED = 'cancelled'
    SKIPPED = 'skipped'
    NEUTRAL = 'neutral'
    TIMED_OUT = 'timed_out'
    ACTION_REQUIRED = 'action_required'
    STALE = 'stale'
    STARTUP_FAILURE = 'startup_failure'


class NominationEligibility(NamedTuple):
    """
    Nomination status and observed remote revision.
    """

    status: ReleaseEligibilityStatus
    previous: str


class HotfixEligibility(NamedTuple):
    """
    Observed hotfix revisions.
    """

    head: str
    production: str
    previous: str


@dataclass(frozen=True)
class SubmissionContext:
    """
    Pinned revisions for a candidate submission.
    """

    head: str
    production: str
    base: str
    target: str
    branch: str


class SubmissionEligibility(NamedTuple):
    """
    Eligibility status and pinned submission revisions.
    """

    status: ReleaseEligibilityStatus
    context: SubmissionContext


def require_environment(*names: str) -> None:
    """
    Reject missing or blank command configuration.
    """
    for name in names:
        if not os.environ.get(name, '').strip():
            raise ValueError(f'Set {name} to a non-blank value.')


def diff_is_empty(*args: str) -> bool:
    """
    Check whether a Git diff is empty.
    """
    return git_succeeds('diff', '--quiet', *args)


def submit_prepared_changes(operation: PullRequestCommand) -> None:
    """
    Compare prepared changes with the open PR and publish eligible updates.
    """
    require_environment('GH_REPO')
    if operation == PullRequestCommand.SUBMIT_CANDIDATE:
        hotfix = os.environ.get('HOTFIX_BRANCH', '')
        if hotfix:
            escalate_hotfix(hotfix)
        else:
            nominate_candidate()
        return
    require_environment('BASE_BRANCH')
    branch = DATA_REFRESH_BRANCH
    message = DATA_REFRESH_MESSAGE
    body = DATA_REFRESH_BODY
    paths = DATA_REFRESH_PATHS
    stage = ('add', '-u', '--', *paths)
    if not diff_is_empty('--cached'):
        raise ValueError('The pull request publisher requires an empty staging area.')
    unchanged = diff_is_empty('--', *paths)
    base = os.environ['BASE_BRANCH']
    previous = remote_branch_tip(branch)
    if unchanged and not previous:
        print('Prepared files are unchanged.')
        return
    existing_pr = find_open_pull_requests(branch, base)
    if existing_pr and not previous:
        raise ValueError('The open pull request has no remote branch.')
    if previous:
        base_tip = remote_branch_tip(base)
        git('fetch', '--no-tags', 'origin', previous, base_tip, remote=True)
        pending = not is_ancestor(previous, base_tip) and not diff_is_empty(
            base_tip, previous, '--', *paths
        )
        if unchanged or diff_is_empty(previous, '--', *paths):
            if pending:
                if remote_branch_tip(branch) != previous:
                    raise ValueError('Refresh branch changed. Retry submission.')
                ensure_pull_request(branch, base, message, body)
            return
    git(*stage)
    if diff_is_empty('--cached'):
        return
    commit_automation_changes(message)
    push_branch(branch, previous)
    ensure_pull_request(branch, base, message, body)


def is_ancestor(old: str, new: str) -> bool:
    """
    Check whether a revision is included in another revision.
    """
    return git_succeeds('merge-base', '--is-ancestor', old, new)


def remote_branch_tip(branch: str) -> str:
    """
    Resolve the remote branch tip, if present.
    """
    return git(
        'ls-remote',
        '--refs',
        'origin',
        BRANCH_REF_FORMAT.format(branch=branch),
        remote=True,
    ).split('\t')[0]


def push_branch(
    branch: str, previous: str | None = None, tag: str | None = None
) -> None:
    """
    Push HEAD, optionally comparing the remote tip and publishing a tag atomically.
    """
    ref = BRANCH_REF_FORMAT.format(branch=branch)
    options = []
    refs = [f'HEAD:{ref}']
    if tag is not None:
        options.append('--atomic')
        refs.append(TAG_REF_FORMAT.format(tag=tag))
    if previous is not None:
        options.append(f'--force-with-lease={ref}:{previous}')
    git('push', *options, 'origin', *refs, remote=True)


def create_pull_request(head: str, base: str, title: str, body: str) -> None:
    """
    Create a pull request on the configured repository.
    """
    subprocess.run(
        (
            'gh',
            'pr',
            'create',
            '--repo',
            os.environ['GH_REPO'],
            '--head',
            head,
            '--base',
            base,
            '--title',
            title,
            '--body',
            body,
        ),
        check=True,
    )


def ensure_pull_request(
    head: str,
    base: str,
    title: str,
    body: str | None = None,
    lookup: Callable[[str, str], dict | None] | None = None,
) -> None:
    """
    Reuse a pull request and resolve ambiguous creation failures.
    """
    lookup = lookup or find_open_pull_requests
    existing = lookup(head, base)
    if existing:
        update_pull_request_title(existing, title)
        return
    if body is None:
        body = title
    try:
        create_pull_request(head, base, title, body)
    except subprocess.CalledProcessError:
        existing = lookup(head, base)
        if not existing:
            raise
        update_pull_request_title(existing, title)


def update_pull_request_title(pr: dict, title: str) -> None:
    """
    Update only the title of an existing pull request when necessary.
    """
    if pr['title'] != title:
        subprocess.run(
            (
                'gh',
                'pr',
                'edit',
                str(pr['number']),
                '--repo',
                os.environ['GH_REPO'],
                '--title',
                title,
            ),
            check=True,
        )


def find_open_pull_requests(head: str, base: str) -> dict | None:
    """
    Find an open same-repository transition PR.
    """
    requests = json.loads(
        subprocess.check_output(
            (
                'gh',
                'pr',
                'list',
                '--repo',
                os.environ['GH_REPO'],
                '--head',
                head,
                '--base',
                base,
                '--state',
                PullRequestState.OPEN,
                '--json',
                'number,title,isCrossRepository',
                '--jq',
                '[.[] | select(.isCrossRepository == false)]',
            ),
            text=True,
        )
    )
    if requests:
        return requests[0]
    return None


def check_nomination_eligibility() -> NominationEligibility:
    """
    Determine whether to prepare, recover or defer a regular release candidate.
    """
    if not diff_is_empty('--cached'):
        raise ValueError('The pull request publisher requires an empty staging area.')
    production = remote_branch_tip(PRODUCTION_BRANCH)
    candidate = remote_branch_tip(CANDIDATE_BRANCH)
    if not production or not candidate:
        raise ValueError('Initialize release branches from the latest published tag.')
    git('fetch', 'origin', production, candidate, remote=True)
    if not is_ancestor(candidate, production):
        print('Preserving active release candidate.')
        return NominationEligibility(ReleaseEligibilityStatus.BLOCKED, '')
    previous = remote_branch_tip(NOMINATION_BRANCH)
    existing = find_open_pull_requests(NOMINATION_BRANCH, CANDIDATE_BRANCH)
    if existing:
        if previous:
            git('fetch', 'origin', previous, remote=True)
            update_pull_request_title(
                existing, release_pr_title(ReleaseTransition.NOMINATE, previous)
            )
        print('Preserving active nomination PR.')
        return NominationEligibility(ReleaseEligibilityStatus.BLOCKED, '')
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if not is_ancestor(previous, candidate):
            print('Recovering a previously prepared nomination.')
            return NominationEligibility(ReleaseEligibilityStatus.RECOVER, previous)
    if not is_ancestor(production, 'HEAD'):
        print('Waiting for production reconciliation before nomination.')
        return NominationEligibility(ReleaseEligibilityStatus.BLOCKED, previous)
    return NominationEligibility(ReleaseEligibilityStatus.READY, previous)


def check_hotfix_eligibility(hotfix: str) -> HotfixEligibility | None:
    """
    Check a hotfix independently of the current release candidate.
    """
    if not hotfix.startswith(HOTFIX_BRANCH_PREFIX):
        raise ValueError('Invalid hotfix branch.')
    if not diff_is_empty('--cached'):
        raise ValueError('The staging area must be empty.')
    head = git('rev-parse', 'HEAD')
    production = remote_branch_tip(PRODUCTION_BRANCH)
    if not production:
        raise ValueError('Initialize release branches from the latest published tag.')
    git('fetch', 'origin', production, remote=True)
    if not is_ancestor(production, head):
        print('Integrate current production before preparing the hotfix.')
        return None
    previous = remote_branch_tip(hotfix)
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if not is_ancestor(previous, head) and not is_generated_preparation(
            previous, head
        ):
            print('Include existing remote hotfix changes before preparation.')
            return None
    return HotfixEligibility(head, production, previous)


def is_generated_preparation(revision: str, parent: str) -> bool:
    """
    Recognize a metadata-only release preparation of the original checkout.
    """
    if len(parent.split()) != 1:
        return False
    author, committer, subject, parents = git(
        'show', '-s', COMMIT_IDENTITY_LOG_FORMAT, revision
    ).split('\n', 3)
    if parents != parent or (author, committer) not in (
        (BOT_EMAIL, BOT_EMAIL),
        automation_emails(),
    ):
        return False
    paths = set(git('diff', '--name-only', parent, revision).splitlines())
    if not paths or not paths <= {
        str(PROJECT_METADATA_PATH),
        str(CHANGELOG_PATH),
        str(CI_CHANGELOG_PATH),
    }:
        return False
    try:
        version = revision_version(revision)
    except (ValueError, subprocess.CalledProcessError):
        return False
    return subject == PREPARATION_MESSAGE_FORMAT.format(version=version)


def validate_candidate_metadata(production: str, ref: str | None = None) -> bool:
    """
    Check prospective release metadata against current production.
    """
    current = revision_version(production)
    if ref:
        value = revision_version(ref)
    else:
        value = working_tree_version()
    if value == current and ref is None:
        print('No version increase required.')
        return False
    if parse_version(value) <= parse_version(current):
        raise ValueError('Production version must increase.')
    root, ci = (
        git('show', f'{ref}:{path}') if ref else path.read_text()
        for path in (CHANGELOG_PATH, CI_CHANGELOG_PATH)
    )
    validate_changelogs(value, root, ci)
    if git(
        'ls-remote',
        '--refs',
        'origin',
        TAG_REF_FORMAT.format(tag=VERSION_TAG_FORMAT.format(version=value)),
        remote=True,
    ):
        raise ValueError('Release tag already exists.')
    return True


PREPARATION_RECORD_PATH = Path('var/release/prepared.json')


def capture_submission_context(branch: str) -> SubmissionContext:
    """
    Pin source, production and destination revisions.
    """
    if branch == NOMINATION_BRANCH:
        base = CANDIDATE_BRANCH
    else:
        base = PRODUCTION_BRANCH
    context = SubmissionContext(
        head=git('rev-parse', 'HEAD'),
        production=remote_branch_tip(PRODUCTION_BRANCH),
        base=remote_branch_tip(base),
        target=remote_branch_tip(branch),
        branch=branch,
    )
    return context


def check_release_eligibility(branch: str) -> SubmissionEligibility:
    """
    Determine eligibility using a stable set of observed remote revisions.
    """
    require_environment('GH_REPO')
    context = capture_submission_context(branch)
    if branch == NOMINATION_BRANCH:
        status, previous = check_nomination_eligibility()
        if status != ReleaseEligibilityStatus.BLOCKED and previous != context.target:
            raise ValueError('Nomination revisions changed. Retry preparation.')
    else:
        revisions = check_hotfix_eligibility(branch)
        if revisions:
            status = ReleaseEligibilityStatus.READY
        else:
            status = ReleaseEligibilityStatus.BLOCKED
        if (
            revisions
            and context.target
            and (
                is_generated_preparation(context.target, context.head)
                or (
                    context.head == context.target
                    and is_generated_preparation(
                        context.target,
                        git('show', '-s', '--format=%P', context.target),
                    )
                )
            )
        ):
            if validate_candidate_metadata(context.production, context.target):
                status = ReleaseEligibilityStatus.RECOVER
        if revisions and revisions != HotfixEligibility(
            context.head,
            context.production,
            context.target,
        ):
            raise ValueError('Hotfix revisions changed. Retry preparation.')
    if capture_submission_context(branch) != context:
        raise ValueError('Release revisions changed. Retry preparation.')
    return SubmissionEligibility(status, context)


def verify_expected_revisions(
    context: SubmissionContext, previous: SubmissionContext | None = None
) -> None:
    """
    Reject revisions that differ from preflight.
    """
    for key in ('head', 'production', 'base', 'target'):
        expected = os.environ.get(f'EXPECTED_{key.upper()}')
        if (
            expected is not None
            and expected != getattr(context, key)
            and (previous is None or expected != getattr(previous, key))
        ):
            raise ValueError(
                'Release revisions changed since preflight. Retry preparation.'
            )
    expected = os.environ.get('EXPECTED_HOTFIX')
    if (
        expected is not None
        and expected != context.target
        and (previous is None or expected != previous.target)
    ):
        raise ValueError('Hotfix revisions changed since preflight. Retry preparation.')


def working_tree_fingerprint() -> str:
    """
    Identify tracked working-tree changes without staging them.
    """
    digest = hashlib.sha256(
        subprocess.check_output(('git', 'diff', '--binary', 'HEAD', '--'))
    )
    for path in (PROJECT_METADATA_PATH, CHANGELOG_PATH, CI_CHANGELOG_PATH):
        if path.exists():
            digest.update(b'present')
            digest.update(hashlib.sha256(path.read_bytes()).digest())
        else:
            digest.update(b'missing')
    return digest.hexdigest()


def prepare_candidate(mode: VersionBumpMode, minimum: str | None = None) -> None:
    """
    Validate an immutable commit while preserving the original checkout.
    """
    require_environment('GH_REPO')
    PREPARATION_RECORD_PATH.unlink(missing_ok=True)
    branch = os.environ.get('HOTFIX_BRANCH') or NOMINATION_BRANCH
    status, context = check_release_eligibility(branch)
    verify_expected_revisions(context)
    if status == ReleaseEligibilityStatus.BLOCKED:
        return
    fingerprint = working_tree_fingerprint()
    commit = ''
    production = context.production
    if status == ReleaseEligibilityStatus.RECOVER:
        commit = context.target
    else:
        originals = {
            path: path.read_bytes() if path.exists() else None
            for path in (PROJECT_METADATA_PATH, CHANGELOG_PATH, CI_CHANGELOG_PATH)
        }
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory) / 'candidate'
            git('worktree', 'add', '--detach', str(checkout), context.head)
            try:
                with chdir(checkout):
                    for path, content in originals.items():
                        if content is None:
                            path.unlink(missing_ok=True)
                        else:
                            path.parent.mkdir(parents=True, exist_ok=True)
                            path.write_bytes(content)
                    prepare_release_metadata(mode, minimum)
                    if validate_candidate_metadata(production):
                        if not diff_is_empty(
                            '--',
                            str(PROJECT_METADATA_PATH),
                            str(CHANGELOG_PATH),
                            str(CI_CHANGELOG_PATH),
                        ):
                            git(
                                'add',
                                '--',
                                str(PROJECT_METADATA_PATH),
                                str(CHANGELOG_PATH),
                                str(CI_CHANGELOG_PATH),
                            )
                            commit_automation_changes(
                                PREPARATION_MESSAGE_FORMAT.format(
                                    version=working_tree_version()
                                )
                            )
                        commit = git('rev-parse', 'HEAD')
            finally:
                git('worktree', 'remove', '--force', str(checkout))
    if commit:
        validate_candidate_metadata(production, commit)
        validate_distributions(revision_version(commit), commit)
    if (
        capture_submission_context(branch) != context
        or working_tree_fingerprint() != fingerprint
    ):
        raise ValueError('Release inputs changed during preparation.')
    PREPARATION_RECORD_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode='w', dir=PREPARATION_RECORD_PATH.parent, delete=False
    ) as stream:
        json.dump(
            {
                'context': asdict(context),
                'fingerprint': fingerprint,
                'commit': commit,
            },
            stream,
        )
        temporary = Path(stream.name)
    temporary.replace(PREPARATION_RECORD_PATH)


def release_pr_title(transition: ReleaseTransition, revision: str) -> str:
    """
    Format the release PR title using the pinned revision.
    """
    return RELEASE_PR_TITLE_FORMAT.format(
        transition=transition, version=revision_version(revision)
    )


def submit_candidate(branch: str) -> None:
    """
    Publish only the validated commit under the existing branch lease.
    """
    status, context = check_release_eligibility(branch)
    if status == ReleaseEligibilityStatus.BLOCKED:
        return
    record = None
    if PREPARATION_RECORD_PATH.exists():
        record = json.loads(PREPARATION_RECORD_PATH.read_text())
    previous = context.target
    if record and record['context'] == asdict(context):
        verify_expected_revisions(context)
        if record['fingerprint'] != working_tree_fingerprint():
            raise ValueError(
                'Working tree changed since validation. Retry preparation.'
            )
        commit = record['commit']
        if not commit:
            print('No version increase required.')
            return
    elif (
        record
        and previous
        and record['commit'] == previous
        and status == ReleaseEligibilityStatus.RECOVER
    ):
        # A successful push followed by failed PR creation advances the target.
        original = SubmissionContext(**record['context'])
        if any(
            getattr(original, key) != getattr(context, key)
            for key in ('branch', 'production', 'base', 'head')
        ):
            raise ValueError('Release revisions changed since preparation.')
        verify_expected_revisions(context, original)
        if record['fingerprint'] != working_tree_fingerprint():
            raise ValueError(
                'Working tree changed since validation. Retry preparation.'
            )
        commit = previous
    elif (
        not record
        and previous
        and (status == ReleaseEligibilityStatus.RECOVER or context.head == previous)
    ):
        verify_expected_revisions(context)
        commit = previous
        validate_candidate_metadata(context.production, commit)
        validate_distributions(revision_version(commit), commit)
    else:
        verify_expected_revisions(context)
        raise ValueError('Missing or stale preparation. Run release.candidate.prepare.')
    validate_candidate_metadata(context.production, commit)
    if capture_submission_context(branch) != context:
        raise ValueError('Release revisions changed before submission.')
    if commit != previous:
        target_ref = BRANCH_REF_FORMAT.format(branch=branch)
        git(
            'push',
            f'--force-with-lease={target_ref}:{previous}',
            'origin',
            f'{commit}:{target_ref}',
            remote=True,
        )
    if branch == NOMINATION_BRANCH:
        base = CANDIDATE_BRANCH
        transition = ReleaseTransition.NOMINATE
    else:
        base = PRODUCTION_BRANCH
        transition = ReleaseTransition.ESCALATE
    if (
        remote_branch_tip(branch) != commit
        or remote_branch_tip(PRODUCTION_BRANCH) != context.production
        or remote_branch_tip(base) != context.base
    ):
        raise ValueError('Release revisions changed before pull request creation.')
    ensure_pull_request(
        branch,
        base,
        release_pr_title(transition, commit),
        transition.capitalize(),
    )


def escalate_hotfix(hotfix: str) -> None:
    """
    Submit an immutable hotfix candidate.
    """
    submit_candidate(hotfix)


def report_release_eligibility() -> None:
    """
    Report pinned release revisions for preparation and submission.
    """
    require_environment('GH_REPO')
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        require_environment('GITHUB_OUTPUT')
    status, context = check_release_eligibility(
        os.environ.get('HOTFIX_BRANCH') or NOMINATION_BRANCH
    )
    report = f'status={status}\n'
    for key, value in asdict(context).items():
        report += f'{key}={value}\n'
    print(report, end='')
    output = os.environ.get('GITHUB_OUTPUT')
    if output and output.strip():
        with Path(output).open('a') as stream:
            stream.write(report)


def nominate_candidate() -> None:
    """
    Submit an immutable regular candidate.
    """
    submit_candidate(NOMINATION_BRANCH)


def automation_emails() -> tuple[str, str]:
    """
    Resolve the author and committer emails used for generated commits.
    """
    identity = automation_identity()
    if identity:
        email = identity[-1].removeprefix('user.email=')
        return email, email
    return (
        git('var', 'GIT_AUTHOR_IDENT').rpartition('<')[2].partition('>')[0],
        git('var', 'GIT_COMMITTER_IDENT').rpartition('<')[2].partition('>')[0],
    )


def automation_identity() -> tuple[str, ...]:
    """
    Resolve the authenticated MERGE_TOKEN owner for CI commits.
    """
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        return ()
    user = github_api('user')
    return (
        '-c',
        f'user.name={user["login"]}',
        '-c',
        f'user.email={user["id"]}+{user["login"]}@users.noreply.github.com',
    )


def commit_automation_changes(message: str) -> None:
    """
    Commit automation changes using the applicable Git identity.
    """
    git(*automation_identity(), 'commit', '-m', message)


def verify_transition(pr: dict, merge: str) -> None:
    """
    Ensure promotion and hotfixes contain the current production revision.
    """
    kind = classify_transition(pr)
    if kind is None:
        raise ValueError('Invalid release transition.')
    if kind is ReleaseTransition.DEVELOPMENT:
        return
    production = remote_branch_tip(PRODUCTION_BRANCH)
    git('fetch', 'origin', production, remote=True)
    if kind is not ReleaseTransition.NOMINATE and not is_ancestor(
        production, pr['head']['sha']
    ):
        raise ValueError('Integrate current production before merging this release PR.')
    if pr['head']['ref'].startswith(
        (SYNC_BRANCH_PREFIX, RECONCILE_BRANCH_PREFIX)
    ) and not is_ancestor(pr['base']['sha'], pr['head']['sha']):
        raise ValueError('Refresh the integration PR from the current destination.')
    if kind in (
        ReleaseTransition.RECONCILE,
        ReleaseTransition.SYNCHRONIZE,
    ) and not is_release_published(production):
        raise ValueError(
            'Production publication on PyPI is incomplete. Retry after publication.'
        )
    if kind is ReleaseTransition.NOMINATE:
        validate_candidate_metadata(production, pr['head']['sha'])
    if pr['base']['ref'] == PRODUCTION_BRANCH:
        validate_candidate_metadata(production, merge)


def require_clean_worktree() -> None:
    """
    Protect local changes before reconciliation uses the checkout.
    """
    if git('--no-optional-locks', 'status', '--porcelain=v1', '--untracked-files=all'):
        raise ValueError(
            'Reconciliation requires a clean working tree. '
            'Commit or stash changes (git stash -u) before retrying.'
        )


def submit_release_pull_requests() -> None:
    """
    Open eligible production integration and promotion pull requests.
    """
    require_environment('GH_REPO')
    require_clean_worktree()
    production = remote_branch_tip(PRODUCTION_BRANCH)
    candidate = remote_branch_tip(CANDIDATE_BRANCH)
    main = remote_branch_tip(MAIN_BRANCH)
    if not all((production, candidate, main)):
        return
    git('fetch', 'origin', production, candidate, main, remote=True)
    reconciliation = not is_ancestor(production, main)
    active_candidate = not is_ancestor(candidate, production)
    synchronize = active_candidate and not is_ancestor(production, candidate)
    if reconciliation or synchronize:
        if is_release_published(production):
            if reconciliation:
                integrate_production(production, main, MAIN_BRANCH)
            if synchronize:
                integrate_production(production, candidate, CANDIDATE_BRANCH)
        else:
            print(
                'Deferring production integration until PyPI publication is complete.'
            )
    if active_candidate and not synchronize:
        ensure_pull_request(
            CANDIDATE_BRANCH,
            PRODUCTION_BRANCH,
            release_pr_title(ReleaseTransition.PROMOTE, candidate),
            ReleaseTransition.PROMOTE.capitalize(),
        )


def find_integration_pull_requests(branch: str) -> list[dict]:
    """
    List open same-repository integration PRs targeting a destination.
    """
    repository = os.environ['GH_REPO']
    pages = json.loads(
        subprocess.check_output(
            (
                'gh',
                'api',
                '--paginate',
                '--slurp',
                f'repos/{repository}/pulls?state=open&base={branch}&per_page=100',
            ),
            text=True,
        )
    )
    return [
        pr
        for page in pages
        for pr in page
        if (pr['head'].get('repo') or {}).get('full_name') == repository
        and classify_transition(pr)
        in (ReleaseTransition.RECONCILE, ReleaseTransition.SYNCHRONIZE)
    ]


def check_integration_pull_request(branch: str, name: str) -> dict | None:
    """
    Check for an existing integration, deferring legacy or competing PRs.
    """
    existing = find_integration_pull_requests(branch)
    if len(existing) > 1 or (existing and existing[0]['head']['ref'] != name):
        numbers = ', '.join(f'#{pr["number"]}' for pr in existing)
        raise ValueError(
            f'Finish or close existing integration PRs into {branch}: {numbers}.'
        )
    if existing:
        return existing[0]
    return None


def is_generated_integration(revision: str) -> bool:
    """
    Recognize an automation-created integration merge without manual edits.
    """
    author, committer, subject, parents = git(
        'show', '-s', COMMIT_IDENTITY_LOG_FORMAT, revision
    ).split('\n', 3)
    if (author, committer) not in ((BOT_EMAIL, BOT_EMAIL), automation_emails()) or len(
        parents.split()
    ) != 2:
        return False
    return subject in (
        release_pr_title(ReleaseTransition.SYNCHRONIZE, revision),
        release_pr_title(ReleaseTransition.RECONCILE, revision),
    )


def integrate_production(production: str, target: str, branch: str) -> None:
    """
    Reuse the destination's integration PR and preserve manual changes.
    """
    from automation.release import reconcile_release_metadata

    require_clean_worktree()
    if branch == CANDIDATE_BRANCH:
        name = SYNC_BRANCH
        transition = ReleaseTransition.SYNCHRONIZE
    else:
        name = RECONCILE_BRANCH
        transition = ReleaseTransition.RECONCILE
    check_integration_pull_request(branch, name)
    previous = remote_branch_tip(name)
    refresh = True
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if is_ancestor(production, previous) and is_ancestor(target, previous):
            refresh = False
        elif not is_ancestor(previous, target) and not is_generated_integration(
            previous
        ):
            raise ValueError(
                f'Preserving manual changes on {name}. '
                'Refresh the existing PR manually.'
            )
    if refresh:
        require_clean_worktree()
        git('checkout', '--detach', target)
        result = subprocess.run(
            (
                'git',
                *automation_identity(),
                'merge',
                '--no-commit',
                '--no-ff',
                production,
            ),
            check=False,
        )
        conflicts = git('diff', '--name-only', '--diff-filter=U').splitlines()
        if result.returncode and (
            not conflicts
            or set(conflicts)
            - {str(PROJECT_METADATA_PATH), str(CHANGELOG_PATH), str(CI_CHANGELOG_PATH)}
        ):
            git('merge', '--abort')
            raise ValueError(
                f'Resolve application conflicts in the PR from {name} into {branch}.'
            )
        try:
            reconcile_release_metadata(production, target, branch == CANDIDATE_BRANCH)
            git(
                'add',
                '--',
                str(PROJECT_METADATA_PATH),
                str(CHANGELOG_PATH),
                str(CI_CHANGELOG_PATH),
            )
            commit_automation_changes(
                RELEASE_PR_TITLE_FORMAT.format(
                    transition=transition, version=working_tree_version()
                )
            )
        except (ValueError, OSError, subprocess.CalledProcessError):
            git('merge', '--abort')
            raise
    if (
        remote_branch_tip(PRODUCTION_BRANCH) != production
        or remote_branch_tip(branch) != target
    ):
        raise ValueError('Production or destination changed. Retry reconciliation.')
    if refresh:
        push_branch(name, previous)
    if branch == CANDIDATE_BRANCH:
        if refresh:
            revision = git('rev-parse', 'HEAD')
        else:
            revision = previous
        title = release_pr_title(ReleaseTransition.SYNCHRONIZE, revision)
        title += SYNC_PR_TITLE_SUFFIX_FORMAT.format(
            version=revision_version(production)
        )
        body = SYNC_PR_BODY
    else:
        title = release_pr_title(ReleaseTransition.RECONCILE, production)
        body = RECONCILE_PR_BODY
    ensure_pull_request(
        name,
        branch,
        title,
        body,
        lookup=lambda head, base: check_integration_pull_request(base, head),
    )


def github_api(path: str) -> dict:
    """
    Read a GitHub API resource.
    """
    return json.loads(subprocess.check_output(('gh', 'api', path), text=True))


def get_approved_pull_request(event: dict) -> dict | None:
    """
    Resolve an authorized rocket comment to an eligible pull request.
    """
    if not event.get('issue', {}).get('pull_request') or event['comment'][
        'body'
    ].strip() not in ('🚀', ':rocket:'):
        return None
    repo = os.environ['GH_REPO']
    actor = event['comment']['user']['login']
    permission = github_api(f'repos/{repo}/collaborators/{actor}/permission')
    if permission['permission'] not in (
        CollaboratorPermission.WRITE,
        CollaboratorPermission.ADMIN,
    ):
        return None
    number = event['issue']['number']
    pr = github_api(f'repos/{repo}/pulls/{number}')
    head_repository = pr.get('head', {}).get('repo')
    kind = classify_transition(pr)
    if (
        not head_repository
        or pr['state'] != PullRequestState.OPEN
        or pr['draft']
        or kind is None
        or (
            kind is not ReleaseTransition.DEVELOPMENT
            and head_repository.get('full_name') != repo
        )
    ):
        return None
    return pr


def fetch_proposed_merge(
    number: int, base: str, head: str, expected: str | None = None
) -> str:
    """
    Fetch a proposed merge and verify its revision and parents.
    """
    git(
        'fetch',
        'origin',
        PULL_REQUEST_MERGE_REF_FORMAT.format(number=number),
        remote=True,
    )
    merge = git('rev-parse', 'FETCH_HEAD')
    if expected is not None and merge != expected:
        raise ValueError('The proposed merge changed.')
    if git('show', '-s', '--format=%P', merge) != f'{base} {head}':
        if expected is not None:
            raise ValueError('Unexpected merge parents.')
        raise ValueError('The proposed merge changed. Post a new rocket comment.')
    return merge


def prepare_merge(event: dict) -> None:
    """
    Pin the proposed merge and reuse a matching test run when available.
    """
    require_environment('GH_REPO', 'GITHUB_OUTPUT')
    pr = get_approved_pull_request(event)
    if pr is None:
        return
    number = pr['number']
    base = pr['base']['sha']
    head = pr['head']['sha']
    merge = fetch_proposed_merge(number, base, head)
    verify_transition(pr, merge)
    repo = os.environ['GH_REPO']
    # Only reuse runs whose workflow definition matches the trusted base.
    matching = None
    if diff_is_empty(base, merge, '--', '.github/workflows/test.yml'):
        runs = github_api(
            f'repos/{repo}/actions/workflows/test.yml/runs'
            f'?event=pull_request&head_sha={head}&per_page=100'
        )['workflow_runs']
        matching = next(
            (
                run
                for run in runs
                if run['display_title']
                == TEST_WORKFLOW_TITLE_FORMAT.format(merge=merge)
            ),
            None,
        )
    if matching:
        deadline = time.monotonic() + 3600
        while matching['status'] != WorkflowRunStatus.COMPLETED:
            if time.monotonic() >= deadline:
                raise ValueError('Timed out waiting for tests.')
            time.sleep(15)
            matching = github_api(f'repos/{repo}/actions/runs/{matching["id"]}')
        if matching['conclusion'] != WorkflowRunConclusion.SUCCESS:
            raise ValueError('Pull request tests did not pass.')
    validate_release = classify_transition(pr) in (
        ReleaseTransition.NOMINATE,
        ReleaseTransition.ESCALATE,
    )
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
        output.write(
            f'eligible=true\nbase={base}\nhead={head}\nmerge={merge}\n'
            f'reuse={str(bool(matching)).lower()}\n'
            f'validate_release={str(validate_release).lower()}\n'
        )


def merge_pull_request(event: dict) -> None:
    """
    Merge the approved revision and publish the tested tree.
    """
    require_environment('GH_REPO', 'TESTED_BASE', 'TESTED_HEAD', 'TESTED_MERGE')
    pr = get_approved_pull_request(event)
    if pr is None:
        raise ValueError('The pull request is no longer eligible.')
    base = os.environ['TESTED_BASE']
    head = os.environ['TESTED_HEAD']
    merge = os.environ['TESTED_MERGE']
    number = pr['number']
    branch = pr['base']['ref']
    if (pr['base']['sha'], pr['head']['sha']) != (base, head):
        raise ValueError('The pull request changed. Post a new rocket comment.')
    fetch_proposed_merge(number, base, head, merge)
    verify_transition(pr, merge)
    subjects = git('log', f'{base}..{head}', MERGE_COMMIT_SUBJECT_FORMAT)
    message = DEVELOPMENT_MERGE_MESSAGE_FORMAT.format(
        number=number, branch=pr['head']['ref'], subjects=subjects
    )
    kind = classify_transition(pr)
    if kind is not ReleaseTransition.DEVELOPMENT:
        if kind is ReleaseTransition.RECONCILE:
            revision = remote_branch_tip(PRODUCTION_BRANCH)
        else:
            revision = merge
        message = RELEASE_MERGE_MESSAGE_FORMAT.format(
            number=number,
            transition=kind,
            version=revision_version(revision),
            subjects=subjects,
        )
    identity = automation_identity()
    merge_identity = ()
    if identity:
        committer = event['comment']['user']
        merge_identity = (
            '-c',
            identity[1].replace('user.name=', 'author.name=', 1),
            '-c',
            identity[3].replace('user.email=', 'author.email=', 1),
            '-c',
            f'committer.name={committer["login"]}',
            '-c',
            f'committer.email={committer["id"]}+{committer["login"]}@users.noreply.github.com',
        )
    git('checkout', '--detach', base)
    git(
        *merge_identity,
        '-c',
        'core.hooksPath=/dev/null',
        'merge',
        '--no-ff',
        '-m',
        message,
        head,
    )
    if git('rev-parse', 'HEAD^{tree}') != git('rev-parse', f'{merge}^{{tree}}'):
        raise ValueError('The merge does not match the tested tree.')
    current = get_approved_pull_request(event)
    if current is None or (current['base']['sha'], current['head']['sha']) != (
        base,
        head,
    ):
        raise ValueError('The pull request changed before publication.')
    verify_transition(pr, merge)
    if branch == PRODUCTION_BRANCH:
        tag = VERSION_TAG_FORMAT.format(version=revision_version('HEAD'))
        git(
            *identity,
            'tag',
            '-a',
            tag,
            '-m',
            format_tag_message(tag),
            '--cleanup=verbatim',
        )
        push_branch(branch, base, tag)
    else:
        push_branch(branch, base)
        if branch == CANDIDATE_BRANCH:
            submit_release_pull_requests()


def main() -> None:
    """
    Publish an explicitly selected type of prepared change.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument(
        'operation',
        type=PullRequestCommand,
        choices=PullRequestCommand,
    )
    try:
        operation = parser.parse_args().operation
        if operation in (
            PullRequestCommand.PREPARE_MERGE,
            PullRequestCommand.MERGE_PULL_REQUEST,
        ):
            require_environment('GH_REPO', 'GITHUB_EVENT_PATH')
            if operation == PullRequestCommand.PREPARE_MERGE:
                require_environment('GITHUB_OUTPUT')
            else:
                require_environment('TESTED_BASE', 'TESTED_HEAD', 'TESTED_MERGE')
            event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
            if operation == PullRequestCommand.PREPARE_MERGE:
                prepare_merge(event)
            else:
                merge_pull_request(event)
        elif operation == PullRequestCommand.SUBMIT_RELEASE_PRS:
            submit_release_pull_requests()
        elif operation == PullRequestCommand.CHECK_RELEASE_ELIGIBILITY:
            report_release_eligibility()
        else:
            submit_prepared_changes(operation)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
