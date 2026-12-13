"""
Build and publish distributions from a tagged Git snapshot.
"""

import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path


def git(*args: str) -> bytes:
    """
    Return Git output, failing if the command fails.
    """
    return subprocess.check_output(('git', *args))


def release_commit(tag: str) -> str:
    """
    Resolve a stable release tag at HEAD and validate its package version.
    """
    number = r'(0|[1-9][0-9]*)'
    if not re.fullmatch(rf'v{number}\.{number}\.{number}', tag):
        raise ValueError('Set RELEASE_TAG to a stable tag such as v0.1.0.')

    commit = git('rev-parse', '--verify', f'refs/tags/{tag}^{{commit}}')
    if commit != git('rev-parse', 'HEAD'):
        raise ValueError(f'{tag} must point to HEAD.')

    revision = commit.decode().strip()
    metadata = tomllib.loads(git('show', f'{revision}:pyproject.toml').decode())
    if metadata['project']['version'] != tag[1:]:
        raise ValueError(f'{tag} must match the tagged pyproject.toml version.')
    return revision


def publish(tag: str, check_only: str) -> None:
    """
    Build and check tagged artifacts, uploading only on explicit opt-in.
    """
    if check_only not in ('0', '1'):
        raise ValueError('PUBLISH_CHECK_ONLY must be 0 or 1.')
    commit = release_commit(tag)

    root = Path('var/release').resolve()
    root.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix=f'{tag}-', dir=root))
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        source = Path(temporary) / 'source'
        source.mkdir()
        archive = Path(temporary) / 'source.tar'
        with archive.open('wb') as stream:
            subprocess.run(
                ('git', 'archive', '--format=tar', commit),
                stdout=stream,
                check=True,
            )
        subprocess.run(('tar', '-xf', archive, '-C', source), check=True)
        subprocess.run(
            (sys.executable, '-m', 'build', '--outdir', output, source),
            check=True,
        )

    wheels = list(output.glob('*.whl'))
    sdists = list(output.glob('*.tar.gz'))
    if len(wheels) != 1 or len(sdists) != 1:
        raise ValueError(f'Expected one wheel and one source distribution in {output}.')

    artifacts = (*wheels, *sdists)
    subprocess.run(
        (sys.executable, '-m', 'twine', 'check', '--strict', *artifacts),
        check=True,
    )
    for artifact in artifacts:
        print(artifact, flush=True)
    if check_only == '0':
        subprocess.run(
            (
                sys.executable,
                '-m',
                'twine',
                'upload',
                '--repository-url',
                'https://upload.pypi.org/legacy/',
                *artifacts,
            ),
            check=True,
        )


if __name__ == '__main__':
    try:
        publish(
            os.environ.get('RELEASE_TAG', ''), os.environ.get('PUBLISH_CHECK_ONLY', '1')
        )
    except (ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
