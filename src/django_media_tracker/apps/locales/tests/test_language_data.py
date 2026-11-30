"""
Test bundled ISO 639 language and language-group lookups.
"""

import json
from dataclasses import replace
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
        self.assertEqual(french, iso639_1.ISO6391Language('fr', 'French'))
        self.assertEqual(french.code, french._alpha2)
        self.assertFalse(hasattr(french, 'name_fr'))
        self.assertFalse(hasattr(french, 'alpha3_bibliographic'))
        self.assertFalse(hasattr(french, 'alpha3_terminological'))
        self.assertEqual(
            set(iso639_1.LANGUAGES),
            {
                language._alpha2
                for language in iso639_2.LANGUAGES.values()
                if language._alpha2 and language._alpha2.lower() != 'sh'
            },
        )
        self.assertIsInstance(iso639_2.LANGUAGES['FRE'], iso639_2.ISO6392Language)
        self.assertIs(iso639_2.LANGUAGES['FRE'], iso639_2.LANGUAGES['fra'])
        self.assertIs(iso639_2.LANGUAGES['fr'], iso639_2.LANGUAGES['fra'])
        self.assertEqual(iso639_2.LANGUAGES['fra'].code, 'fra')
        self.assertFalse(hasattr(iso639_2.LANGUAGES['fra'], 'name_fr'))
        self.assertEqual(iso639_2.LANGUAGES['fra'].name, iso639_3.LANGUAGES['fra'].name)
        self.assertNotIn('fre', list(iso639_2.LANGUAGES))
        self.assertIs(iso639_3.LANGUAGES['FR'], iso639_3.LANGUAGES['fra'])
        self.assertEqual(iso639_3.LANGUAGES['FRE'].name, 'French')
        self.assertEqual(iso639_3.LANGUAGES['sh'].code, 'hbs')
        self.assertNotIn('sh', iso639_1.LANGUAGES)
        self.assertEqual(iso639_5.LANGUAGES['AAV']._hierarchy, 'aav')
        germanic = iso639_5.LANGUAGES['gem']
        self.assertEqual(germanic._alpha3, 'gem')
        self.assertEqual(germanic.code, germanic._alpha3)
        self.assertEqual(germanic.name, 'Germanic languages')
        self.assertIs(
            germanic._iso639_2_group_type,
            iso639_5.LanguageGroupType.REMAINDER_GROUP,
        )
        self.assertIs(
            iso639_5.LANGUAGES['alg']._iso639_2_group_type,
            iso639_5.LanguageGroupType.LANGUAGE_GROUP,
        )
        self.assertIsNone(iso639_5.LANGUAGES['aav']._iso639_2_group_type)
        self.assertFalse(hasattr(germanic, 'name_fr'))
        self.assertIn(iso639_5.LANGUAGES['aav'], iso639_5.LANGUAGES.values())

    def test_iso639_2_group_type_requires_a_macrolanguage_and_matching_group(
        self,
    ) -> None:
        """
        Use the matching ISO 639-5 classification only for a macrolanguage.
        """
        arabic = iso639_2.LANGUAGES['ara']
        english = iso639_2.LANGUAGES['eng']
        self.assertIsNone(arabic.group_type)

        group = iso639_5.LANGUAGES['gem']
        groups = {
            'ara': replace(group, _alpha3='ara'),
            'eng': replace(group, _alpha3='eng'),
        }
        with patch.object(iso639_5, 'LANGUAGES', groups):
            self.assertIs(arabic.group_type, iso639_5.LanguageGroupType.REMAINDER_GROUP)
            self.assertIsNone(english.group_type)

    def test_iso639_5_resolves_footnote_references(self) -> None:
        """
        Read the first line of the matching footnote and retain empty notes.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'groups.json'
        note = 'See note d.\r\nVoir la note d.'
        group = {
            'alpha3': 'ccn',
            'name_en': 'North Caucasian languages',
            'iso_639_2': '',
            'hierarchy': 'cau : ccn',
            'notes': 'g',
        }
        snapshot = {
            'languages': [
                group,
                dict(group, alpha3='cau', hierarchy='cau', notes=''),
            ],
            'notes': {
                'iso639-5-Note-d': 'A different note.',
                'iso639-5-Note-g': note,
            },
        }
        path.write_text(json.dumps(snapshot), encoding='utf-8')

        groups = iso639_5.load_languages(path)
        self.assertEqual(groups['ccn'].notes, 'See note d.')
        self.assertEqual(groups['cau'].notes, '')

    def test_iso639_5_resolves_immediate_parents_and_children(self) -> None:
        """
        Skip the record's own code at the end of each hierarchy path.
        """
        groups = iso639_5.LANGUAGES
        self.assertIsNone(groups['ine'].parent)
        self.assertIs(groups['gem'].parent, groups['ine'])
        self.assertIs(groups['gmw'].parent, groups['gem'])
        self.assertEqual(
            groups['gem'].children,
            (
                groups['gme'],
                groups['gmq'],
                groups['gmw'],
            ),
        )
        self.assertEqual(groups['gmw'].children, ())
        self.assertNotIn(groups['gmw'], groups['ine'].children)

    def test_iso639_1_reuses_the_iso639_2_collection(self) -> None:
        """
        Load the shared snapshot only once when using both collections.
        """
        snapshot = Mock(
            return_value={
                'fra': iso639_2.ISO6392Language('fr', 'fre', 'fra', 'French'),
                'hbs': iso639_2.ISO6392Language('SH', 'hbs', 'hbs', 'Serbo-Croatian'),
            },
        )
        set_two = LanguageCollection(snapshot)
        with patch.object(iso639_2, 'LANGUAGES', set_two):
            set_one = LanguageCollection(iso639_1.load_languages)
            snapshot.assert_not_called()
            self.assertEqual(set_one['fr'].name, set_two['fra'].name)
            self.assertNotIn('SH', set_one)
            snapshot.assert_called_once_with()

    def test_iso639_2_derives_from_the_shared_iso639_3_collection(self) -> None:
        """
        Reuse the ISO 639-3 cache and require an ISO 639-2 cross-reference.
        """
        french = iso639_3.ISO6393Language(
            'fra',
            'fre',
            'fra',
            'fr',
            iso639_3.LanguageScope.INDIVIDUAL,
            iso639_3.LanguageType.LIVING,
            'French',
            None,
        )
        snapshot = Mock(
            return_value={
                'fra': french,
                'hbs': iso639_3.ISO6393Language(
                    'hbs',
                    None,
                    None,
                    'sh',
                    iso639_3.LanguageScope.MACROLANGUAGE,
                    iso639_3.LanguageType.LIVING,
                    'Serbo-Croatian',
                    None,
                ),
            },
        )
        set_three = LanguageCollection(snapshot)
        with patch.object(iso639_3, 'LANGUAGES', set_three):
            set_two = LanguageCollection(iso639_2.load_languages)
            snapshot.assert_not_called()
            self.assertEqual(
                set_two['fra'],
                iso639_2.ISO6392Language('fr', 'fre', 'fra', 'French'),
            )
            self.assertIs(set_three['fra'], french)
            self.assertNotIn('hbs', set_two)
            snapshot.assert_called_once_with()

    def test_iso639_3_exposes_scope_enum_members(self) -> None:
        """
        Convert published scope codes to string-compatible enum members.
        """
        languages = iso639_3.LANGUAGES
        self.assertIs(languages['eng'].scope, iso639_3.LanguageScope.INDIVIDUAL)
        self.assertIs(languages['hbs'].scope, iso639_3.LanguageScope.MACROLANGUAGE)
        self.assertIs(languages['und'].scope, iso639_3.LanguageScope.SPECIAL)
        self.assertEqual(languages['eng'].scope, 'I')

    def test_iso639_3_rejects_unknown_scope_codes(self) -> None:
        """
        Report the line number for an unrecognized scope.
        """
        snapshot = (
            'Id\tPart2B\tPart2T\tPart1\tScope\tLanguage_Type\tRef_Name\tComment\n'
            'eng\teng\teng\ten\tZ\tL\tEnglish\t\n'
        )
        with self.assertRaisesRegex(ValueError, 'invalid ISO 639-3 scope on line 2'):
            iso639_3.parse_languages(snapshot)

    def test_iso639_3_exposes_language_type_enum_members(self) -> None:
        """
        Convert current and legacy language type codes to enum members.
        """
        header = 'Id\tPart2B\tPart2T\tPart1\tScope\tLanguage_Type\tRef_Name\tComment\n'
        for code, expected in (
            ('A', iso639_3.LanguageType.ANCIENT),
            ('C', iso639_3.LanguageType.CONSTRUCTED),
            ('E', iso639_3.LanguageType.EXTINCT),
            ('H', iso639_3.LanguageType.HISTORICAL),
            ('L', iso639_3.LanguageType.LIVING),
            ('S', iso639_3.LanguageType.SPECIAL),
        ):
            with self.subTest(code=code):
                snapshot = header + f'eng\teng\teng\ten\tI\t{code}\tEnglish\t\n'
                language = iso639_3.parse_languages(snapshot)['eng']
                self.assertIs(language.type, expected)
                self.assertEqual(language.type, code)
                self.assertFalse(hasattr(language, 'language_type'))
        with self.assertRaisesRegex(
            ValueError, 'invalid ISO 639-3 language type on line 2'
        ):
            iso639_3.parse_languages(header + 'eng\teng\teng\ten\tI\tZ\tEnglish\t\n')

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
                self.assertEqual(two._alpha2, three._alpha2)
                self.assertEqual(two._alpha3b, three._alpha3b)
                self.assertEqual(two._alpha3t, three._alpha3t)
        by_alpha2 = {
            language._alpha2: language._alpha3t
            for language in set_two.values()
            if language._alpha2
        }
        for code, terminological in by_alpha2.items():
            self.assertEqual(set_three[code].code, terminological)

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
                self.assertEqual(languages['QAZ']._alpha3b, 'qaz')
                self.assertEqual(languages['qba']._alpha3t, 'qba')
                self.assertEqual(languages['qba'].name, 'Reserved for local use')
                self.assertIsNot(languages['qaz'], languages['qba'])
                self.assertNotIn(code_range, languages)
                load.assert_called_once_with()
