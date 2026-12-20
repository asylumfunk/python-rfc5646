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

from release import BACKPORT_BRANCH
from release import BACKPORT_PREFIX
from release import CANDIDATE
from release import CHANGELOG
from release import HOTFIX_PREFIX
from release import MAIN
from release import METADATA
from release import NOMINATION
from release import PRODUCTION
from release import SYNC_BRANCH
from release import SYNC_PREFIX
from release import ReleaseTransition
from release import VersionBumpMode
from release import classify_transition
from release import git_succeeds
from release import git_text as git
from release import prepare
from release import published_release
from release import recorded_version
from release import revision_version
from release import tag_message
from release import validate
from release import validate_release_notes
from release import version_tuple

BOT_EMAIL = '41898282+github-actions[bot]@users.noreply.github.com'
INTEGRATION_MESSAGE = 'build(release): integrate production metadata'
BOT_IDENTITY = (
    '-c',
    'user.name=github-actions[bot]',
    '-c',
    f'user.email={BOT_EMAIL}',
)


class EligibilityStatus(StrEnum):
    """
    Disposition of a candidate preparation request.
    """

    READY = 'ready'
    BLOCKED = 'blocked'
    RECOVER = 'recover'


class PullRequestOperation(StrEnum):
    """
    Commands accepted by the pull request automation CLI.
    """

    SUBMIT_DATA_REFRESH = 'submit-data-refresh'
    SUBMIT_CANDIDATE = 'submit-candidate'
    PREPARE_MERGE = 'prepare-merge'
    MERGE_PULL_REQUEST = 'merge-pull-request'
    RECONCILE_RELEASES = 'reconcile-releases'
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

    status: EligibilityStatus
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

    status: EligibilityStatus
    context: SubmissionContext


def diff_is_empty(*args: str) -> bool:
    """
    Check whether a Git diff is empty.
    """
    return git_succeeds('diff', '--quiet', *args)


def publish(operation: PullRequestOperation) -> None:
    """
    Compare prepared changes with the open PR and publish eligible updates.
    """
    if operation == PullRequestOperation.SUBMIT_CANDIDATE:
        hotfix = os.environ.get('HOTFIX_BRANCH', '')
        if hotfix:
            escalate(hotfix)
        else:
            nominate()
        return
    branch = 'chore/data/refresh'
    message = 'chore(data): refresh reference data'
    body = (
        'Update tracked reference snapshots and licensing metadata '
        'using `make refresh.data`.'
    )
    paths = ('src/rfc5646/data/', 'LICENSES/README.markdown')
    stage = ('add', '-u', '--', *paths)
    if not diff_is_empty('--cached'):
        raise ValueError('The pull request publisher requires an empty staging area.')
    unchanged = diff_is_empty('--', *paths)
    base = os.environ.get('BASE_BRANCH')
    repository = os.environ.get('GH_REPO')
    if not base or not repository:
        raise ValueError('Set BASE_BRANCH and GH_REPO to the target repository.')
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
    identity = BOT_IDENTITY if os.environ.get('GITHUB_ACTIONS') == 'true' else ()
    git(*identity, 'commit', '-m', message)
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
        'ls-remote', '--refs', 'origin', f'refs/heads/{branch}', remote=True
    ).split('\t')[0]


def push_branch(
    branch: str, previous: str | None = None, tag: str | None = None
) -> None:
    """
    Push HEAD, optionally comparing the remote tip and publishing a tag atomically.
    """
    ref = f'refs/heads/{branch}'
    options = []
    refs = [f'HEAD:{ref}']
    if tag is not None:
        options.append('--atomic')
        refs.append(f'refs/tags/{tag}')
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
    lookup: Callable[[str, str], str | bool] | None = None,
) -> None:
    """
    Reuse a pull request and resolve ambiguous creation failures.
    """
    lookup = lookup or find_open_pull_requests
    if lookup(head, base):
        return
    try:
        create_pull_request(head, base, title, title if body is None else body)
    except subprocess.CalledProcessError:
        if not lookup(head, base):
            raise


def find_open_pull_requests(head: str, base: str) -> str:
    """
    Find an open same-repository transition PR.
    """
    return subprocess.check_output(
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
            'url,isCrossRepository',
            '--jq',
            '.[] | select(.isCrossRepository == false) | .url',
        ),
        text=True,
    ).strip()


def nomination_eligibility() -> NominationEligibility:
    """
    Determine whether to prepare, recover or defer a regular release candidate.
    """
    if not diff_is_empty('--cached'):
        raise ValueError('The pull request publisher requires an empty staging area.')
    production = remote_branch_tip(PRODUCTION)
    candidate = remote_branch_tip(CANDIDATE)
    if not production or not candidate:
        raise ValueError('Initialize release branches from the latest published tag.')
    git('fetch', 'origin', production, candidate, remote=True)
    if not is_ancestor(candidate, production):
        print('Preserving active release candidate.')
        return NominationEligibility(EligibilityStatus.BLOCKED, '')
    previous = remote_branch_tip(NOMINATION)
    if find_open_pull_requests(NOMINATION, CANDIDATE):
        print('Preserving active nomination PR.')
        return NominationEligibility(EligibilityStatus.BLOCKED, '')
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if not is_ancestor(previous, candidate):
            print('Recovering a previously prepared nomination.')
            return NominationEligibility(EligibilityStatus.RECOVER, previous)
    if not is_ancestor(production, 'HEAD'):
        print('Waiting for production backport before nomination.')
        return NominationEligibility(EligibilityStatus.BLOCKED, previous)
    return NominationEligibility(EligibilityStatus.READY, previous)


def hotfix_eligibility(hotfix: str) -> HotfixEligibility | None:
    """
    Check a hotfix independently of the current release candidate.
    """
    if not hotfix.startswith(HOTFIX_PREFIX):
        raise ValueError('Invalid hotfix branch.')
    if not diff_is_empty('--cached'):
        raise ValueError('The staging area must be empty.')
    head = git('rev-parse', 'HEAD')
    production = remote_branch_tip(PRODUCTION)
    if not production:
        raise ValueError('Initialize release branches from the latest published tag.')
    git('fetch', 'origin', production, remote=True)
    if not is_ancestor(production, head):
        print('Integrate current production before preparing the hotfix.')
        return None
    previous = remote_branch_tip(hotfix)
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if not is_ancestor(previous, head) and not generated_preparation(
            previous, head
        ):
            print('Include existing remote hotfix changes before preparation.')
            return None
    return HotfixEligibility(head, production, previous)


def generated_preparation(revision: str, parent: str) -> bool:
    """
    Recognize a metadata-only release preparation of the original checkout.
    """
    if len(parent.split()) != 1:
        return False
    identity = git('show', '-s', '--format=%ae%n%ce%n%s%n%P', revision)
    if identity != (
        f'{BOT_EMAIL}\n{BOT_EMAIL}\nbuild(release): prepare release candidate\n{parent}'
    ):
        return False
    paths = set(git('diff', '--name-only', parent, revision).splitlines())
    return bool(paths) and paths <= {str(METADATA), str(CHANGELOG)}


def validate_submission(production: str, ref: str | None = None) -> bool:
    """
    Check prospective release metadata against current production.
    """
    current = revision_version(production)
    value = revision_version(ref) if ref else recorded_version()
    if value == current and ref is None:
        print('No version increase required.')
        return False
    if version_tuple(value) <= version_tuple(current):
        raise ValueError('Production version must increase.')
    notes = git('show', f'{ref}:{CHANGELOG}') if ref else CHANGELOG.read_text()
    validate_release_notes(value, notes)
    if git('ls-remote', '--refs', 'origin', f'refs/tags/v{value}', remote=True):
        raise ValueError('Release tag already exists.')
    return True


PREPARATION = Path('var/release/prepared.json')


def submission_context(branch: str) -> SubmissionContext:
    """
    Pin source, production and destination revisions.
    """
    base = CANDIDATE if branch == NOMINATION else PRODUCTION
    context = SubmissionContext(
        head=git('rev-parse', 'HEAD'),
        production=remote_branch_tip(PRODUCTION),
        base=remote_branch_tip(base),
        target=remote_branch_tip(branch),
        branch=branch,
    )
    return context


def eligibility(branch: str) -> SubmissionEligibility:
    """
    Determine eligibility using a stable set of observed remote revisions.
    """
    if not os.environ.get('GH_REPO'):
        raise ValueError('Set GH_REPO to the target repository.')
    context = submission_context(branch)
    if branch == NOMINATION:
        status, previous = nomination_eligibility()
        if status != EligibilityStatus.BLOCKED and previous != context.target:
            raise ValueError('Nomination revisions changed. Retry preparation.')
    else:
        revisions = hotfix_eligibility(branch)
        status = EligibilityStatus.READY if revisions else EligibilityStatus.BLOCKED
        if (
            revisions
            and context.target
            and (
                generated_preparation(context.target, context.head)
                or (
                    context.head == context.target
                    and generated_preparation(
                        context.target,
                        git('show', '-s', '--format=%P', context.target),
                    )
                )
            )
        ):
            if validate_submission(context.production, context.target):
                status = EligibilityStatus.RECOVER
        if revisions and revisions != HotfixEligibility(
            context.head,
            context.production,
            context.target,
        ):
            raise ValueError('Hotfix revisions changed. Retry preparation.')
    if submission_context(branch) != context:
        raise ValueError('Release revisions changed. Retry preparation.')
    return SubmissionEligibility(status, context)


def check_expected(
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


def source_fingerprint() -> str:
    """
    Identify tracked working-tree changes without staging them.
    """
    digest = hashlib.sha256(
        subprocess.check_output(('git', 'diff', '--binary', 'HEAD', '--'))
    )
    for path in (METADATA, CHANGELOG):
        digest.update(b'present' if path.exists() else b'missing')
        if path.exists():
            digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def prepare_candidate(mode: VersionBumpMode, minimum: str | None = None) -> None:
    """
    Validate an immutable commit while preserving the original checkout.
    """
    PREPARATION.unlink(missing_ok=True)
    branch = os.environ.get('HOTFIX_BRANCH') or NOMINATION
    status, context = eligibility(branch)
    check_expected(context)
    if status == EligibilityStatus.BLOCKED:
        return
    fingerprint = source_fingerprint()
    commit = ''
    production = context.production
    if status == EligibilityStatus.RECOVER:
        commit = context.target
    else:
        originals = {
            path: path.read_bytes() if path.exists() else None
            for path in (METADATA, CHANGELOG)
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
                            path.write_bytes(content)
                    prepare(mode, minimum)
                    if validate_submission(production):
                        if not diff_is_empty('--', str(METADATA), str(CHANGELOG)):
                            git('add', '--', str(METADATA), str(CHANGELOG))
                            bot_commit('build(release): prepare release candidate')
                        commit = git('rev-parse', 'HEAD')
            finally:
                git('worktree', 'remove', '--force', str(checkout))
    if commit:
        validate_submission(production, commit)
        validate(revision_version(commit), commit)
    if submission_context(branch) != context or source_fingerprint() != fingerprint:
        raise ValueError('Release inputs changed during preparation.')
    PREPARATION.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode='w', dir=PREPARATION.parent, delete=False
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
    temporary.replace(PREPARATION)


def submit_candidate(branch: str) -> None:
    """
    Publish only the validated commit under the existing branch lease.
    """
    status, context = eligibility(branch)
    if status == EligibilityStatus.BLOCKED:
        return
    record = json.loads(PREPARATION.read_text()) if PREPARATION.exists() else None
    previous = context.target
    if record and record['context'] == asdict(context):
        check_expected(context)
        if record['fingerprint'] != source_fingerprint():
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
        and status == EligibilityStatus.RECOVER
    ):
        # A successful push followed by failed PR creation advances the target.
        original = SubmissionContext(**record['context'])
        if any(
            getattr(original, key) != getattr(context, key)
            for key in ('branch', 'production', 'base', 'head')
        ):
            raise ValueError('Release revisions changed since preparation.')
        check_expected(context, original)
        if record['fingerprint'] != source_fingerprint():
            raise ValueError(
                'Working tree changed since validation. Retry preparation.'
            )
        commit = previous
    elif (
        not record
        and previous
        and (status == EligibilityStatus.RECOVER or context.head == previous)
    ):
        check_expected(context)
        commit = previous
        validate_submission(context.production, commit)
        validate(revision_version(commit), commit)
    else:
        check_expected(context)
        raise ValueError('Missing or stale preparation. Run release.candidate.prepare.')
    validate_submission(context.production, commit)
    if submission_context(branch) != context:
        raise ValueError('Release revisions changed before submission.')
    if commit != previous:
        target_ref = f'refs/heads/{branch}'
        git(
            'push',
            f'--force-with-lease={target_ref}:{previous}',
            'origin',
            f'{commit}:{target_ref}',
            remote=True,
        )
    if (
        remote_branch_tip(branch) != commit
        or remote_branch_tip(PRODUCTION) != context.production
        or remote_branch_tip(CANDIDATE if branch == NOMINATION else PRODUCTION)
        != context.base
    ):
        raise ValueError('Release revisions changed before pull request creation.')
    transition = (
        ReleaseTransition.NOMINATE if branch == NOMINATION else ReleaseTransition.HOTFIX
    )
    ensure_pull_request(
        branch,
        CANDIDATE if branch == NOMINATION else PRODUCTION,
        transition.capitalize(),
    )


def escalate(hotfix: str) -> None:
    """
    Submit an immutable hotfix candidate.
    """
    submit_candidate(hotfix)


def preflight() -> None:
    """
    Report pinned release revisions for preparation and submission.
    """
    if not os.environ.get('GH_REPO'):
        raise ValueError('Set GH_REPO to the target repository.')
    status, context = eligibility(os.environ.get('HOTFIX_BRANCH') or NOMINATION)
    report = f'status={status}\n'
    for key, value in asdict(context).items():
        report += f'{key}={value}\n'
    print(report, end='')
    output = os.environ.get('GITHUB_OUTPUT')
    if output:
        with Path(output).open('a') as stream:
            stream.write(report)


def nominate() -> None:
    """
    Submit an immutable regular candidate.
    """
    submit_candidate(NOMINATION)


def bot_commit(message: str) -> None:
    """
    Commit automation changes with a stable identity.
    """
    git(*BOT_IDENTITY, 'commit', '-m', message)


def verify_transition(pr: dict, merge: str) -> None:
    """
    Ensure promotion and hotfixes contain the current production revision.
    """
    kind = classify_transition(pr)
    if kind is None:
        raise ValueError('Invalid release transition.')
    if kind is ReleaseTransition.DEVELOPMENT:
        return
    production = remote_branch_tip(PRODUCTION)
    git('fetch', 'origin', production, remote=True)
    if kind is not ReleaseTransition.NOMINATE and not is_ancestor(
        production, pr['head']['sha']
    ):
        raise ValueError('Integrate current production before merging this release PR.')
    if pr['head']['ref'].startswith((SYNC_PREFIX, BACKPORT_PREFIX)) and not is_ancestor(
        pr['base']['sha'], pr['head']['sha']
    ):
        raise ValueError('Refresh the integration PR from the current destination.')
    if kind in (
        ReleaseTransition.BACKPORT,
        ReleaseTransition.SYNCHRONIZE,
    ) and not published_release(production):
        raise ValueError(
            'Production publication on PyPI is incomplete. Retry after publication.'
        )
    if kind is ReleaseTransition.NOMINATE:
        validate_submission(production, pr['head']['sha'])
    if pr['base']['ref'] == PRODUCTION:
        validate_submission(production, merge)


def require_clean_worktree() -> None:
    """
    Protect local changes before reconciliation uses the checkout.
    """
    if git('--no-optional-locks', 'status', '--porcelain=v1', '--untracked-files=all'):
        raise ValueError(
            'Reconciliation requires a clean working tree. '
            'Commit or stash changes (git stash -u) before retrying.'
        )


def reconcile() -> None:
    """
    Open eligible production integration and promotion pull requests.
    """
    require_clean_worktree()
    production = remote_branch_tip(PRODUCTION)
    candidate = remote_branch_tip(CANDIDATE)
    main = remote_branch_tip(MAIN)
    if not all((production, candidate, main)):
        return
    git('fetch', 'origin', production, candidate, main, remote=True)
    backport = not is_ancestor(production, main)
    active_candidate = not is_ancestor(candidate, production)
    synchronize = active_candidate and not is_ancestor(production, candidate)
    if backport or synchronize:
        if published_release(production):
            if backport:
                integrate(production, main, MAIN)
            if synchronize:
                integrate(production, candidate, CANDIDATE)
        else:
            print(
                'Deferring production integration until PyPI publication is complete.'
            )
    if active_candidate and not synchronize:
        ensure_pull_request(
            CANDIDATE, PRODUCTION, ReleaseTransition.PROMOTE.capitalize()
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
        in (ReleaseTransition.BACKPORT, ReleaseTransition.SYNCHRONIZE)
    ]


def check_integration_pull_request(branch: str, name: str) -> bool:
    """
    Check for an existing integration, deferring legacy or competing PRs.
    """
    existing = find_integration_pull_requests(branch)
    if len(existing) > 1 or (existing and existing[0]['head']['ref'] != name):
        numbers = ', '.join(f'#{pr["number"]}' for pr in existing)
        raise ValueError(
            f'Finish or close existing integration PRs into {branch}: {numbers}.'
        )
    return bool(existing)


def generated_integration(revision: str) -> bool:
    """
    Recognize an automation-created integration merge without manual edits.
    """
    author, committer, subject, parents = git(
        'show', '-s', '--format=%ae%n%ce%n%s%n%P', revision
    ).split('\n', 3)
    return (
        author == committer == BOT_EMAIL
        and subject == INTEGRATION_MESSAGE
        and len(parents.split()) == 2
    )


def integrate(production: str, target: str, branch: str) -> None:
    """
    Reuse the destination's integration PR and preserve manual changes.
    """
    from release import reconcile_metadata

    require_clean_worktree()
    name = SYNC_BRANCH if branch == CANDIDATE else BACKPORT_BRANCH
    check_integration_pull_request(branch, name)
    previous = remote_branch_tip(name)
    refresh = True
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if is_ancestor(production, previous) and is_ancestor(target, previous):
            refresh = False
        elif not is_ancestor(previous, target) and not generated_integration(previous):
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
                *BOT_IDENTITY,
                'merge',
                '--no-commit',
                '--no-ff',
                production,
            ),
            check=False,
        )
        conflicts = git('diff', '--name-only', '--diff-filter=U').splitlines()
        if result.returncode and (
            not conflicts or set(conflicts) - {'pyproject.toml', 'CHANGELOG.markdown'}
        ):
            git('merge', '--abort')
            raise ValueError(
                f'Resolve application conflicts in the PR from {name} into {branch}.'
            )
        try:
            reconcile_metadata(production, target, branch == CANDIDATE)
            git('add', '--', 'pyproject.toml', 'CHANGELOG.markdown')
            bot_commit(INTEGRATION_MESSAGE)
        except (ValueError, OSError, subprocess.CalledProcessError):
            git('merge', '--abort')
            raise
    if (
        remote_branch_tip(PRODUCTION) != production
        or remote_branch_tip(branch) != target
    ):
        raise ValueError('Production or destination changed. Retry reconciliation.')
    if refresh:
        push_branch(name, previous)
    ensure_pull_request(
        name,
        branch,
        'Integrate production release',
        lookup=lambda head, base: check_integration_pull_request(base, head),
    )


def api(path: str) -> dict:
    """
    Read a GitHub API resource.
    """
    return json.loads(subprocess.check_output(('gh', 'api', path), text=True))


def merge_request(event: dict) -> dict | None:
    """
    Resolve an authorized rocket comment to an eligible pull request.
    """
    if not event.get('issue', {}).get('pull_request') or event['comment'][
        'body'
    ].strip() not in ('🚀', ':rocket:'):
        return None
    repo = os.environ['GH_REPO']
    actor = event['comment']['user']['login']
    permission = api(f'repos/{repo}/collaborators/{actor}/permission')
    if permission['permission'] not in (
        CollaboratorPermission.WRITE,
        CollaboratorPermission.ADMIN,
    ):
        return None
    number = event['issue']['number']
    pr = api(f'repos/{repo}/pulls/{number}')
    kind = classify_transition(pr)
    if (
        pr['state'] != PullRequestState.OPEN
        or pr['draft']
        or kind is None
        or (
            kind is not ReleaseTransition.DEVELOPMENT
            and pr.get('head', {}).get('repo', {}).get('full_name') != repo
        )
    ):
        return None
    return pr


def fetch_merge(number: int, base: str, head: str, expected: str | None = None) -> str:
    """
    Fetch a proposed merge and verify its revision and parents.
    """
    git('fetch', 'origin', f'refs/pull/{number}/merge', remote=True)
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
    pr = merge_request(event)
    if pr is None:
        return
    number = pr['number']
    base = pr['base']['sha']
    head = pr['head']['sha']
    merge = fetch_merge(number, base, head)
    verify_transition(pr, merge)
    repo = os.environ['GH_REPO']
    # Only reuse runs whose workflow definition matches the trusted base.
    matching = None
    if diff_is_empty(base, merge, '--', '.github/workflows/test.yml'):
        runs = api(
            f'repos/{repo}/actions/workflows/test.yml/runs'
            f'?event=pull_request&head_sha={head}&per_page=100'
        )['workflow_runs']
        matching = next(
            (run for run in runs if run['display_title'] == f'Tests {merge}'),
            None,
        )
    if matching:
        deadline = time.monotonic() + 3600
        while matching['status'] != WorkflowRunStatus.COMPLETED:
            if time.monotonic() >= deadline:
                raise ValueError('Timed out waiting for tests.')
            time.sleep(15)
            matching = api(f'repos/{repo}/actions/runs/{matching["id"]}')
        if matching['conclusion'] != WorkflowRunConclusion.SUCCESS:
            raise ValueError('Pull request tests did not pass.')
    validate_release = classify_transition(pr) in (
        ReleaseTransition.NOMINATE,
        ReleaseTransition.HOTFIX,
    )
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
        output.write(
            f'eligible=true\nbase={base}\nhead={head}\nmerge={merge}\n'
            f'reuse={"true" if matching else "false"}\n'
            f'validate_release={str(validate_release).lower()}\n'
        )


def merge_pull_request(event: dict) -> None:
    """
    Merge the approved revision and publish the tested tree.
    """
    pr = merge_request(event)
    if pr is None:
        raise ValueError('The pull request is no longer eligible.')
    base = os.environ['TESTED_BASE']
    head = os.environ['TESTED_HEAD']
    merge = os.environ['TESTED_MERGE']
    number = pr['number']
    branch = pr['base']['ref']
    if (pr['base']['sha'], pr['head']['sha']) != (base, head):
        raise ValueError('The pull request changed. Post a new rocket comment.')
    fetch_merge(number, base, head, merge)
    verify_transition(pr, merge)
    subjects = git('log', f'{base}..{head}', '--pretty=format:- %<(80,trunc)%s')
    message = f'merge(#{number}): {pr["head"]["ref"]}\n\ncommits\n=======\n{subjects}'
    kind = classify_transition(pr)
    if kind is not ReleaseTransition.DEVELOPMENT:
        message = (
            f'merge(#{number}): {kind}, v{revision_version(merge)}'
            f'\n\ncommits\n=======\n{subjects}'
        )
    author = event['comment']['user']
    committer = api('user')
    git('checkout', '--detach', base)
    git(
        '-c',
        f'author.name={author["login"]}',
        '-c',
        f'author.email={author["id"]}+{author["login"]}@users.noreply.github.com',
        '-c',
        f'committer.name={committer["login"]}',
        '-c',
        f'committer.email={committer["id"]}+{committer["login"]}@users.noreply.github.com',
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
    current = merge_request(event)
    if current is None or (current['base']['sha'], current['head']['sha']) != (
        base,
        head,
    ):
        raise ValueError('The pull request changed before publication.')
    verify_transition(pr, merge)
    if branch == PRODUCTION:
        tag = f'v{revision_version("HEAD")}'
        git(
            '-c',
            f'user.name={committer["login"]}',
            '-c',
            f'user.email={committer["id"]}+{committer["login"]}@users.noreply.github.com',
            'tag',
            '-a',
            tag,
            '-m',
            tag_message(tag),
            '--cleanup=verbatim',
        )
        push_branch(branch, base, tag)
    else:
        push_branch(branch, base)
        if branch == CANDIDATE:
            reconcile()


def main() -> None:
    """
    Publish an explicitly selected type of prepared change.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument(
        'operation',
        type=PullRequestOperation,
        choices=PullRequestOperation,
    )
    try:
        operation = parser.parse_args().operation
        if operation in (
            PullRequestOperation.PREPARE_MERGE,
            PullRequestOperation.MERGE_PULL_REQUEST,
        ):
            event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
            if operation == PullRequestOperation.PREPARE_MERGE:
                prepare_merge(event)
            else:
                merge_pull_request(event)
        elif operation == PullRequestOperation.RECONCILE_RELEASES:
            reconcile()
        elif operation == PullRequestOperation.CHECK_RELEASE_ELIGIBILITY:
            preflight()
        else:
            publish(operation)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
