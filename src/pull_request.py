"""
Publish prepared reference data and release metadata through pull requests.
"""

import argparse
import os
import subprocess
import sys
import tomllib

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


def main() -> None:
    """
    Publish an explicitly selected type of prepared change.
    """
    parser = argparse.ArgumentParser()
    parser.add_argument('operation', choices=('refresh.data', 'release.candidate'))
    try:
        publish(parser.parse_args().operation)
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
