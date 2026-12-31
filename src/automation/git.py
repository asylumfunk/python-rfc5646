"""
Run Git commands and query the current repository independently of release policy.

Use raw bytes for binary data, exact text for files and messages, and stripped
output for revision queries. Only explicitly remote commands use CI credentials.

Attributes:
    BRANCH_REF_FORMAT: Fully qualified local branch reference.
    TAG_REF_FORMAT: Fully qualified tag reference.
    TAG_COMMIT_REF_FORMAT: Tag reference peeled to a commit.
    TAG_REVISION_RANGE_FORMAT: Commits after a tag through a revision.
    REMOTE_BRANCH_REF_FORMAT: Remote-tracking branch on origin.
    OPERATION_MARKERS: Per-worktree Git state for unfinished operations.
"""

import os
import re
import subprocess
import sys
from pathlib import Path

BRANCH_REF_FORMAT = 'refs/heads/{branch}'
TAG_REF_FORMAT = 'refs/tags/{tag}'
TAG_COMMIT_REF_FORMAT = 'refs/tags/{tag}^{{commit}}'
TAG_REVISION_RANGE_FORMAT = 'refs/tags/{tag}..{revision}'
REMOTE_BRANCH_REF_FORMAT = 'origin/{branch}'
OPERATION_MARKERS = (
    'MERGE_HEAD',
    'CHERRY_PICK_HEAD',
    'REVERT_HEAD',
    'BISECT_START',
    'rebase-apply',
    'rebase-merge',
    'sequencer',
)


def run_bytes(*args: str, remote: bool = False) -> bytes:
    """
    Execute Git and return stdout unchanged.

    Args:
        *args: Git options, command and arguments in invocation order.
        remote: Use the job credential helper in GitHub Actions and redact
            credentials from remote diagnostics.

    Returns:
        Raw output, including any trailing newlines.

    Raises:
        subprocess.CalledProcessError: Git returned a nonzero status.
    """
    options = ()
    if remote and os.environ.get('GITHUB_ACTIONS') == 'true':
        options = (
            '-c',
            'credential.helper=',
            '-c',
            'credential.helper=!gh auth git-credential',
        )
    command = ('git', *options, *args)
    if not remote:
        return subprocess.check_output(command)

    result = subprocess.run(command, capture_output=True, check=False)
    if result.stderr:
        result.stderr = _redact_credentials(result.stderr)
        sys.stderr.write(result.stderr.decode(errors='replace'))
    result.check_returncode()
    return result.stdout


def _redact_credentials(diagnostic: bytes) -> bytes:
    """
    Remove GitHub tokens and HTTP URL credentials from Git diagnostics.

    Args:
        diagnostic: Standard error from a remote operation.

    Returns:
        Diagnostic bytes with credential values replaced.
    """
    diagnostic = re.sub(
        rb'(https?://)[^/\s]+@', rb'\1[redacted]@', diagnostic, flags=re.I
    )
    for name in ('GH_TOKEN', 'GITHUB_TOKEN'):
        token = os.environ.get(name)
        if token:
            diagnostic = diagnostic.replace(token.encode(), b'[redacted]')
    return diagnostic


def read_text(*args: str, remote: bool = False) -> str:
    """
    Decode Git output as UTF-8 without normalizing whitespace.

    Args:
        *args: Arguments passed to Git in order.
        remote: Whether the command contacts the remote.

    Returns:
        Exact decoded output, including line endings.
    """
    return run_bytes(*args, remote=remote).decode()


def read_revision(*args: str) -> str:
    """
    Read the result of a revision query.

    Args:
        *args: Git command and arguments producing revision identifiers.

    Returns:
        Revision output with surrounding whitespace removed.
    """
    return read_text(*args).strip()


def succeeds(*args: str) -> bool:
    """
    Run a Git predicate for which status one means false.

    Args:
        *args: Predicate command and arguments in order.

    Returns:
        True for status zero and False for status one.

    Raises:
        subprocess.CalledProcessError: Git returned any other status.
    """
    command = ('git', *args)
    result = subprocess.run(command, check=False)
    if result.returncode not in (0, 1):
        raise subprocess.CalledProcessError(result.returncode, command)
    return result.returncode == 0


def diff_is_empty(*args: str) -> bool:
    """
    Check a Git diff without printing it.

    Args:
        *args: Diff options, revisions and paths in Git argument order.

    Returns:
        True when the selected inputs have no differences.
    """
    return succeeds('diff', '--quiet', *args)


def is_ancestor(old: str, new: str) -> bool:
    """
    Check whether a commit is reachable from another revision.

    Args:
        old: Potential ancestor revision.
        new: Revision whose history to search.

    Returns:
        True if the revisions are equal or old is an ancestor of new.
    """
    return succeeds('merge-base', '--is-ancestor', old, new)


def remote_branch_tip(branch: str) -> str:
    """
    Find a branch on origin without updating local tracking refs.

    Args:
        branch: Branch name without the refs/heads/ prefix.

    Returns:
        The exact branch tip or an empty string if the branch is absent.
    """
    ref = BRANCH_REF_FORMAT.format(branch=branch)
    output = read_text('ls-remote', '--refs', 'origin', ref, remote=True)
    for line in output.splitlines():
        revision, name = line.split('\t', 1)
        if name == ref:
            return revision
    return ''


def push_branch(
    branch: str,
    previous: str | None = None,
    tag: str | None = None,
    *,
    source: str = 'HEAD',
) -> None:
    """
    Push a revision to a branch on origin, optionally with an atomic tag.

    Args:
        branch: Destination branch name without the refs/heads/ prefix.
        previous: Expected remote tip. An empty string requires the branch
            to be absent. None omits the lease.
        tag: Local tag name to publish atomically with the branch, if supplied.
        source: Local revision to publish, defaulting to HEAD.

    Raises:
        ValueError: An empty source would request branch deletion.
        subprocess.CalledProcessError: Git rejected the lease or push.
    """
    if not source:
        raise ValueError('A branch push requires a source revision.')
    ref = BRANCH_REF_FORMAT.format(branch=branch)
    options = []
    refs = [
        f'{source}:{ref}',
    ]
    if tag is not None:
        options.append('--atomic')
        refs.append(TAG_REF_FORMAT.format(tag=tag))
    if previous is not None:
        options.append(f'--force-with-lease={ref}:{previous}')
    run_bytes('push', *options, 'origin', *refs, remote=True)


def current_branch() -> str:
    """
    Identify the checked-out local branch.

    Returns:
        The short branch name, or an empty string for detached HEAD.
    """
    return read_text('branch', '--show-current').removesuffix('\n')


def is_worktree_clean() -> bool:
    """
    Check the index and working directory without refreshing the index on disk.

    Returns:
        True when there are no staged, unstaged or untracked changes.
        Ignored files are allowed.
    """
    return not read_text(
        '--no-optional-locks', 'status', '--porcelain=v1', '--untracked-files=all'
    )


def has_unfinished_operation() -> bool:
    """
    Check the current worktree's Git directory for pending operations.

    Returns:
        True during a merge, cherry-pick, revert, bisect, patch application
        or rebase, including pauses with a clean index.
    """
    directory = Path(read_text('rev-parse', '--absolute-git-dir').removesuffix('\n'))
    return any((directory / marker).exists() for marker in OPERATION_MARKERS)
