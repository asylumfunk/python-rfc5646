"""
Publish prepared reference data and release metadata through pull requests.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict
from dataclasses import dataclass
from dataclasses import replace
from enum import StrEnum
from pathlib import Path
from typing import NamedTuple

from automation import git
from automation import github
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
from automation.release import TEST_WORKFLOW_TITLE_FORMAT
from automation.release import VERSION_TAG_FORMAT
from automation.release import ReleaseTransition
from automation.release import VersionBumpMode
from automation.release import classify_transition
from automation.release import format_tag_message
from automation.release import is_release_published
from automation.release import parse_version
from automation.release import prepare_release_metadata
from automation.release import revision_version
from automation.release import validate_changelogs
from automation.release import validate_distributions
from automation.release import working_tree_version

METADATA_PATHS = (
    str(PROJECT_METADATA_PATH),
    str(CHANGELOG_PATH),
    str(CI_CHANGELOG_PATH),
)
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

    Attributes:
        status: Whether to prepare, recover an existing push or defer.
        context: Revisions observed at the current checkout.
        source: Original preflight HEAD before any generated preparation.
    """

    status: ReleaseEligibilityStatus
    context: SubmissionContext
    source: str


def require_environment(*names: str) -> None:
    """
    Reject missing or blank command configuration.
    """
    for name in names:
        if not os.environ.get(name, '').strip():
            raise ValueError(f'Set {name} to a non-blank value.')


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
    if not git.diff_is_empty('--cached'):
        raise ValueError('The pull request publisher requires an empty staging area.')
    unchanged = git.diff_is_empty('--', *paths)
    base = os.environ['BASE_BRANCH']
    previous = git.remote_branch_tip(branch)
    if unchanged and not previous:
        print('Prepared files are unchanged.')
        return
    existing_pr = github.find_open_pull_request(branch, base)
    if existing_pr is not None and not previous:
        raise ValueError('The open pull request has no remote branch.')
    if previous:
        base_tip = git.remote_branch_tip(base)
        git.run_bytes('fetch', '--no-tags', 'origin', previous, base_tip, remote=True)
        pending = not git.is_ancestor(previous, base_tip) and not git.diff_is_empty(
            base_tip, previous, '--', *paths
        )
        if unchanged or git.diff_is_empty(previous, '--', *paths):
            if pending:
                if git.remote_branch_tip(branch) != previous:
                    raise ValueError('Refresh branch changed. Retry submission.')
                github.ensure_pull_request(branch, base, message, body)
            return
    git.run_bytes(*stage)
    if git.diff_is_empty('--cached'):
        return
    commit_automation_changes(message)
    git.push_branch(branch, previous)
    github.ensure_pull_request(branch, base, message, body)


def check_nomination_eligibility() -> NominationEligibility:
    """
    Determine whether to prepare, recover or defer a regular release candidate.
    """
    if not git.diff_is_empty('--cached'):
        raise ValueError('The pull request publisher requires an empty staging area.')
    production = git.remote_branch_tip(PRODUCTION_BRANCH)
    candidate = git.remote_branch_tip(CANDIDATE_BRANCH)
    if not production or not candidate:
        raise ValueError('Initialize release branches from the latest published tag.')
    git.run_bytes('fetch', 'origin', production, candidate, remote=True)
    if not git.is_ancestor(candidate, production):
        print('Preserving active release candidate.')
        return NominationEligibility(ReleaseEligibilityStatus.BLOCKED, '')
    previous = git.remote_branch_tip(NOMINATION_BRANCH)
    existing = github.find_open_pull_request(NOMINATION_BRANCH, CANDIDATE_BRANCH)
    if existing is not None:
        if previous:
            git.run_bytes('fetch', 'origin', previous, remote=True)
            github.update_pull_request_title(
                existing, release_pr_title(ReleaseTransition.NOMINATE, previous)
            )
        print('Preserving active nomination PR.')
        return NominationEligibility(ReleaseEligibilityStatus.BLOCKED, '')
    if previous:
        git.run_bytes('fetch', 'origin', previous, remote=True)
        if not git.is_ancestor(previous, candidate):
            print('Recovering a previously prepared nomination.')
            return NominationEligibility(ReleaseEligibilityStatus.RECOVER, previous)
    if not git.is_ancestor(production, 'HEAD'):
        print('Waiting for production reconciliation before nomination.')
        return NominationEligibility(ReleaseEligibilityStatus.BLOCKED, previous)
    return NominationEligibility(ReleaseEligibilityStatus.READY, previous)


def check_hotfix_eligibility(hotfix: str) -> HotfixEligibility | None:
    """
    Check a hotfix independently of the current release candidate.
    """
    if not hotfix.startswith(HOTFIX_BRANCH_PREFIX):
        raise ValueError('Invalid hotfix branch.')
    if not git.diff_is_empty('--cached'):
        raise ValueError('The staging area must be empty.')
    head = git.read_revision('rev-parse', 'HEAD')
    production = git.remote_branch_tip(PRODUCTION_BRANCH)
    if not production:
        raise ValueError('Initialize release branches from the latest published tag.')
    git.run_bytes('fetch', 'origin', production, remote=True)
    if not git.is_ancestor(production, head):
        print('Integrate current production before preparing the hotfix.')
        return None
    previous = git.remote_branch_tip(hotfix)
    if previous:
        git.run_bytes('fetch', 'origin', previous, remote=True)
        if not git.is_ancestor(previous, head) and not is_generated_preparation(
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
    author, committer, subject, parents = (
        git.read_text('show', '-s', COMMIT_IDENTITY_LOG_FORMAT, revision)
        .removesuffix('\n')
        .split('\n', 3)
    )
    if parents != parent:
        return False
    if not subject.startswith(PREPARATION_MESSAGE_FORMAT.partition('{')[0]):
        return False
    if (author, committer) not in (
        (BOT_EMAIL, BOT_EMAIL),
        automation_emails(),
    ):
        return False
    paths = set(git.read_text('diff', '--name-only', parent, revision).splitlines())
    if not paths or not paths.issubset(METADATA_PATHS):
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
        git.read_text('show', f'{ref}:{path}') if ref else path.read_text()
        for path in (CHANGELOG_PATH, CI_CHANGELOG_PATH)
    )
    validate_changelogs(value, root, ci)
    if git.read_text(
        'ls-remote',
        '--refs',
        'origin',
        git.TAG_REF_FORMAT.format(tag=VERSION_TAG_FORMAT.format(version=value)),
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
        head=git.read_revision('rev-parse', 'HEAD'),
        production=git.remote_branch_tip(PRODUCTION_BRANCH),
        base=git.remote_branch_tip(base),
        target=git.remote_branch_tip(branch),
        branch=branch,
    )
    return context


def candidate_source(context: SubmissionContext) -> str:
    """
    Identify the source commit before a generated preparation.

    Args:
        context: Current checkout and observed remote revisions.

    Returns:
        The original source for a recognized preparation, otherwise HEAD.
    """
    parent = git.read_revision('show', '-s', '--format=%P', context.head)
    if is_generated_preparation(context.head, parent):
        return parent
    return context.head


def require_nomination_source(source: str) -> None:
    """
    Check a nomination against the current main branch on origin.

    Args:
        source: Original preflight revision before the metadata commit.

    Raises:
        ValueError: The source differs from the published main revision.
    """
    if git.remote_branch_tip(MAIN_BRANCH) != source:
        raise ValueError('Start release/prepare from the current origin/main.')


def check_release_eligibility(branch: str) -> SubmissionEligibility:
    """
    Determine eligibility using a stable set of observed remote revisions.
    """
    require_environment('GH_REPO')
    require_release_branch(branch)
    context = capture_submission_context(branch)
    source = candidate_source(context)
    if branch == NOMINATION_BRANCH:
        if context.head != context.target:
            require_nomination_source(source)
        status, previous = check_nomination_eligibility()
        if status == ReleaseEligibilityStatus.READY and context.head == context.target:
            require_nomination_source(source)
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
                or (context.head == context.target and source != context.head)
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
    return SubmissionEligibility(status, context, source)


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


def prepare_candidate(mode: VersionBumpMode, minimum: str | None = None) -> None:
    """
    Commit release metadata on the selected branch and validate that commit.

    Args:
        mode: Version increment requested for a new preparation.
        minimum: Optional minimum release version.

    Raises:
        ValueError: The checkout, release inputs or generated metadata are
            invalid. Failed preparations remain available for inspection.
    """
    branch = os.environ.get('HOTFIX_BRANCH') or NOMINATION_BRANCH
    status, context, source = check_release_eligibility(branch)
    verify_expected_revisions(replace(context, head=source))
    if status == ReleaseEligibilityStatus.BLOCKED:
        return
    require_release_branch(branch)
    PREPARATION_RECORD_PATH.unlink(missing_ok=True)
    if status == ReleaseEligibilityStatus.RECOVER:
        commit = context.target
    elif context.head != source:
        # Retry validation of a previous attempt without another version bump.
        commit = context.head
    else:
        prepare_release_metadata(mode, minimum)
        commit = ''
        if validate_candidate_metadata(context.production):
            if not git.diff_is_empty('--', *METADATA_PATHS):
                git.run_bytes('add', '--', *METADATA_PATHS)
                commit_automation_changes(
                    PREPARATION_MESSAGE_FORMAT.format(version=working_tree_version())
                )
            commit = git.read_revision('rev-parse', 'HEAD')
            context = replace(context, head=commit)
    if commit:
        validate_candidate_metadata(context.production, commit)
        validate_distributions(revision_version(commit), commit)
    require_release_branch(branch)
    if capture_submission_context(branch) != context:
        raise ValueError('Release inputs changed during preparation.')
    if branch == NOMINATION_BRANCH and status == ReleaseEligibilityStatus.READY:
        require_nomination_source(source)
    PREPARATION_RECORD_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode='w', dir=PREPARATION_RECORD_PATH.parent, delete=False
    ) as stream:
        json.dump(
            {
                'context': asdict(context),
                'source': source,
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
    status, context, source = check_release_eligibility(branch)
    if status == ReleaseEligibilityStatus.BLOCKED:
        return
    previous = context.target
    preflight = replace(context, head=source)
    if PREPARATION_RECORD_PATH.exists():
        record = json.loads(PREPARATION_RECORD_PATH.read_text())
        if not isinstance(record, dict) or record.get('source') != source:
            raise ValueError(
                'Missing or stale preparation. Run release.candidate.prepare.'
            )
        commit = record.get('commit')
        original = record.get('context')
        if not isinstance(original, dict) or not isinstance(commit, str):
            raise ValueError(
                'Invalid preparation record. Run release.candidate.prepare.'
            )
        if original == asdict(context):
            verify_expected_revisions(preflight)
        elif (
            status == ReleaseEligibilityStatus.RECOVER
            and previous
            and commit == previous
            and isinstance(original.get('target'), str)
            and original == asdict(replace(context, target=original['target']))
        ):
            # A successful push followed by failed PR creation advances the target.
            verify_expected_revisions(
                preflight, replace(preflight, target=original['target'])
            )
        else:
            raise ValueError(
                'Missing or stale preparation. Run release.candidate.prepare.'
            )
        if not commit:
            print('No version increase required.')
            return
        if commit != context.head and not (
            status == ReleaseEligibilityStatus.RECOVER and commit == previous
        ):
            raise ValueError('Prepared commit does not match the checked-out branch.')
    elif previous and status == ReleaseEligibilityStatus.RECOVER:
        verify_expected_revisions(preflight)
        commit = previous
        validate_candidate_metadata(context.production, commit)
        validate_distributions(revision_version(commit), commit)
    else:
        raise ValueError('Missing or stale preparation. Run release.candidate.prepare.')
    validate_candidate_metadata(context.production, commit)
    require_release_branch(branch)
    if capture_submission_context(branch) != context:
        raise ValueError('Release revisions changed before submission.')
    if branch == NOMINATION_BRANCH and commit != previous:
        require_nomination_source(source)
    if commit != previous:
        git.push_branch(branch, previous, source=commit)
    if branch == NOMINATION_BRANCH:
        base = CANDIDATE_BRANCH
        transition = ReleaseTransition.NOMINATE
    else:
        base = PRODUCTION_BRANCH
        transition = ReleaseTransition.ESCALATE
    if (
        git.remote_branch_tip(branch) != commit
        or git.remote_branch_tip(PRODUCTION_BRANCH) != context.production
        or git.remote_branch_tip(base) != context.base
    ):
        raise ValueError('Release revisions changed before pull request creation.')
    github.ensure_pull_request(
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
    status, context, source = check_release_eligibility(
        os.environ.get('HOTFIX_BRANCH') or NOMINATION_BRANCH
    )
    report = f'status={status}\n'
    for key, value in asdict(replace(context, head=source)).items():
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
        git.read_text('var', 'GIT_AUTHOR_IDENT').rpartition('<')[2].partition('>')[0],
        git.read_text('var', 'GIT_COMMITTER_IDENT')
        .rpartition('<')[2]
        .partition('>')[0],
    )


def automation_identity() -> tuple[str, ...]:
    """
    Resolve the authenticated MERGE_TOKEN owner for CI commits.
    """
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        return ()
    user = github.read_resource('user')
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
    git.run_bytes(*automation_identity(), 'commit', '-m', message)


def verify_transition(pr: dict, merge: str) -> None:
    """
    Ensure promotion and hotfixes contain the current production revision.
    """
    kind = classify_transition(pr)
    if kind is None:
        raise ValueError('Invalid release transition.')
    if kind is ReleaseTransition.DEVELOPMENT:
        return
    production = git.remote_branch_tip(PRODUCTION_BRANCH)
    git.run_bytes('fetch', 'origin', production, remote=True)
    if kind is not ReleaseTransition.NOMINATE and not git.is_ancestor(
        production, pr['head']['sha']
    ):
        raise ValueError('Integrate current production before merging this release PR.')
    if pr['head']['ref'].startswith(
        (SYNC_BRANCH_PREFIX, RECONCILE_BRANCH_PREFIX)
    ) and not git.is_ancestor(pr['base']['sha'], pr['head']['sha']):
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
    Protect staged, unstaged and untracked changes and unfinished Git operations.

    Raises:
        ValueError: The developer must finish recovery or clean the checkout.
    """
    if git.has_unfinished_operation():
        raise ValueError('Finish or abort the current Git operation before retrying.')
    if not git.is_worktree_clean():
        raise ValueError(
            'Release automation requires a clean working tree. '
            'Commit or stash changes (git stash -u) before retrying.'
        )


def require_release_branch(branch: str) -> None:
    """
    Require a clean checkout on the named release branch.

    Args:
        branch: Exact local branch required for the operation.

    Raises:
        ValueError: The branch is wrong, detached or unsafe to modify.
    """
    require_clean_worktree()
    if git.current_branch() != branch:
        raise ValueError(f"Switch to '{branch}' before retrying.")


def submit_release_pull_requests() -> None:
    """
    Submit the selected local integration or promotion, or all transitions in CI.

    Only workflows explicitly opting into branch setup may create local
    branches. Each integration starts at its pinned destination commit.

    Raises:
        ValueError: The selected checkout is unsafe or incompatible.
    """
    require_environment('GH_REPO')
    require_clean_worktree()
    is_ci_setup = os.environ.get('CI_RELEASE_BRANCHES') == 'true'
    if is_ci_setup and os.environ.get('GITHUB_ACTIONS') != 'true':
        raise ValueError('Automatic branch setup requires GitHub Actions.')
    selected = git.current_branch()
    if not is_ci_setup and selected not in (
        RECONCILE_BRANCH,
        SYNC_BRANCH,
        CANDIDATE_BRANCH,
    ):
        raise ValueError(
            f"Switch to '{RECONCILE_BRANCH}', '{SYNC_BRANCH}' or '{CANDIDATE_BRANCH}'."
        )
    production = git.remote_branch_tip(PRODUCTION_BRANCH)
    candidate = git.remote_branch_tip(CANDIDATE_BRANCH)
    main = git.remote_branch_tip(MAIN_BRANCH)
    if not all((production, candidate, main)):
        return
    git.run_bytes('fetch', 'origin', production, candidate, main, remote=True)
    reconciliation = not git.is_ancestor(production, main)
    active_candidate = not git.is_ancestor(candidate, production)
    synchronize = active_candidate and not git.is_ancestor(production, candidate)
    integrations = []
    if reconciliation and (is_ci_setup or selected == RECONCILE_BRANCH):
        integrations.append((RECONCILE_BRANCH, main, MAIN_BRANCH))
    if synchronize and (is_ci_setup or selected == SYNC_BRANCH):
        integrations.append((SYNC_BRANCH, candidate, CANDIDATE_BRANCH))
    if integrations and not is_release_published(production):
        print('Deferring production integration until PyPI publication is complete.')
    else:
        for name, target, destination in integrations:
            if is_ci_setup:
                require_clean_worktree()
                git.run_bytes('switch', '--no-track', '-c', name, target)
            integrate_production(production, target, destination)
    if (
        active_candidate
        and not synchronize
        and (is_ci_setup or selected == CANDIDATE_BRANCH)
    ):
        if not is_ci_setup and git.read_revision('rev-parse', 'HEAD') != candidate:
            raise ValueError('Check out the current release/candidate revision.')
        github.ensure_pull_request(
            CANDIDATE_BRANCH,
            PRODUCTION_BRANCH,
            release_pr_title(ReleaseTransition.PROMOTE, candidate),
            ReleaseTransition.PROMOTE.capitalize(),
        )


def find_integration_pull_requests(branch: str) -> list[dict]:
    """
    List open same-repository integration PRs targeting a destination.
    """
    return [
        pr
        for pr in github.list_open_pull_requests(branch)
        if classify_transition(pr)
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
    author, committer, subject, parents = (
        git.read_text('show', '-s', COMMIT_IDENTITY_LOG_FORMAT, revision)
        .removesuffix('\n')
        .split('\n', 3)
    )
    if (author, committer) not in ((BOT_EMAIL, BOT_EMAIL), automation_emails()) or len(
        parents.split()
    ) != 2:
        return False
    return subject in (
        release_pr_title(ReleaseTransition.SYNCHRONIZE, revision),
        release_pr_title(ReleaseTransition.RECONCILE, revision),
    )


def verify_integration_revisions(production: str, target: str, branch: str) -> None:
    """
    Verify the inputs before a merge and again before publication.

    Args:
        production: Pinned production commit.
        target: Pinned destination commit.
        branch: Destination branch on origin.

    Raises:
        ValueError: Either remote tip changed.
    """
    if (
        git.remote_branch_tip(PRODUCTION_BRANCH) != production
        or git.remote_branch_tip(branch) != target
    ):
        raise ValueError('Production or destination changed. Retry reconciliation.')


def integrate_production(production: str, target: str, branch: str) -> None:
    """
    Reuse the destination's integration PR and preserve manual changes.
    """
    from automation.release import reconcile_release_metadata

    if branch == CANDIDATE_BRANCH:
        name = SYNC_BRANCH
        transition = ReleaseTransition.SYNCHRONIZE
    else:
        name = RECONCILE_BRANCH
        transition = ReleaseTransition.RECONCILE
    require_release_branch(name)
    check_integration_pull_request(branch, name)
    previous = git.remote_branch_tip(name)
    refresh = True
    if previous:
        git.run_bytes('fetch', 'origin', previous, remote=True)
        if git.is_ancestor(production, previous) and git.is_ancestor(target, previous):
            refresh = False
        elif not git.is_ancestor(previous, target) and not is_generated_integration(
            previous
        ):
            raise ValueError(
                f'Preserving manual changes on {name}. '
                'Refresh the existing PR manually.'
            )
    require_release_branch(name)
    checkout = git.read_revision('rev-parse', 'HEAD')
    if checkout != target and (refresh or checkout != previous):
        raise ValueError(f"Start '{name}' at the current origin/{branch} revision.")
    if refresh:
        verify_integration_revisions(production, target, branch)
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
        conflicts = git.read_text('diff', '--name-only', '--diff-filter=U').splitlines()
        if result.returncode and (
            not conflicts or not set(conflicts).issubset(METADATA_PATHS)
        ):
            raise ValueError(
                f"Inspect git status on '{name}'. Resolve the merge manually "
                'or run git merge --abort if a merge is in progress.'
            )
        try:
            reconcile_release_metadata(production, target, branch == CANDIDATE_BRANCH)
        except ValueError as error:
            raise ValueError(
                f"{error} Inspect 'git status' and resolve or abort the merge manually."
            ) from error
        git.run_bytes('add', '--', *METADATA_PATHS)
        commit_automation_changes(
            RELEASE_PR_TITLE_FORMAT.format(
                transition=transition, version=working_tree_version()
            )
        )
    require_release_branch(name)
    verify_integration_revisions(production, target, branch)
    if refresh:
        git.push_branch(name, previous)
    if branch == CANDIDATE_BRANCH:
        if refresh:
            revision = git.read_revision('rev-parse', 'HEAD')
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
    github.ensure_pull_request(
        name,
        branch,
        title,
        body,
        lookup=lambda head, base: check_integration_pull_request(base, head),
    )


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
    permission = github.read_resource(f'repos/{repo}/collaborators/{actor}/permission')
    if permission['permission'] not in (
        CollaboratorPermission.WRITE,
        CollaboratorPermission.ADMIN,
    ):
        return None
    number = event['issue']['number']
    pr = github.read_resource(f'repos/{repo}/pulls/{number}')
    head_repository = pr.get('head', {}).get('repo')
    kind = classify_transition(pr)
    if (
        not head_repository
        or pr['state'] != github.PullRequestState.OPEN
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
    git.run_bytes(
        'fetch',
        'origin',
        PULL_REQUEST_MERGE_REF_FORMAT.format(number=number),
        remote=True,
    )
    merge = git.read_revision('rev-parse', 'FETCH_HEAD')
    if expected is not None and merge != expected:
        raise ValueError('The proposed merge changed.')
    if git.read_revision('show', '-s', '--format=%P', merge) != f'{base} {head}':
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
    if git.diff_is_empty(base, merge, '--', '.github/workflows/test.yml'):
        runs = github.read_resource(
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
            matching = github.read_resource(
                f'repos/{repo}/actions/runs/{matching["id"]}'
            )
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
    subjects = git.read_text('log', f'{base}..{head}', MERGE_COMMIT_SUBJECT_FORMAT)
    message = DEVELOPMENT_MERGE_MESSAGE_FORMAT.format(
        number=number, branch=pr['head']['ref'], subjects=subjects
    )
    kind = classify_transition(pr)
    if kind is not ReleaseTransition.DEVELOPMENT:
        if kind is ReleaseTransition.RECONCILE:
            revision = git.remote_branch_tip(PRODUCTION_BRANCH)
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
    git.run_bytes('checkout', '--detach', base)
    git.run_bytes(
        *merge_identity,
        '-c',
        'core.hooksPath=/dev/null',
        'merge',
        '--no-ff',
        '-m',
        message,
        head,
    )
    if git.read_revision('rev-parse', 'HEAD^{tree}') != git.read_revision(
        'rev-parse', f'{merge}^{{tree}}'
    ):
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
        git.run_bytes(
            *identity,
            'tag',
            '-a',
            tag,
            '-m',
            format_tag_message(tag),
            '--cleanup=verbatim',
        )
        git.push_branch(branch, base, tag)
    else:
        git.push_branch(branch, base)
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
