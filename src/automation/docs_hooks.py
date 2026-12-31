"""
Register repository guides as MkDocs pages.

Attributes:
    REPOSITORY_ROOT: Checkout containing the guides and their link targets.
"""

import logging
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from posixpath import relpath
from urllib.parse import quote
from urllib.parse import unquote
from urllib.parse import urlsplit
from urllib.parse import urlunsplit

from mkdocs.config.defaults import MkDocsConfig
from mkdocs.structure.files import File
from mkdocs.structure.files import Files
from mkdocs.structure.pages import Page

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def on_files(files: Files, config: MkDocsConfig) -> Files:
    """
    Add the project README, changelog, and packaged guides to the site.
    """
    root = REPOSITORY_ROOT
    files.append(
        File.generated(
            config,
            'README.markdown',
            abs_src_path=str(root / 'README.markdown'),
        )
    )
    files.append(
        File.generated(
            config,
            'CHANGELOG.markdown',
            abs_src_path=str(root / 'CHANGELOG.markdown'),
        )
    )
    for section in (
        '',
        'subtag',
        'subtag/extension',
        'language',
        'script',
        'geography',
    ):
        guide = Path(section) / 'README.markdown'
        files.append(
            File.generated(
                config,
                (Path('reference') / guide).as_posix(),
                abs_src_path=str(root / 'src' / 'rfc5646' / guide),
            )
        )
    return files


def on_page_markdown(
    markdown: str, page: Page, config: MkDocsConfig, files: Files
) -> str:
    """
    Resolve inline links in repository guides before MkDocs renders them.
    """
    if page.file.generated_by != 'src/automation/docs_hooks.py':
        return markdown

    root = REPOSITORY_ROOT
    source = Path(page.file.abs_src_path)
    published = {
        Path(file.abs_src_path): file.src_uri
        for file in files
        if file.abs_src_path is not None and not file.inclusion.is_excluded()
    }

    def replace_link(match: re.Match[str]) -> str:
        url = urlsplit(match['url'])
        path = unquote(url.path)
        repository = urlsplit(config.repo_url)
        prefix = f'{repository.path.rstrip("/")}/blob/main/'
        if (
            url.scheme == repository.scheme
            and url.netloc == repository.netloc
            and path.startswith(prefix)
        ):
            target = (root / path[len(prefix) :]).resolve()
            if target not in published:
                return match[0]
            url = url._replace(scheme='', netloc='')
        elif url.scheme or url.netloc or not path or path.startswith('/'):
            return match[0]
        else:
            target = (source.parent / path).resolve()
        if target in published:
            site_path = relpath(published[target], Path(page.file.src_uri).parent)
            rewritten = url._replace(path=quote(site_path))
        elif target.is_relative_to(root) and target.is_file():
            repo_path = quote(target.relative_to(root).as_posix())
            github_url = f'{config.repo_url.rstrip("/")}/blob/main/{repo_path}'
            rewritten = urlsplit(github_url)._replace(
                query=url.query, fragment=url.fragment
            )
        else:
            return match[0]

        return f']({urlunsplit(rewritten)}'

    return re.sub(r'\]\((?P<url>[^\s)]+)', replace_link, markdown)


class RepositoryLinks(HTMLParser):
    """
    Collect file and directory links to the repository's main branch.
    """

    def __init__(self, repository: str) -> None:
        super().__init__()
        self.repository = urlsplit(repository)
        self.links: set[tuple[str, str, str]] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != 'a':
            return
        href = dict(attrs).get('href')
        if not href:
            return
        url = urlsplit(href)
        if (url.scheme, url.netloc) != (
            self.repository.scheme,
            self.repository.netloc,
        ):
            return
        for kind in ('blob', 'tree'):
            prefix = f'{self.repository.path.rstrip("/")}/{kind}/main/'
            if url.path.startswith(prefix):
                self.links.add((href, kind, unquote(url.path[len(prefix) :])))


def on_page_content(html: str, page: Page, config: MkDocsConfig, files: Files) -> str:
    """
    Warn about broken repository links in rendered documentation pages.
    """
    parser = RepositoryLinks(config.repo_url)
    parser.feed(html)
    parser.close()
    if not parser.links:
        return html

    root = REPOSITORY_ROOT
    tracked = set(
        subprocess.check_output(('git', 'ls-files', '-z'), cwd=root, text=True).split(
            '\0'
        )
    )
    logger = logging.getLogger('mkdocs')
    for href, kind, path in sorted(parser.links):
        if kind == 'blob':
            exists = path in tracked and (root / path).is_file()
        else:
            prefix = path.rstrip('/') + '/'
            exists = any(
                file.startswith(prefix) and (root / file).is_file() for file in tracked
            )
        if not exists:
            logger.warning('%s: broken repository link %s', page.file.src_uri, href)
    return html
