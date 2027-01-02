"""
Read GitHub resources and publish pull requests through the GitHub CLI.

Use GH_REPO for repository operations. Pull request searches consider open
requests from the same repository. Callers supply any additional policy
through the lookup callback used for both initial lookup and recovery.
"""

import json
import os
import subprocess
from collections.abc import Callable
from enum import StrEnum
from urllib.parse import urlencode

from automation.remote import run_command


class PullRequestState(StrEnum):
    """
    GitHub pull request states.

    Attributes:
        OPEN: The pull request remains open.
        CLOSED: The pull request was closed or merged.
    """

    OPEN = 'open'
    CLOSED = 'closed'


def _read_json(*args: str) -> object:
    """
    Decode a GitHub API response without exposing malformed content.

    Args:
        *args: GitHub API options and resource path in order.

    Returns:
        The decoded JSON value.

    Raises:
        ValueError: The CLI returned invalid JSON or malformed text.
        subprocess.CalledProcessError: The GitHub request failed.
    """
    output = run_command(('gh', 'api', *args))
    try:
        return json.loads(output)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ValueError('Invalid JSON from the GitHub API.') from None


def read_resource(path: str) -> dict:
    """
    Read a single GitHub API resource.

    Args:
        path: API path including any query parameters.

    Returns:
        The requested JSON object.

    Raises:
        ValueError: The response was not a JSON object.
        subprocess.CalledProcessError: The GitHub request failed.
    """
    resource = _read_json(path)
    if not isinstance(resource, dict):
        raise ValueError('Expected a GitHub API object.')
    return resource


def read_pages(path: str) -> list[dict]:
    """
    Collect records from all pages of a GitHub list endpoint.

    Args:
        path: API path including any query parameters.

    Returns:
        Records in page order, or an empty list for an empty result.

    Raises:
        ValueError: A page or record had an unexpected shape.
        subprocess.CalledProcessError: The GitHub request failed.
    """
    pages = _read_json('--paginate', '--slurp', path)
    if not isinstance(pages, list):
        raise ValueError('Expected GitHub API pages.')
    records = []
    for page in pages:
        if not isinstance(page, list) or not all(isinstance(row, dict) for row in page):
            raise ValueError('Expected a GitHub API page of objects.')
        records.extend(page)
    return records


def list_open_pull_requests(base: str, head: str | None = None) -> list[dict]:
    """
    List open pull requests from the configured repository.

    Args:
        base: Destination branch name.
        head: Optional exact source branch name.

    Returns:
        Matching requests in API order. Forks and deleted source repositories
        are excluded.

    Raises:
        ValueError: A response cannot safely identify a pull request.
        subprocess.CalledProcessError: The lookup failed.
    """
    repository = os.environ['GH_REPO']
    filters = {
        'state': PullRequestState.OPEN,
        'base': base,
        'per_page': '100',
    }
    if head is not None:
        owner = repository.partition('/')[0]
        filters['head'] = f'{owner}:{head}'
    path = f'repos/{repository}/pulls?{urlencode(filters)}'
    matches = []
    for pr in read_pages(path):
        source = pr.get('head')
        if not isinstance(source, dict):
            raise ValueError('Missing pull request head.')
        repo = source.get('repo')
        if repo is None:
            continue
        if not isinstance(repo, dict) or not isinstance(repo.get('full_name'), str):
            raise ValueError('Invalid pull request repository.')
        if repo['full_name'] != repository:
            continue
        if not (
            isinstance(source.get('ref'), str)
            and isinstance(pr.get('base'), dict)
            and pr['base'].get('ref') == base
            and isinstance(pr.get('number'), int)
            and isinstance(pr.get('title'), str)
        ):
            raise ValueError('Invalid pull request record.')
        if head is None or source['ref'] == head:
            matches.append(pr)
    return matches


def find_open_pull_request(head: str, base: str) -> dict | None:
    """
    Look up an open pull request for a branch pair.

    Args:
        head: Source branch name.
        base: Destination branch name.

    Returns:
        The first same-repository match, or None after a successful miss.
    """
    matches = list_open_pull_requests(base, head)
    if matches:
        return matches[0]
    return None


def create_pull_request(head: str, base: str, title: str, body: str) -> None:
    """
    Open a pull request in the configured repository.

    Args:
        head: Source branch name.
        base: Destination branch name.
        title: Title for the new request.
        body: Description for the new request.

    Raises:
        subprocess.CalledProcessError: The CLI could not confirm creation.
    """
    run_command(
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
        display_output=True,
    )


def update_pull_request_title(pr: dict, title: str) -> None:
    """
    Edit a changed title while preserving the existing description.

    Args:
        pr: Existing pull request containing its number and current title.
        title: Desired title.

    Raises:
        subprocess.CalledProcessError: The title update failed.
    """
    if pr['title'] != title:
        run_command(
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
            display_output=True,
        )


def ensure_pull_request(
    head: str,
    base: str,
    title: str,
    body: str | None = None,
    lookup: Callable[[str, str], dict | None] | None = None,
) -> None:
    """
    Reuse an open pull request or create one after a successful miss.

    Args:
        head: Source branch name.
        base: Destination branch name.
        title: Desired title for a new or existing request.
        body: Description for creation only. Defaults to the title.
        lookup: Resolve head and base to a request or None. Defaults to
            same-repository lookup. Errors must propagate to prevent duplicates.

    Raises:
        subprocess.CalledProcessError: Lookup or editing failed, or creation
            failed without a matching request on the second lookup.
        ValueError: The lookup returned malformed data or rejected a conflict.
    """
    if lookup is None:
        lookup = find_open_pull_request
    existing = lookup(head, base)
    if existing is not None:
        update_pull_request_title(existing, title)
        return
    if body is None:
        body = title
    try:
        create_pull_request(head, base, title, body)
    except subprocess.CalledProcessError:
        existing = lookup(head, base)
        if existing is None:
            raise
        update_pull_request_title(existing, title)
