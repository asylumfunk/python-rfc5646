"""
Publish prepared reference data and release metadata through pull requests.
"""

import argparse
import json
import os
import subprocess
import sys
import time
import tomllib
from pathlib import Path

from release import PRODUCTION
from release import tag_message
from release import version_tuple

MAIN = 'main'
CANDIDATE = 'release/candidate'
NOMINATION = 'release/prepare'
HOTFIX = 'release/hotfix/'
SYNC = 'release/sync/'
BACKPORT = 'release/backport/'


def git(*args: str, remote: bool = False) -> str:
    """
    Run Git, using the job token for remote operations in GitHub Actions.
    """
    options = ()
    if remote and os.environ.get('GITHUB_ACTIONS') == 'true':
        options = (
            '-c',
            'credential.helper=',
            '-c',
            'credential.helper=!gh auth git-credential',
        )
    return subprocess.check_output(('git', *options, *args), text=True).strip()


def unchanged(*args: str) -> bool:
    """
    Distinguish Git's no-change status from differences and command errors.
    """
    command = ('git', 'diff', '--quiet', *args)
    result = subprocess.run(command, check=False)
    if result.returncode not in (0, 1):
        raise subprocess.CalledProcessError(result.returncode, command)
    return result.returncode == 0


def publish(operation: str) -> None:
    """
    Compare prepared changes with the open PR and publish eligible updates.
    """
    if operation == 'release.candidate':
        hotfix = os.environ.get('HOTFIX_BRANCH', '')
        if hotfix:
            if not hotfix.startswith(HOTFIX):
                raise ValueError('Invalid hotfix branch.')
            if not unchanged('--cached'):
                raise ValueError('The staging area must be empty.')
            if not unchanged('--', 'pyproject.toml', 'CHANGELOG.markdown'):
                git('add', '--', 'pyproject.toml', 'CHANGELOG.markdown')
                bot_commit('build(release): prepare hotfix')
                git('push', 'origin', f'HEAD:refs/heads/{hotfix}', remote=True)
            open_pr(hotfix, PRODUCTION, 'Escalate release candidate')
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
    ref = f'refs/heads/{branch}'
    previous = git('ls-remote', '--refs', 'origin', ref, remote=True).split('\t')[0]
    existing_pr = subprocess.check_output(
        (
            'gh',
            'pr',
            'list',
            '--repo',
            repository,
            '--base',
            base,
            '--head',
            branch,
            '--state',
            'open',
            '--json',
            'url,isCrossRepository',
            '--jq',
            '.[] | select(.isCrossRepository == false) | .url',
        ),
        text=True,
    ).strip()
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
    identity = ()
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        identity = (
            '-c',
            'user.name=github-actions[bot]',
            '-c',
            'user.email=41898282+github-actions[bot]@users.noreply.github.com',
        )
    git(*identity, 'commit', '-m', message)
    git(
        'push',
        f'--force-with-lease={ref}:{previous}',
        'origin',
        f'HEAD:{ref}',
        remote=True,
    )
    if existing_pr:
        print(f'Updated {existing_pr}')
    else:
        subprocess.run(
            (
                'gh',
                'pr',
                'create',
                '--repo',
                repository,
                '--base',
                base,
                '--head',
                branch,
                '--title',
                message,
                '--body',
                body,
            ),
            check=True,
        )


def ancestor(old: str, new: str) -> bool:
    """
    Check whether a revision is included in another revision.
    """
    result = subprocess.run(
        ('git', 'merge-base', '--is-ancestor', old, new), check=False
    )
    if result.returncode not in (0, 1):
        raise subprocess.CalledProcessError(result.returncode, result.args)
    return result.returncode == 0


def revision_version(ref: str) -> str:
    """
    Read package metadata from a revision.
    """
    return tomllib.loads(git('show', f'{ref}:pyproject.toml'))['project']['version']


def remote_tip(branch: str) -> str:
    """
    Resolve the remote branch tip, if present.
    """
    return git(
        'ls-remote', '--refs', 'origin', f'refs/heads/{branch}', remote=True
    ).split('\t')[0]


def open_pr(head: str, base: str, title: str) -> None:
    """
    Create a release transition PR if one does not already exist.
    """
    repository = os.environ['GH_REPO']
    existing = git_prs(head, base)
    if not existing:
        subprocess.run(
            (
                'gh',
                'pr',
                'create',
                '--repo',
                repository,
                '--head',
                head,
                '--base',
                base,
                '--title',
                title,
                '--body',
                title,
            ),
            check=True,
        )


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


def nominate() -> None:
    """
    Publish a frozen candidate without changing an active nomination.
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
        return
    if git_prs(NOMINATION, CANDIDATE):
        return
    previous = remote_tip(NOMINATION)
    if previous:
        git('fetch', 'origin', previous, remote=True)
        if not ancestor(previous, candidate):
            open_pr(NOMINATION, CANDIDATE, 'Nominate release candidate')
            return
    if unchanged('--', 'pyproject.toml', 'CHANGELOG.markdown'):
        return
    if not ancestor(production, 'HEAD'):
        raise ValueError('Backport production into main before nomination.')
    previous = remote_tip(NOMINATION)
    git('add', '--', 'pyproject.toml', 'CHANGELOG.markdown')
    bot_commit('build(release): prepare release candidate')
    ref = f'refs/heads/{NOMINATION}'
    git(
        'push',
        f'--force-with-lease={ref}:{previous}',
        'origin',
        f'HEAD:{ref}',
        remote=True,
    )
    open_pr(NOMINATION, CANDIDATE, 'Nominate release candidate')


def bot_commit(message: str) -> None:
    """
    Commit automation changes with a stable identity.
    """
    git(
        '-c',
        'user.name=github-actions[bot]',
        '-c',
        'user.email=41898282+github-actions[bot]@users.noreply.github.com',
        'commit',
        '-m',
        message,
    )


def transition(pr: dict) -> str:
    """
    Classify permitted release branch transitions.
    """
    base = pr['base']['ref']
    head = pr.get('head', {}).get('ref', '')
    if base == CANDIDATE:
        if head == NOMINATION:
            return 'nominate release candidate'
        if head == PRODUCTION or head.startswith(SYNC):
            return 'synchronize release candidate'
        return ''
    if base == PRODUCTION:
        if head == CANDIDATE:
            return 'promote release candidate'
        if head.startswith(HOTFIX):
            return 'escalate release candidate'
        return ''
    if base == MAIN and (head == PRODUCTION or head.startswith(BACKPORT)):
        return 'backport release candidate'
    return 'development' if base == MAIN and not head.startswith('release/') else ''


def verify_transition(pr: dict, merge: str) -> None:
    """
    Ensure promotion and hotfixes contain the current production revision.
    """
    kind = transition(pr)
    if kind == 'development':
        return
    production = remote_tip(PRODUCTION)
    git('fetch', 'origin', production, remote=True)
    if kind != 'nominate release candidate' and not ancestor(
        production, pr['head']['sha']
    ):
        raise ValueError('Integrate current production before merging this release PR.')
    if pr['head']['ref'].startswith((SYNC, BACKPORT)) and not ancestor(
        pr['base']['sha'], pr['head']['sha']
    ):
        raise ValueError('Recreate the integration PR from the current destination.')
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
    if not ancestor(production, main):
        integrate(production, main, MAIN)
    if not ancestor(candidate, production):
        if not ancestor(production, candidate):
            integrate(production, candidate, CANDIDATE)
        else:
            open_pr(CANDIDATE, PRODUCTION, 'Promote release candidate')


def integrate(production: str, target: str, branch: str) -> None:
    """
    Prepare a production integration PR, preserving destination notes.
    """
    from release import reconcile_metadata

    prefix = SYNC if branch == CANDIDATE else BACKPORT
    name = f'{prefix}{production[:12]}-{target[:12]}'
    if git_prs(name, branch):
        return
    if not remote_tip(name):
        git('checkout', '--detach', target)
        result = subprocess.run(
            (
                'git',
                '-c',
                'user.name=github-actions[bot]',
                '-c',
                'user.email=41898282+github-actions[bot]@users.noreply.github.com',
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
            raise ValueError(f'Resolve application conflicts in a PR into {branch}.')
        reconcile_metadata(production, target, branch == CANDIDATE)
        git('add', '--', 'pyproject.toml', 'CHANGELOG.markdown')
        bot_commit('build(release): integrate production metadata')
        git('push', 'origin', f'HEAD:refs/heads/{name}', remote=True)
    open_pr(name, branch, 'Integrate production release')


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
    if (
        pr['state'] != 'open'
        or pr['draft']
        or not transition(pr)
        or (
            transition(pr) != 'development'
            and pr.get('head', {}).get('repo', {}).get('full_name') != repo
        )
    ):
        return None
    return pr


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
    git('fetch', 'origin', f'refs/pull/{number}/merge', remote=True)
    merge = git('rev-parse', 'FETCH_HEAD')
    if git('show', '-s', '--format=%P', merge) != f'{base} {head}':
        raise ValueError('The proposed merge changed. Post a new rocket comment.')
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
    git('fetch', 'origin', f'refs/pull/{number}/merge', remote=True)
    if git('rev-parse', 'FETCH_HEAD') != merge:
        raise ValueError('The proposed merge changed.')
    if git('show', '-s', '--format=%P', merge) != f'{base} {head}':
        raise ValueError('Unexpected merge parents.')
    verify_transition(pr, merge)
    subjects = git('log', f'{base}..{head}', '--pretty=format:- %<(80,trunc)%s')
    message = f'merge(#{number}): {pr["head"]["ref"]}\n\ncommits\n=======\n{subjects}'
    if transition(pr) != 'development':
        message = (
            f'merge(#{number}): {transition(pr)}, v{revision_version(merge)}'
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
    ref = f'refs/heads/{branch}'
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
        git(
            'push',
            '--atomic',
            f'--force-with-lease={ref}:{base}',
            'origin',
            f'HEAD:{ref}',
            f'refs/tags/{tag}',
            remote=True,
        )
    else:
        git(
            'push',
            f'--force-with-lease={ref}:{base}',
            'origin',
            f'HEAD:{ref}',
            remote=True,
        )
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
        else:
            publish(operation)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
