"""
Verify that MkDocs publishes the repository guides at their navigation paths.
"""

import unittest
from pathlib import Path

from markdown import markdown
from mkdocs.config import load_config
from mkdocs.structure.files import Files
from mkdocs.structure.files import get_files
from mkdocs.structure.pages import Page


class DocsHooksTests(unittest.TestCase):
    """
    Check the source and destination of each registered guide.
    """

    def test_registers_repository_guides_at_site_paths(self) -> None:
        root = Path(__file__).resolve().parents[3]
        config = load_config(config_file=str(root / 'mkdocs.yml'))
        files = Files([])
        self.assertIs(config.plugins.on_files(files, config=config), files)

        sources = {
            file.src_uri: Path(file.abs_src_path).relative_to(root).as_posix()
            for file in files
        }
        self.assertEqual(
            sources,
            {
                'README.markdown': 'README.markdown',
                'CHANGELOG.markdown': 'CHANGELOG.markdown',
                'reference/README.markdown': 'src/rfc5646/README.markdown',
                'reference/subtag/README.markdown': (
                    'src/rfc5646/subtag/README.markdown'
                ),
                'reference/subtag/extension/README.markdown': (
                    'src/rfc5646/subtag/extension/README.markdown'
                ),
                'reference/language/README.markdown': (
                    'src/rfc5646/language/README.markdown'
                ),
                'reference/script/README.markdown': (
                    'src/rfc5646/script/README.markdown'
                ),
                'reference/geography/README.markdown': (
                    'src/rfc5646/geography/README.markdown'
                ),
            },
        )

    def test_resolves_file_links_for_published_guides(self) -> None:
        root = Path(__file__).resolve().parents[3]
        config = load_config(config_file=str(root / 'mkdocs.yml'))
        files = config.plugins.on_files(get_files(config), config=config)
        github = f'{config.repo_url}/blob/main/'
        cases = (
            (
                'README.markdown',
                f'{github}CHANGELOG.markdown',
                'CHANGELOG.markdown',
            ),
            (
                'README.markdown',
                f'{github}CHANGELOG.markdown?view=1#unreleased',
                'CHANGELOG.markdown?view=1#unreleased',
            ),
            (
                'README.markdown',
                f'{github}.github/workflows/README.markdown',
                f'{github}.github/workflows/README.markdown',
            ),
            (
                'README.markdown',
                f'{config.repo_url}/blob/other/CHANGELOG.markdown',
                f'{config.repo_url}/blob/other/CHANGELOG.markdown',
            ),
            (
                'reference/subtag/README.markdown',
                '../../../docs/reference/rfc5646.txt',
                '../rfc5646.txt',
            ),
            (
                'reference/subtag/extension/README.markdown',
                '../../../../docs/reference/rfc6067.txt',
                '../../rfc6067.txt',
            ),
            (
                'README.markdown',
                'src/rfc5646/README.markdown',
                'reference/README.markdown',
            ),
            (
                'reference/subtag/README.markdown',
                '../geography/README.markdown',
                '../geography/README.markdown',
            ),
            (
                'reference/script/README.markdown',
                'iso15924.py',
                f'{github}src/rfc5646/script/iso15924.py',
            ),
            (
                'reference/script/README.markdown',
                '../data/scripts_iso-15924.txt',
                f'{github}src/rfc5646/data/scripts_iso-15924.txt',
            ),
            (
                'reference/README.markdown',
                '../../LICENSES/README.markdown?view=1#data-sources',
                f'{github}LICENSES/README.markdown?view=1#data-sources',
            ),
            (
                'reference/README.markdown',
                'missing.markdown',
                'missing.markdown',
            ),
            (
                'reference/README.markdown',
                '#locale-reference-files',
                '#locale-reference-files',
            ),
            (
                'reference/README.markdown',
                'https://example.org/guide',
                'https://example.org/guide',
            ),
        )
        for source, target, expected in cases:
            with self.subTest(source=source, target=target):
                page = Page(None, files.get_file_from_path(source), config)
                markdown = config.plugins.on_page_markdown(
                    f'[Link]({target})', page=page, config=config, files=files
                )
                self.assertEqual(markdown, f'[Link]({expected})')

    def test_preserves_repository_links_on_regular_pages(self) -> None:
        """
        Leave links to published guides unchanged on ordinary API pages.
        """
        root = Path(__file__).resolve().parents[3]
        config = load_config(config_file=str(root / 'mkdocs.yml'))
        files = config.plugins.on_files(get_files(config), config=config)
        page = Page(None, files.get_file_from_path('api/subtag.markdown'), config)
        link = f'[Changes]({config.repo_url}/blob/main/CHANGELOG.markdown#unreleased)'
        self.assertEqual(
            config.plugins.on_page_markdown(
                link, page=page, config=config, files=files
            ),
            link,
        )

    def test_validates_rendered_repository_links(self) -> None:
        root = Path(__file__).resolve().parents[3]
        config = load_config(config_file=str(root / 'mkdocs.yml'))
        files = config.plugins.on_files(get_files(config), config=config)
        page = Page(None, files.get_file_from_path('api/subtag.markdown'), config)
        repo = config.repo_url
        valid = (
            f'{repo}/blob/main/CHANGELOG.markdown',
            f'{repo}/blob/main/%52EADME.markdown?view=1#releases',
            f'{repo}/tree/main/src/rfc5646',
            f'{repo}/blob/other/missing.markdown',
            f'{repo}/compare/v0.1.0...HEAD',
            'https://example.org/missing',
        )
        invalid = (
            f'{repo}/blob/main/missing.markdown',
            f'{repo}/tree/main/missing-directory',
            f'{repo}/blob/main/src',
            f'{repo}/tree/main/README.markdown',
        )
        for url in valid:
            with self.subTest(url=url), self.assertNoLogs('mkdocs', 'WARNING'):
                html = markdown(f'[Link]({url})')
                self.assertEqual(
                    config.plugins.on_page_content(
                        html, page=page, config=config, files=files
                    ),
                    html,
                )
        for url in invalid:
            with self.subTest(url=url), self.assertLogs('mkdocs', 'WARNING') as logs:
                html = markdown(f'[Link][target]\n\n[target]: {url}')
                self.assertEqual(
                    config.plugins.on_page_content(
                        html, page=page, config=config, files=files
                    ),
                    html,
                )
                self.assertIn(
                    f'api/subtag.markdown: broken repository link {url}', logs.output[0]
                )
        with self.assertNoLogs('mkdocs', 'WARNING'):
            html = markdown(f'`[Link]({invalid[0]})`')
            config.plugins.on_page_content(html, page=page, config=config, files=files)
