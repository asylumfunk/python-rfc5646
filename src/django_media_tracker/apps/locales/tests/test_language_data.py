"""
Test bundled ISO 639 language and language-group lookups.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from unittest.mock import patch

from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import iso639_1
from django_media_tracker.apps.locales.language import iso639_2
from django_media_tracker.apps.locales.language import iso639_3
from django_media_tracker.apps.locales.language import iso639_5


class LanguageDataTests(TestCase):
    """
    Exercise the four ISO snapshots and range expansion.
    """

    def test_bundled_collections_are_indexable_and_iterable(self) -> None:
        """
        Look up case-insensitive codes and alternate identifiers.
        """
        french = iso639_1.LANGUAGES['FR']
        self.assertEqual(iso639_1.DEFAULT_PATH, iso639_2.DEFAULT_PATH)
        self.assertEqual(french, iso639_1.ISO6391Language('fr', 'French', 'français'))
        self.assertFalse(hasattr(french, 'alpha3_bibliographic'))
        self.assertFalse(hasattr(french, 'alpha3_terminological'))
        self.assertEqual(
            set(iso639_1.LANGUAGES),
            {
                language.alpha2
                for language in iso639_2.LANGUAGES.values()
                if language.alpha2
            },
        )
        self.assertIsInstance(iso639_2.LANGUAGES['FRE'], iso639_2.ISO6392Language)
        self.assertIs(iso639_2.LANGUAGES['FRE'], iso639_2.LANGUAGES['fra'])
        self.assertIs(iso639_2.LANGUAGES['fr'], iso639_2.LANGUAGES['fra'])
        self.assertNotIn('fre', list(iso639_2.LANGUAGES))
        self.assertIs(iso639_3.LANGUAGES['FR'], iso639_3.LANGUAGES['fra'])
        self.assertEqual(iso639_3.LANGUAGES['FRE'].ref_name, 'French')
        self.assertEqual(iso639_5.LANGUAGES['AAV'].hierarchy, 'aav')
        self.assertIn(iso639_5.LANGUAGES['aav'], iso639_5.LANGUAGES.values())

    def test_iso639_1_reuses_the_iso639_2_collection(self) -> None:
        """
        Load the shared snapshot only once when using both collections.
        """
        snapshot = Mock(
            return_value={
                'fra': iso639_2.ISO6392Language(
                    'fr', 'fre', 'fra', 'French', 'français'
                ),
            },
        )
        set_two = LanguageCollection(snapshot)
        with patch.object(iso639_2, 'LANGUAGES', set_two):
            set_one = LanguageCollection(iso639_1.load_languages)
            snapshot.assert_not_called()
            self.assertEqual(set_one['fr'].name_en, set_two['fra'].name_en)
            snapshot.assert_called_once_with()

    def test_iso639_2_expands_both_range_spellings(self) -> None:
        """
        Expand inclusively and preserve the record fields for each individual code.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'languages.json'
        for code_range in ('qaz-qba', 'qaz..qba'):
            with self.subTest(code_range=code_range):
                payload = {
                    'languages': [
                        {
                            'alpha2': None,
                            'alpha3_bibliographic': code_range,
                            'alpha3_terminological': code_range,
                            'name_en': 'Reserved for local use',
                            'name_fr': "Réservée à l'usage local",
                        },
                    ],
                }
                path.write_text(json.dumps(payload), encoding='utf-8')
                load = Mock(side_effect=lambda: iso639_2.load_languages(path))
                languages = LanguageCollection(load)
                load.assert_not_called()
                self.assertEqual(
                    list(languages),
                    [
                        'qaz',
                        'qba',
                    ],
                )
                self.assertEqual(languages['QAZ'].alpha3_bibliographic, 'qaz')
                self.assertEqual(languages['qba'].alpha3_terminological, 'qba')
                self.assertEqual(languages['qba'].name_en, 'Reserved for local use')
                self.assertIsNot(languages['qaz'], languages['qba'])
                self.assertNotIn(code_range, languages)
                load.assert_called_once_with()
