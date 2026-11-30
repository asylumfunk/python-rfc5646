"""
Test bundled ISO 639 language and language-group lookups.
"""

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
        self.assertEqual(french, iso639_1.ISO6391Language('fr', 'French', ''))
        self.assertFalse(hasattr(french, 'alpha3_bibliographic'))
        self.assertFalse(hasattr(french, 'alpha3_terminological'))
        self.assertEqual(
            set(iso639_1.LANGUAGES),
            {
                language.alpha2
                for language in iso639_2.LANGUAGES.values()
                if language.alpha2 and language.alpha2.lower() != 'sh'
            },
        )
        self.assertIsInstance(iso639_2.LANGUAGES['FRE'], iso639_2.ISO6392Language)
        self.assertIs(iso639_2.LANGUAGES['FRE'], iso639_2.LANGUAGES['fra'])
        self.assertIs(iso639_2.LANGUAGES['fr'], iso639_2.LANGUAGES['fra'])
        self.assertEqual(iso639_2.LANGUAGES['fra'].name_fr, '')
        self.assertEqual(
            iso639_2.LANGUAGES['fra'].name_en, iso639_3.LANGUAGES['fra'].ref_name
        )
        self.assertNotIn('fre', list(iso639_2.LANGUAGES))
        self.assertIs(iso639_3.LANGUAGES['FR'], iso639_3.LANGUAGES['fra'])
        self.assertEqual(iso639_3.LANGUAGES['FRE'].ref_name, 'French')
        self.assertEqual(iso639_3.LANGUAGES['sh'].id, 'hbs')
        self.assertNotIn('sh', iso639_1.LANGUAGES)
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
                'hbs': iso639_2.ISO6392Language(
                    'SH', 'hbs', 'hbs', 'Serbo-Croatian', ''
                ),
            },
        )
        set_two = LanguageCollection(snapshot)
        with patch.object(iso639_2, 'LANGUAGES', set_two):
            set_one = LanguageCollection(iso639_1.load_languages)
            snapshot.assert_not_called()
            self.assertEqual(set_one['fr'].name_en, set_two['fra'].name_en)
            self.assertNotIn('SH', set_one)
            snapshot.assert_called_once_with()

    def test_iso639_2_derives_from_the_shared_iso639_3_collection(self) -> None:
        """
        Reuse the ISO 639-3 cache and require an ISO 639-2 cross-reference.
        """
        french = iso639_3.ISO6393Language(
            'fra', 'fre', 'fra', 'fr', 'I', 'L', 'French', None
        )
        snapshot = Mock(
            return_value={
                'fra': french,
                'hbs': iso639_3.ISO6393Language(
                    'hbs', None, None, 'sh', 'M', 'L', 'Serbo-Croatian', None
                ),
            },
        )
        set_three = LanguageCollection(snapshot)
        with patch.object(iso639_3, 'LANGUAGES', set_three):
            set_two = LanguageCollection(iso639_2.load_languages)
            snapshot.assert_not_called()
            self.assertEqual(
                set_two['fra'],
                iso639_2.ISO6392Language('fr', 'fre', 'fra', 'French', ''),
            )
            self.assertIs(set_three['fra'], french)
            self.assertNotIn('hbs', set_two)
            snapshot.assert_called_once_with()

    def test_iso639_snapshots_agree_on_shared_language_codes(self) -> None:
        """
        Compare the publisher snapshots independently on all shared code fields.
        """
        set_two = iso639_2.parse_languages(
            iso639_2.SNAPSHOT_PATH.read_text(encoding='utf-8-sig'),
            source=iso639_2.SNAPSHOT_PATH,
        )
        set_three = iso639_3.LANGUAGES
        shared = set_two.keys() & set(set_three)
        self.assertTrue(shared)
        self.assertEqual(shared, set(iso639_2.LANGUAGES))
        for code in sorted(shared):
            with self.subTest(code=code):
                two = set_two[code]
                three = set_three[code]
                self.assertEqual(two.alpha2, three.part1)
                self.assertEqual(two.alpha3_bibliographic, three.part2b)
                self.assertEqual(two.alpha3_terminological, three.part2t)
        by_alpha2 = {
            language.alpha2: language.alpha3_terminological
            for language in set_two.values()
            if language.alpha2
        }
        for code, terminological in by_alpha2.items():
            self.assertEqual(set_three[code].id, terminological)

    def test_iso639_2_expands_both_range_spellings(self) -> None:
        """
        Expand inclusively and preserve the record fields for each individual code.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'languages.txt'
        for code_range in ('qaz-qba', 'qaz..qba'):
            with self.subTest(code_range=code_range):
                path.write_text(
                    f"{code_range}|||Reserved for local use|Réservée à l'usage local\n",
                    encoding='utf-8',
                )
                load = Mock(
                    side_effect=lambda: iso639_2.parse_languages(
                        path.read_text(encoding='utf-8'), source=path
                    ),
                )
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
