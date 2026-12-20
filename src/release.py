"""
Prepare, validate, and publish stable releases.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from datetime import UTC
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from urllib.error import HTTPError
from urllib.error import URLError
from urllib.parse import quote
from urllib.request import urlopen

NUMBER = r'(0|[1-9][0-9]*)'
VERSION_PATTERN = rf'{NUMBER}\.{NUMBER}\.{NUMBER}'
METADATA = Path('pyproject.toml')
CHANGELOG = Path('CHANGELOG.markdown')
MAIN = 'main'
RELEASE_PREFIX = 'release/'
CANDIDATE = RELEASE_PREFIX + 'candidate'
PRODUCTION = RELEASE_PREFIX + 'stable'
NOMINATION = RELEASE_PREFIX + 'prepare'
HOTFIX_PREFIX = RELEASE_PREFIX + 'hotfix/'
SYNC_PREFIX = RELEASE_PREFIX + 'sync/'
BACKPORT_PREFIX = RELEASE_PREFIX + 'backport/'
SYNC_BRANCH = SYNC_PREFIX + 'current'
BACKPORT_BRANCH = BACKPORT_PREFIX + 'current'


class VersionBumpMode(StrEnum):
    """
    Version increment modes accepted by release automation.
    """

    AUTO = 'auto'
    MAJOR = 'major'
    MINOR = 'minor'
    PATCH = 'patch'


class ReleaseCommand(StrEnum):
    """
    Commands accepted by the release automation CLI.
    """

    PUBLISH_PYPI = 'publish-pypi'
    VALIDATE_REVISION = 'validate-revision'
    NEXT_VERSION = 'next-version'
    UPDATE_VERSION = 'update-version'
    UPDATE_CHANGELOG = 'update-changelog'
    PREPARE_CANDIDATE = 'prepare-candidate'


class ReleaseTransition(StrEnum):
    """
    Permitted release transitions and their merge subjects.
    """

    DEVELOPMENT = 'development'
    NOMINATE = 'nominate release candidate'
    PROMOTE = 'promote release candidate'
    HOTFIX = 'escalate release candidate'
    SYNCHRONIZE = 'synchronize release candidate'
    BACKPORT = 'backport release candidate'


def classify_transition(pr: dict) -> ReleaseTransition | None:
    """
    Classify permitted pull request source and destination branches.
    """
    base = pr['base']['ref']
    head = pr.get('head', {}).get('ref', '')
    if base == CANDIDATE:
        if head == NOMINATION:
            return ReleaseTransition.NOMINATE
        if head == PRODUCTION or head.startswith(SYNC_PREFIX):
            return ReleaseTransition.SYNCHRONIZE
    elif base == PRODUCTION:
        if head == CANDIDATE:
            return ReleaseTransition.PROMOTE
        if head.startswith(HOTFIX_PREFIX):
            return ReleaseTransition.HOTFIX
    elif base == MAIN:
        if head == PRODUCTION or head.startswith(BACKPORT_PREFIX):
            return ReleaseTransition.BACKPORT
        if not head.startswith(RELEASE_PREFIX):
            return ReleaseTransition.DEVELOPMENT
    return None


def git(*args: str, remote: bool = False) -> bytes:
    """
    Return Git output, using job credentials for remote operations in CI.
    """
    options = ()
    if remote and os.environ.get('GITHUB_ACTIONS') == 'true':
        options = (
            '-c',
            'credential.helper=',
            '-c',
            'credential.helper=!gh auth git-credential',
        )
    return subprocess.check_output(('git', *options, *args))


def git_text(*args: str, remote: bool = False) -> str:
    """
    Return Git output as stripped text for command and reference lookups.
    """
    return git(*args, remote=remote).decode().strip()


def git_succeeds(*args: str) -> bool:
    """
    Interpret Git predicate status, distinguishing false from command errors.
    """
    command = ('git', *args)
    result = subprocess.run(command, check=False)
    if result.returncode not in (0, 1):
        raise subprocess.CalledProcessError(result.returncode, command)
    return result.returncode == 0


def project_version(document: dict[str, object]) -> str:
    """
    Read and validate the version in parsed project metadata.
    """
    project = document.get('project')
    value = project.get('version') if isinstance(project, dict) else None
    if not isinstance(value, str):
        raise ValueError('Missing or invalid project.version.')
    version_tuple(value)
    return value


def revision_version(ref: str) -> str:
    """
    Read package version metadata from a Git revision.
    """
    return project_version(tomllib.loads(git('show', f'{ref}:{METADATA}').decode()))


def published_release(production: str) -> bool:
    """
    Confirm the tagged production version has both distributions on PyPI.
    """
    document = tomllib.loads(git('show', f'{production}:{METADATA}').decode())
    version = project_version(document)
    name = document['project']['name']
    ref = f'refs/tags/v{version}'
    peeled = f'{ref}^{{}}'
    refs = {
        branch: revision
        for revision, branch in (
            line.split('\t', 1)
            for line in git_text(
                'ls-remote', '--tags', 'origin', ref, peeled, remote=True
            ).splitlines()
        )
    }
    if refs.get(peeled, refs.get(ref)) != production:
        raise ValueError(f'Production tag v{version} must point to {production}.')
    url = f'https://pypi.org/pypi/{quote(name, safe="")}/{version}/json'
    try:
        with urlopen(url, timeout=15) as response:
            data = json.load(response)
    except HTTPError as error:
        if error.code == 404:
            return False
        raise ValueError(
            f'Unable to verify PyPI publication of {name} {version}: HTTP {error.code}.'
        ) from error
    except (URLError, OSError, ValueError) as error:
        raise ValueError(
            f'Unable to verify PyPI publication of {name} {version}.'
        ) from error
    if (
        not isinstance(data, dict)
        or not isinstance(data.get('info'), dict)
        or not isinstance(data.get('urls'), list)
    ):
        raise ValueError(f'Invalid PyPI release response for {name} {version}.')
    info = data['info']
    if (
        info.get('version') != version
        or not isinstance(info.get('name'), str)
        or re.sub(r'[-_.]+', '-', info['name']).lower()
        != re.sub(r'[-_.]+', '-', name).lower()
    ):
        raise ValueError(f'PyPI release metadata does not match {name} {version}.')
    files = data['urls']
    if any(
        not isinstance(file, dict)
        or not isinstance(file.get('packagetype'), str)
        or not isinstance(file.get('yanked'), bool)
        for file in files
    ):
        raise ValueError(f'Invalid PyPI distribution data for {name} {version}.')
    available = {file['packagetype'] for file in files if not file['yanked']}
    return {'bdist_wheel', 'sdist'} <= available


def parse_changelog(text: str) -> tuple[str, list[str], list[re.Match[str]]]:
    """
    Extract the changelog body, reference links and version sections.

    Section spans refer to the body without reference links, allowing callers
    to replace notes while retaining surrounding headings and release history.
    """
    link_pattern = r'^\[[^\n]+?\]: .+$'
    links = re.findall(link_pattern, text, re.M)
    body = re.sub(link_pattern + r'\n?', '', text, flags=re.M).rstrip()
    sections = list(
        re.finditer(
            r'^(?P<heading>## \[(?P<version>[^\]\n]+)\][^\n]*)'
            r'(?:\n|\Z)(?P<notes>.*?)(?=^## |\Z)',
            body,
            re.M | re.S,
        )
    )
    return body, links, sections


def format_changelog(body: str, links: list[str]) -> str:
    """
    Render a changelog body followed by its reference links.
    """
    if links:
        return body.rstrip() + '\n\n' + '\n'.join(links) + '\n'
    return body.rstrip() + '\n'


def tag_message(tag: str, ref: str = 'HEAD') -> str:
    """
    Format a release annotation from the specified commit's changelog.
    """
    if not re.fullmatch(rf'v{VERSION_PATTERN}', tag):
        raise ValueError(f'Invalid release tag: {tag}')
    text = git('show', f'{ref}:{CHANGELOG}').decode()
    _, _, sections = parse_changelog(text)
    entries = [section for section in sections if section['version'] == tag[1:]]
    if len(entries) != 1:
        raise ValueError(f'Expected exactly one changelog entry for {tag}.')
    notes = entries[0]['notes'].strip()
    notes = re.sub(
        r'^### (.+)(?:\n[ \t]*)*$',
        lambda match: f'{match[1]}\n' + '=' * len(match[1]),
        notes,
        flags=re.M,
    )
    subject = f'build(release): {tag}'
    return f'{subject}\n\n{notes}' if notes else subject


def release_commit(tag: str) -> str:
    """
    Resolve a stable release tag at HEAD and validate its package version.
    """
    if not re.fullmatch(rf'v{VERSION_PATTERN}', tag):
        raise ValueError('Set RELEASE_TAG to a stable tag such as v0.1.0.')

    commit = git('rev-parse', '--verify', f'refs/tags/{tag}^{{commit}}')
    if commit != git('rev-parse', 'HEAD'):
        raise ValueError(f'{tag} must point to HEAD.')

    revision = commit.decode().strip()
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        git('merge-base', '--is-ancestor', revision, f'origin/{PRODUCTION}')
    if revision_version(revision) != tag[1:]:
        raise ValueError(f'{tag} must match the tagged pyproject.toml version.')
    return revision


def version_tuple(value: str) -> tuple[int, int, int]:
    """
    Parse a stable semantic version.
    """
    match = re.fullmatch(VERSION_PATTERN, value)
    if not match:
        raise ValueError(f'Invalid stable version: {value}')
    return int(match[1]), int(match[2]), int(match[3])


def release_history(ref: str = 'HEAD') -> tuple[str, list[str]]:
    """
    Find the highest reachable stable tag and all commits after it.
    """
    revision = (
        git('rev-parse', '--verify', '--end-of-options', f'{ref}^{{commit}}')
        .decode()
        .strip()
    )
    tags = git('tag', '--merged', revision).decode().splitlines()
    stable = [tag for tag in tags if re.fullmatch(rf'v{VERSION_PATTERN}', tag)]
    tag = max(stable, key=lambda item: version_tuple(item[1:]), default='')
    selection = f'refs/tags/{tag}..{revision}' if tag else revision
    messages = git('log', '-z', '--format=%B', selection).decode().split('\0')
    return tag[1:] if tag else '0.0.0', [
        message for message in messages if message.strip()
    ]


def next_version(
    mode: VersionBumpMode = VersionBumpMode.AUTO, ref: str = 'HEAD'
) -> str:
    """
    Calculate the next stable version from commit messages or an explicit mode.
    """
    try:
        mode = VersionBumpMode(mode)
    except ValueError as error:
        raise ValueError(f'Invalid bump mode: {mode}') from error
    previous, messages = release_history(ref)
    parts = list(version_tuple(previous))
    if mode == VersionBumpMode.AUTO:
        level = 0
        for message in messages:
            subject = message.splitlines()[0]
            if re.match(r'^[\w-]+(?:\([^\n]+\))?!: ', subject) or re.search(
                r'^BREAKING[ -]CHANGE: ', message, re.MULTILINE
            ):
                level = 3
            elif re.match(r'^feat(?:\([^\n]+\))?: ', subject):
                level = max(level, 2)
            elif re.match(r'^fix(?:\([^\n]+\))?: ', subject):
                level = max(level, 1)
    else:
        level = 3 - tuple(VersionBumpMode)[1:].index(mode)
    if level:
        index = 3 - level
        parts[index] += 1
        parts[index + 1 :] = [0] * (2 - index)
    return '.'.join(map(str, parts))


def recorded_version() -> str:
    """
    Read the authoritative package version.
    """
    return project_version(tomllib.loads(METADATA.read_text()))


def replace_project_version(text: str, value: str) -> str:
    """
    Replace the conventional project version assignment and verify the result.
    """
    version_tuple(value)
    document = tomllib.loads(text)
    previous = project_version(document)
    section = re.search(
        r'^[ \t]*\[project\][ \t]*(?:#[^\n]*)?\n.*?(?=^[ \t]*\[|\Z)',
        text,
        re.M | re.S,
    )
    if section is None:
        raise ValueError('Missing conventional project table.')
    updated, count = re.subn(
        rf"""^([ \t]*version[ \t]*=[ \t]*)(['"])({re.escape(previous)})\2"""
        r'(?=[ \t]*(?:#[^\n]*)?$)',
        lambda match: f'{match[1]}{match[2]}{value}{match[2]}',
        section[0],
        flags=re.M,
    )
    if count != 1:
        raise ValueError('Cannot update project version.')
    result = text[: section.start()] + updated + text[section.end() :]
    document['project']['version'] = value
    if tomllib.loads(result) != document:
        raise ValueError(
            'Cannot update project version without changing other metadata.'
        )
    return result


def update_version(value: str) -> None:
    """
    Increase the project version while preserving TOML formatting.
    """
    text = METADATA.read_text()
    previous = project_version(tomllib.loads(text))
    if version_tuple(value) <= version_tuple(previous):
        raise ValueError(f'Version must increase from {previous}.')
    METADATA.write_text(replace_project_version(text, value))


def changelog_sections(sections: list[re.Match[str]]) -> dict[str, re.Match[str]]:
    """
    Index version sections, rejecting ambiguous changelog history.
    """
    indexed = {}
    for section in sections:
        version = section['version']
        if version in indexed:
            raise ValueError(f'Changelog contains duplicate section {version}.')
        indexed[version] = section
    return indexed


def validate_release_notes(value: str, text: str) -> None:
    """
    Require an unambiguous changelog section for the prospective release.
    """
    version_tuple(value)
    _, _, sections = parse_changelog(text)
    if value not in changelog_sections(sections):
        raise ValueError(f'Expected exactly one changelog entry for v{value}.')


def insert_unreleased(body: str, section: re.Match[str] | None, entry: str) -> str:
    """
    Replace Unreleased or insert it above published history.
    """
    if section:
        return body[: section.start()] + entry + body[section.end() :]
    heading = re.search(r'^## ', body, re.M)
    index = heading.start() if heading else len(body)
    return body[:index].rstrip() + '\n\n' + entry + body[index:]


def update_changelog(value: str, ref: str = 'HEAD') -> None:
    """
    Move Unreleased notes into a dated release and refresh comparison links.
    """
    version_tuple(value)
    previous, messages = release_history(ref)
    text = CHANGELOG.read_text() if CHANGELOG.exists() else '# Changelog\n'
    body, links, sections = parse_changelog(text)
    indexed = changelog_sections(sections)
    if value in indexed:
        raise ValueError(f'Changelog already contains {value}.')
    unreleased = indexed.get('Unreleased')
    notes = unreleased['notes'].strip() if unreleased else ''
    if not re.search(r'^\s*[-*+] |^\s*\d+\. |^(?!\s*#)\S', notes, re.M):
        notes = '\n'.join(f'- {message.splitlines()[0]}' for message in messages)
    date = datetime.now(UTC).date().isoformat()
    entry = f'## [Unreleased]\n\n## [{value}] - {date}\n\n{notes}\n\n'
    body = insert_unreleased(body, unreleased, entry)
    repository = tomllib.loads(METADATA.read_text())['project']['urls']['Repository']
    links = [link for link in links if not link.startswith('[Unreleased]:')]
    release_url = (
        f'{repository}/compare/v{previous}...v{value}'
        if previous != '0.0.0'
        else f'{repository}/releases/tag/v{value}'
    )
    links[:0] = [
        f'[Unreleased]: {repository}/compare/v{value}...HEAD',
        f'[{value}]: {release_url}',
    ]
    CHANGELOG.write_text(format_changelog(body, links))


def changelog_entries(notes: str) -> list[tuple[str, re.Match[str]]]:
    """
    Identify complete list entries and their enclosing category headings.
    """
    entries = []
    category = ''
    for block in re.finditer(
        r'^### [^\n]+|^(?:[-*+]|\d+[.)])[ \t]+.*?'
        r'(?=^(?:### |(?:[-*+]|\d+[.)])[ \t]+)|\Z)',
        notes,
        re.M | re.S,
    ):
        if block[0].startswith('### '):
            category = block[0].strip()
        else:
            entries.append((category, block))
    return entries


def unreleased_notes(notes: str, published: list[str]) -> str:
    """
    Remove complete entries published under the same category.
    """
    released = {
        (category, entry[0].strip())
        for section in published
        for category, entry in changelog_entries(section)
    }
    for category, entry in reversed(changelog_entries(notes)):
        if (category, entry[0].strip()) in released:
            notes = notes[: entry.start()] + notes[entry.end() :]
    return notes.strip()


def reconcile_metadata(production: str, target: str, candidate: bool) -> None:
    """
    Reconcile published history and destination release notes.
    """

    def snapshot(ref: str, path: Path) -> str:
        return git('show', f'{ref}:{path}').decode()

    published = snapshot(production, CHANGELOG)
    destination = snapshot(target, CHANGELOG)
    current = revision_version(production)
    pending = revision_version(target)
    body, links, published_entries = parse_changelog(published)
    _, _, target_entries = parse_changelog(destination)
    production_sections = changelog_sections(published_entries)
    target_sections = changelog_sections(target_entries)
    section = target_sections.get(pending if candidate else 'Unreleased')
    notes = section['notes'].strip() if section else ''
    if not candidate:
        released = [
            section['notes']
            for key, section in production_sections.items()
            if key != 'Unreleased' and version_tuple(key) > version_tuple(pending)
        ]
        notes = unreleased_notes(notes, released)
    unreleased = production_sections.get('Unreleased')
    heading = unreleased['heading'] if unreleased else '## [Unreleased]'
    entry = f'{heading}\n\n{notes}'.rstrip() + '\n\n'
    body = insert_unreleased(body, unreleased, entry)
    conflicts = git('diff', '--name-only', '--diff-filter=U').decode().splitlines()
    if str(METADATA) in conflicts:
        # Merge non-version changes normally after normalizing the version field.
        base = git('merge-base', production, target).decode().strip()

        def normalized(ref: str) -> str:
            return replace_project_version(snapshot(ref, METADATA), current)

        with tempfile.TemporaryDirectory() as directory:
            paths = [
                Path(directory) / name for name in ('target', 'base', 'production')
            ]
            for path, ref in zip(paths, (target, base, production), strict=True):
                path.write_text(normalized(ref))
            result = subprocess.run(
                ('git', 'merge-file', '-p', *paths),
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode:
                raise ValueError('Resolve non-version metadata conflicts manually.')
            if project_version(tomllib.loads(result.stdout)) != current:
                raise ValueError('Merged metadata does not match production version.')
            updated = result.stdout
    else:
        updated = replace_project_version(METADATA.read_text(), current)
    if not any(link.startswith('[Unreleased]:') for link in links):
        repository = tomllib.loads(updated)['project']['urls']['Repository']
        links.insert(0, f'[Unreleased]: {repository}/compare/v{current}...HEAD')
    METADATA.write_text(updated)
    CHANGELOG.write_text(format_changelog(body, links))
    if candidate:
        value = (
            pending
            if version_tuple(pending) > version_tuple(current)
            else next_version(VersionBumpMode.PATCH, production)
        )
        update_version(value)
        update_changelog(value, production)


def build_distributions(commit: str, tag: str) -> tuple[Path, Path]:
    """
    Build and check distributions from an immutable Git snapshot.
    """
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

    artifacts = (wheels[0], sdists[0])
    subprocess.run(
        (sys.executable, '-m', 'twine', 'check', '--strict', *artifacts),
        check=True,
    )
    return artifacts


def publish(tag: str, check_only: str) -> None:
    """
    Build and check tagged artifacts, uploading only on explicit opt-in.
    """
    if check_only not in ('0', '1'):
        raise ValueError('PUBLISH_CHECK_ONLY must be 0 or 1.')
    commit = release_commit(tag)

    artifacts = build_distributions(commit, tag)
    for artifact in artifacts:
        print(artifact, flush=True)
    if check_only == '0':
        subprocess.run(
            (
                sys.executable,
                '-m',
                'twine',
                'upload',
                '--skip-existing',
                '--repository-url',
                'https://upload.pypi.org/legacy/',
                *artifacts,
            ),
            check=True,
        )


def validate(value: str, commit: str) -> None:
    """
    Build and install both candidate archives from a tracked source snapshot.
    """
    artifacts = build_distributions(commit, f'v{value}')
    output = artifacts[0].parent
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        for index, artifact in enumerate(artifacts):
            environment = Path(temporary) / f'install-{index}'
            subprocess.run((sys.executable, '-m', 'venv', environment), check=True)
            python = environment / 'bin/python'
            subprocess.run(
                (python, '-m', 'pip', 'install', '--no-deps', artifact), check=True
            )
            subprocess.run(
                (
                    python,
                    '-I',
                    '-c',
                    'import rfc5646; from importlib.metadata import version; '
                    'import sys; assert version("rfc5646") == sys.argv[1]',
                    value,
                ),
                check=True,
            )
    print(f'Validated distributions in {output}')


def prepare(mode: VersionBumpMode, minimum: str | None = None) -> None:
    """
    Update release metadata in the isolated candidate checkout.
    """
    value = next_version(mode)
    if minimum and version_tuple(minimum) > version_tuple(value):
        value = minimum
    recorded = recorded_version()
    if version_tuple(value) > version_tuple(recorded):
        update_version(value)
        update_changelog(value)


def main() -> None:
    """
    Dispatch the local release commands.
    """
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser(ReleaseCommand.PUBLISH_PYPI)
    commands.add_parser(ReleaseCommand.VALIDATE_REVISION).add_argument('revision')
    calculate = commands.add_parser(ReleaseCommand.NEXT_VERSION)
    calculate.add_argument(
        'mode',
        nargs='?',
        type=VersionBumpMode,
        choices=VersionBumpMode,
        default=VersionBumpMode.AUTO,
    )
    calculate.add_argument('--ref', default='HEAD')
    for name in (ReleaseCommand.UPDATE_VERSION, ReleaseCommand.UPDATE_CHANGELOG):
        commands.add_parser(name).add_argument('version')
    make = commands.add_parser(ReleaseCommand.PREPARE_CANDIDATE)
    make.add_argument(
        'mode',
        nargs='?',
        type=VersionBumpMode,
        choices=VersionBumpMode,
        default=VersionBumpMode.AUTO,
    )
    make.add_argument('--minimum-version')
    arguments = parser.parse_args()
    command = ReleaseCommand(arguments.command)
    try:
        if command == ReleaseCommand.NEXT_VERSION:
            print(next_version(arguments.mode, arguments.ref))
        elif command == ReleaseCommand.UPDATE_VERSION:
            update_version(arguments.version)
        elif command == ReleaseCommand.UPDATE_CHANGELOG:
            update_changelog(arguments.version)
        elif command == ReleaseCommand.PREPARE_CANDIDATE:
            from pull_request import prepare_candidate

            prepare_candidate(arguments.mode, arguments.minimum_version)
        elif command == ReleaseCommand.VALIDATE_REVISION:
            commit = git_text(
                'rev-parse',
                '--verify',
                '--end-of-options',
                f'{arguments.revision}^{{commit}}',
            )
            validate(revision_version(commit), commit)
        elif command == ReleaseCommand.PUBLISH_PYPI:
            publish(
                os.environ.get('RELEASE_TAG', ''),
                os.environ.get('PUBLISH_CHECK_ONLY', '1'),
            )
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))


if __name__ == '__main__':
    main()
