"""
Register repository guides as MkDocs pages.
"""

import re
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


def on_files(files: Files, config: MkDocsConfig) -> Files:
    """
    Add the project README, changelog, and packaged guides to the site.
    """
    root = Path(__file__).resolve().parents[1]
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
    if page.file.generated_by != 'src/docs_hooks.py':
        return markdown

    root = Path(__file__).resolve().parents[1]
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
