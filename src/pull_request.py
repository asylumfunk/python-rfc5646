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

from release import recorded_version
from release import version_tuple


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
    candidate = operation == 'release.candidate'
    if candidate:
        branch = 'build/release-candidate'
        message = 'build(release): prepare release candidate'
        body = 'Nominate a release candidate.'
        paths = ('pyproject.toml', 'CHANGELOG.markdown')
        stage = ('add', '--', *paths)
    else:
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
    open_pr = subprocess.check_output(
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
    if open_pr:
        if not previous:
            raise ValueError('The open pull request has no remote branch.')
        git('fetch', '--no-tags', 'origin', previous, remote=True)
        if candidate:
            pending = tomllib.loads(git('show', f'{previous}:pyproject.toml'))[
                'project'
            ]['version']
            if version_tuple(recorded_version()) < version_tuple(pending):
                print(f'Preserving higher release candidate {pending}: {open_pr}')
                return
    git(*stage)
    if unchanged('--cached') or (
        open_pr and unchanged('--cached', previous, '--', *paths)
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
    if open_pr:
        print(f'Updated {open_pr}')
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
        or pr['base']['ref'] != event['repository']['default_branch']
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
    subjects = git('log', f'{base}..{head}', '--pretty=format:- %<(80,trunc)%s')
    message = f'merge(#{number}): {pr["head"]["ref"]}\n\ncommits\n=======\n{subjects}'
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
    git(
        'push', f'--force-with-lease={ref}:{base}', 'origin', f'HEAD:{ref}', remote=True
    )


def main() -> None:
    """
    Publish an explicitly selected type of prepared change.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument(
        'operation',
        choices=('refresh.data', 'release.candidate', 'merge.prepare', 'merge'),
    )
    try:
        operation = parser.parse_args().operation
        if operation in ('merge.prepare', 'merge'):
            event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
            if operation == 'merge.prepare':
                prepare_merge(event)
            else:
                merge_pull_request(event)
        else:
            publish(operation)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
