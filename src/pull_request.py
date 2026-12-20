"""
Publish prepared reference data and release metadata through pull requests.
"""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from release import BACKPORT
from release import BACKPORT_BRANCH
from release import CANDIDATE
from release import HOTFIX
from release import MAIN
from release import NOMINATION
from release import PRODUCTION
from release import SYNC
from release import SYNC_BRANCH
from release import ReleaseTransition
from release import git_succeeds
from release import git_text as git
from release import published_release
from release import revision_version
from release import tag_message
from release import transition
from release import version_tuple

BOT_EMAIL = '41898282+github-actions[bot]@users.noreply.github.com'
INTEGRATION_MESSAGE = 'build(release): integrate production metadata'
BOT_IDENTITY = (
    '-c',
    'user.name=github-actions[bot]',
    '-c',
    f'user.email={BOT_EMAIL}',
)


def unchanged(*args: str) -> bool:
    """
    Check whether a Git diff is empty.
    """
    return git_succeeds('diff', '--quiet', *args)


def publish(operation: str) -> None:
    """
    Compare prepared changes with the open PR and publish eligible updates.
    """
    if operation == 'release.candidate':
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
    if not unchanged('--cached'):
        raise ValueError('The pull request publisher requires an empty staging area.')
    if unchanged('--', *paths):
        print('Prepared files are unchanged.')
        return
    base = os.environ.get('BASE_BRANCH')
    repository = os.environ.get('GH_REPO')
    if not base or not repository:
        raise ValueError('Set BASE_BRANCH and GH_REPO to the target repository.')
    previous = remote_tip(branch)
    existing_pr = git_prs(branch, base)
    if existing_pr:
        if not previous:
            raise ValueError('The open pull request has no remote branch.')
        git('fetch', '--no-tags', 'origin', previous, remote=True)
    git(*stage)
    if unchanged('--cached') or (
        existing_pr and unchanged('--cached', previous, '--', *paths)
    ):
        git('restore', '--staged', '--', *paths)
        print('The prepared files already match the existing candidate.')
        return
    identity = BOT_IDENTITY if os.environ.get('GITHUB_ACTIONS') == 'true' else ()
    git(*identity, 'commit', '-m', message)
    push_branch(branch, previous)
    if existing_pr:
        print(f'Updated {existing_pr}')
    else:
        create_pr(branch, base, message, body)


def ancestor(old: str, new: str) -> bool:
    """
    Check whether a revision is included in another revision.
    """
    return git_succeeds('merge-base', '--is-ancestor', old, new)


def remote_tip(branch: str) -> str:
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


def create_pr(head: str, base: str, title: str, body: str) -> None:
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


def open_pr(head: str, base: str, title: str) -> None:
    """
    Create a release transition PR if one does not already exist.
    """
    if not git_prs(head, base):
        create_pr(head, base, title, title)


def git_prs(head: str, base: str) -> str:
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
            'open',
            '--json',
            'url,isCrossRepository',
            '--jq',
            '.[] | select(.isCrossRepository == false) | .url',
        ),
        text=True,
    ).strip()


def nomination_eligibility() -> tuple[str, str]:
    """
    Determine whether to prepare, recover or defer a regular release candidate.
    """
    if not unchanged('--cached'):
        raise ValueError('The pull request publisher requires an empty staging area.')
    production = remote_tip(PRODUCTION)
    candidate = remote_tip(CANDIDATE)
    if not production or not candidate:
        raise ValueError('Initialize release branches from the latest published tag.')
    git('fetch', 'origin', production, candidate, remote=True)
    if not ancestor(candidate, production):
        print('Preserving active release candidate.')
        return 'blocked', ''
    if git_prs(NOMINATION, CANDIDATE):
        print('Preserving active nomination PR.')
        return 'blocked', ''
    previous = remote_tip(NOMINATION)
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if not ancestor(previous, candidate):
            print('Recovering a previously prepared nomination.')
            return 'recover', previous
    if not ancestor(production, 'HEAD'):
        print('Waiting for production backport before nomination.')
        return 'blocked', previous
    return 'ready', previous


def hotfix_eligibility(hotfix: str) -> tuple[str, str, str] | None:
    """
    Check a hotfix independently of the current release candidate.
    """
    if not hotfix.startswith(HOTFIX):
        raise ValueError('Invalid hotfix branch.')
    if not unchanged('--cached'):
        raise ValueError('The staging area must be empty.')
    head = git('rev-parse', 'HEAD')
    production = remote_tip(PRODUCTION)
    if not production:
        raise ValueError('Initialize release branches from the latest published tag.')
    git('fetch', 'origin', production, remote=True)
    if not ancestor(production, head):
        print('Integrate current production before preparing the hotfix.')
        return None
    previous = remote_tip(hotfix)
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if not ancestor(previous, head):
            print('Include existing remote hotfix changes before preparation.')
            return None
    return head, production, previous


def escalate(hotfix: str) -> None:
    """
    Escalate prepared hotfix commits using the revisions observed in preflight.
    """
    expected = tuple(
        os.environ.get(name)
        for name in ('EXPECTED_HEAD', 'EXPECTED_PRODUCTION', 'EXPECTED_HOTFIX')
    )
    revisions = hotfix_eligibility(hotfix)
    if any(value is not None for value in expected) and expected != revisions:
        raise ValueError('Hotfix revisions changed since preflight. Retry preparation.')
    if revisions is None:
        return
    head, production, previous = revisions
    if not unchanged('--', 'pyproject.toml', 'CHANGELOG.markdown'):
        git('add', '--', 'pyproject.toml', 'CHANGELOG.markdown')
        bot_commit('build(release): prepare hotfix')
    if (
        remote_tip(PRODUCTION) != production
        or remote_tip(hotfix) != previous
        or not ancestor(head, 'HEAD')
    ):
        raise ValueError(
            'Hotfix revisions changed during escalation. Retry preparation.'
        )
    if git('rev-parse', 'HEAD') != previous:
        push_branch(hotfix, previous)
    open_pr(hotfix, PRODUCTION, ReleaseTransition.HOTFIX.capitalize())


def preflight() -> None:
    """
    Report release eligibility without creating or modifying remote branches.
    """
    if not os.environ.get('GH_REPO'):
        raise ValueError('Set GH_REPO to the target repository.')
    hotfix = os.environ.get('HOTFIX_BRANCH', '')
    revisions = None
    if hotfix:
        revisions = hotfix_eligibility(hotfix)
        status = 'ready' if revisions is not None else 'blocked'
    else:
        status, _ = nomination_eligibility()
    report = f'status={status}\n'
    if revisions is not None:
        head, production, previous = revisions
        report += f'head={head}\nproduction={production}\nhotfix={previous}\n'
    print(report, end='')
    output = os.environ.get('GITHUB_OUTPUT')
    if output:
        with Path(output).open('a') as stream:
            stream.write(report)


def nominate() -> None:
    """
    Publish a frozen candidate without changing an active nomination.
    """
    status, previous = nomination_eligibility()
    if status == 'blocked':
        return
    if status == 'recover':
        open_pr(NOMINATION, CANDIDATE, ReleaseTransition.NOMINATE.capitalize())
        return
    if unchanged('--', 'pyproject.toml', 'CHANGELOG.markdown'):
        return
    git('add', '--', 'pyproject.toml', 'CHANGELOG.markdown')
    bot_commit('build(release): prepare release candidate')
    push_branch(NOMINATION, previous)
    open_pr(NOMINATION, CANDIDATE, ReleaseTransition.NOMINATE.capitalize())


def bot_commit(message: str) -> None:
    """
    Commit automation changes with a stable identity.
    """
    git(*BOT_IDENTITY, 'commit', '-m', message)


def verify_transition(pr: dict, merge: str) -> None:
    """
    Ensure promotion and hotfixes contain the current production revision.
    """
    kind = transition(pr)
    if kind is None:
        raise ValueError('Invalid release transition.')
    if kind is ReleaseTransition.DEVELOPMENT:
        return
    production = remote_tip(PRODUCTION)
    git('fetch', 'origin', production, remote=True)
    if kind is not ReleaseTransition.NOMINATE and not ancestor(
        production, pr['head']['sha']
    ):
        raise ValueError('Integrate current production before merging this release PR.')
    if pr['head']['ref'].startswith((SYNC, BACKPORT)) and not ancestor(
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
    if pr['base']['ref'] == PRODUCTION:
        value = revision_version(merge)
        if version_tuple(value) <= version_tuple(revision_version(production)):
            raise ValueError('Production version must increase.')
        if git('ls-remote', '--refs', 'origin', f'refs/tags/v{value}', remote=True):
            raise ValueError('Release tag already exists.')


def reconcile() -> None:
    """
    Open eligible production integration and promotion pull requests.
    """
    production = remote_tip(PRODUCTION)
    candidate = remote_tip(CANDIDATE)
    main = remote_tip(MAIN)
    if not all((production, candidate, main)):
        return
    git('fetch', 'origin', production, candidate, main, remote=True)
    backport = not ancestor(production, main)
    active_candidate = not ancestor(candidate, production)
    synchronize = active_candidate and not ancestor(production, candidate)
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
        open_pr(CANDIDATE, PRODUCTION, ReleaseTransition.PROMOTE.capitalize())


def integration_prs(branch: str) -> list[dict]:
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
        and transition(pr)
        in (ReleaseTransition.BACKPORT, ReleaseTransition.SYNCHRONIZE)
    ]


def integration_pr(branch: str, name: str) -> bool:
    """
    Check for an existing integration, deferring legacy or competing PRs.
    """
    existing = integration_prs(branch)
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

    name = SYNC_BRANCH if branch == CANDIDATE else BACKPORT_BRANCH
    integration_pr(branch, name)
    previous = remote_tip(name)
    refresh = True
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if ancestor(production, previous) and ancestor(target, previous):
            refresh = False
        elif not ancestor(previous, target) and not generated_integration(previous):
            raise ValueError(
                f'Preserving manual changes on {name}. '
                'Refresh the existing PR manually.'
            )
    if refresh:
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
    if remote_tip(PRODUCTION) != production or remote_tip(branch) != target:
        raise ValueError('Production or destination changed. Retry reconciliation.')
    if refresh:
        push_branch(name, previous)
    if not integration_pr(branch, name):
        try:
            create_pr(
                name,
                branch,
                'Integrate production release',
                'Integrate production release',
            )
        except subprocess.CalledProcessError:
            if not integration_pr(branch, name):
                raise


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
    if permission['permission'] not in ('write', 'admin'):
        return None
    number = event['issue']['number']
    pr = api(f'repos/{repo}/pulls/{number}')
    kind = transition(pr)
    if (
        pr['state'] != 'open'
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
    if unchanged(base, merge, '--', '.github/workflows/test.yml'):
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
        while matching['status'] != 'completed':
            if time.monotonic() >= deadline:
                raise ValueError('Timed out waiting for tests.')
            time.sleep(15)
            matching = api(f'repos/{repo}/actions/runs/{matching["id"]}')
        if matching['conclusion'] != 'success':
            raise ValueError('Pull request tests did not pass.')
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
        output.write(
            f'eligible=true\nbase={base}\nhead={head}\nmerge={merge}\n'
            f'reuse={"true" if matching else "false"}\n'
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
    kind = transition(pr)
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
        choices=(
            'refresh.data',
            'release.candidate',
            'merge.prepare',
            'merge',
            'release.reconcile',
            'release.preflight',
        ),
    )
    try:
        operation = parser.parse_args().operation
        if operation in ('merge.prepare', 'merge'):
            event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
            if operation == 'merge.prepare':
                prepare_merge(event)
            else:
                merge_pull_request(event)
        elif operation == 'release.reconcile':
            reconcile()
        elif operation == 'release.preflight':
            preflight()
        else:
            publish(operation)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
