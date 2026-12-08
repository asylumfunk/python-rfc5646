"""
Test language declaration exports and reviewed observed tags.
"""

import csv
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from django_media_tracker.apps.locales.subtag import iana
from django_media_tracker.apps.locales.subtag.corpus import export_html
from django_media_tracker.apps.locales.subtag.corpus import export_locale_list


class TagCorpusTests(TestCase):
    """
    Verify corpus processing without fetching pages during tests.
    """

    def test_export_preserves_case_counts_and_invalid_values(self) -> None:
        """
        Keep the original declaration separate from the canonical tag.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        html, output = root / 'page.html', root / 'tags.csv'
        html.write_text(
            '<html lang="EN"><a hreflang="en-us"></a>'
            '<p lang="en_US" xml:lang="fr"></p><p lang="en_US"></p>',
            encoding='utf-8',
        )
        export_html(html, output, source='example', capture_date=date(2026, 12, 8))
        with output.open(encoding='utf-8', newline='') as stream:
            rows = {row['observed']: row for row in csv.DictReader(stream)}
        self.assertEqual(set(rows), {'EN', 'en-us', 'en_US', 'fr'})
        self.assertEqual(rows['EN']['field'], 'html.lang')
        self.assertEqual(rows['en-us']['canonical'], 'en-US')
        self.assertEqual(rows['en_US']['count'], '2')
        self.assertEqual(rows['en_US']['project_status'], 'invalid')
        self.assertEqual(rows['en_US']['canonical'], '')
        self.assertEqual(rows['fr']['field'], 'xml:lang')

    def test_exports_cldr_and_firefox_locale_lists(self) -> None:
        """
        Preserve multi-part and invalid source identifiers in both formats.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        source, output = root / 'locales', root / 'tags.csv'
        examples = (
            (
                'cldr',
                '{"availableLocales":{"modern":["fr"],"full":["ca-ES-valencia","zh-Hant"]}}',
                'ca-ES-valencia',
                'zh-Hant',
                'valid',
            ),
            (
                'firefox',
                '# Locales\nzh-TW\n\nja-JP-mac\n',
                'zh-TW',
                'ja-JP-mac',
                'invalid',
            ),
        )
        for dataset, contents, valid, other, status in examples:
            with self.subTest(dataset=dataset):
                source.write_text(contents, encoding='utf-8')
                export_locale_list(
                    source,
                    output,
                    dataset=dataset,
                    source='example',
                    capture_date=date(2026, 12, 8),
                )
                with output.open(encoding='utf-8', newline='') as stream:
                    rows = {row['observed']: row for row in csv.DictReader(stream)}
                self.assertEqual(set(rows), {valid, other})
                self.assertEqual(rows[valid]['field'], f'{dataset}.locale')
                self.assertEqual(rows[valid]['project_status'], 'valid')
                self.assertEqual(rows[other]['project_status'], status)

    def test_reviewed_wikipedia_declarations(self) -> None:
        """
        Check a sample observed at https://www.wikipedia.org/ on 2026-12-08.
        """
        examples = (
            ('be-tarask', 'be-tarask'),
            ('cbk-x-zam', 'cbk-x-zam'),
            ('kk-Cyrl', 'kk'),
            ('lad-Hebr', 'lad-Hebr'),
            ('nds-nl', 'nds-NL'),
        )
        for observed, expected in examples:
            with self.subTest(observed=observed):
                tag = iana.LanguageTag(observed)
                self.assertTrue(tag.is_valid)
                self.assertEqual(str(tag), expected)
