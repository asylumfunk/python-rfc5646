"""
Test bundled ISO 639 language and language-group lookups.
"""

import csv
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from unittest.mock import patch

from django_media_tracker.apps.locales.language import common as language_common
from django_media_tracker.apps.locales.language import iso639_1
from django_media_tracker.apps.locales.language import iso639_2
from django_media_tracker.apps.locales.language import iso639_3
from django_media_tracker.apps.locales.language import iso639_5
from django_media_tracker.apps.locales.language import unicode_cldr
from django_media_tracker.apps.locales.language.common import LanguageCollection


class LanguageDataTests(TestCase):
    """
    Exercise the four ISO snapshots and range expansion.
    """

    def test_iso639_name_history_and_date_lookup(self) -> None:
        """
        Use documented former names and respect literal code date bounds.
        """
        for part, code in ((iso639_1, 'km'), (iso639_2, 'khm')):
            with self.subTest(code=code):
                changes = part.name_history(code.upper())
                self.assertEqual(changes[-1].name, 'Central Khmer')
                self.assertEqual(part.lookup_name_at(code, date(2006, 10, 26)), 'Khmer')
                self.assertEqual(
                    part.lookup_name_at(code, date(2006, 10, 27)), 'Central Khmer'
                )
        self.assertIsNone(iso639_1.lookup_name_at('mo', date(2008, 11, 3)))
        self.assertIsNone(iso639_2.lookup_name_at('cnr', date(2017, 12, 20)))
        self.assertEqual(
            iso639_2.lookup_name_at('afa', date(2009, 3, 2)), 'Afro-Asiatic (Other)'
        )

    def test_iso639_change_history_indexes_both_parts(self) -> None:
        """
        Look up published changes by current and former codes in each part.
        """
        change = iso639_1.HISTORY['JW'][0]
        self.assertIn(change, iso639_1.HISTORY['jv'])
        self.assertIn(change, iso639_2.HISTORY['jav'])
        self.assertEqual(change.effective, date(2001, 8, 13))
        self.assertEqual(change.category, 'Dep')
        self.assertIs(change.category, language_common.ISO6392ChangeCategory.DEPRECATED)
        self.assertEqual(iso639_2.HISTORY['JAW'][0].category, 'CC')
        name_change = iso639_2.HISTORY['lui'][0]
        self.assertEqual(name_change.name, 'Luiseño')
        self.assertEqual(name_change.category, 'NC')
        self.assertTrue(name_change._notes)
        self.assertIsNone(iso639_2.HISTORY.get('invalid'))

    def test_iso639_change_history_sorts_and_validates_dates(self) -> None:
        """
        Sort dated rows for both parts and reject unexpected missing dates.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'changes.csv'
        text = (
            'ISO 639-1 Code,ISO 639-2 Code,English name of Language,'
            'French name of Language,Date Added or Changed,Category of Change,Notes\n'
            'en,eng,English,anglais,2020-01-01,NC,Later\n'
            ',afa,Afro-Asiatic languages,,2009-03-03,NC,Rename\n'
            'en,eng,English,anglais,2000-01-01,Add,Earlier\n'
            ',afa,Afro-Asiatic languages,,,,Rename\n'
        )
        path.write_text(text, encoding='utf-8')
        for alpha2, code in ((True, 'en'), (False, 'eng')):
            changes = language_common.index_iso6392_changes(alpha2=alpha2, path=path)
            self.assertEqual(
                tuple(row.effective for row in changes[code]),
                (date(2000, 1, 1), date(2020, 1, 1)),
            )
        changes = language_common.index_iso6392_changes(alpha2=False, path=path)
        self.assertEqual(len(changes['afa']), 1)
        self.assertEqual(changes['afa'][0].effective, date(2009, 3, 3))
        path.write_text(text + 'en,eng,English,anglais,,NC,Undated\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'missing change date'):
            language_common.index_iso6392_changes(alpha2=True, path=path)

    def test_iso639_1_resolves_retired_codes(self) -> None:
        """
        Read former alpha-2 codes and resolve known successors.
        """
        self.assertEqual(
            set(iso639_1.RETIREMENTS), {'bh', 'in', 'iw', 'ji', 'jw', 'mo', 'sh'}
        )
        for former, current in (
            ('IN', 'id'),
            ('iw', 'he'),
            ('ji', 'yi'),
            ('jw', 'jv'),
            ('mo', 'ro'),
        ):
            with self.subTest(former=former):
                self.assertIs(
                    iso639_1.resolve_language(former), iso639_1.LANGUAGES[current]
                )
        for code in ('bh', 'sh'):
            self.assertIsNone(iso639_1.RETIREMENTS[code].replacement)
            self.assertIsNone(iso639_1.resolve_language(code))

    def test_iso639_1_looks_up_literal_codes_at_change_dates(self) -> None:
        """
        Treat addition dates as inclusive and retirement dates as exclusive.
        """
        lookup = iso639_1.lookup_language_at
        self.assertEqual(iso639_1.LANGUAGES['an'].effective, date(2002, 12, 23))
        self.assertIsNone(iso639_1.LANGUAGES['en'].effective)
        self.assertEqual(iso639_1.RETIREMENTS['mo'].effective, date(2008, 11, 3))
        self.assertIs(lookup('MO', date(2008, 11, 2)), iso639_1.RETIREMENTS['mo'])
        self.assertIsNone(lookup('mo', date(2008, 11, 3)))
        self.assertIsNone(lookup('an', date(2002, 12, 22)))
        self.assertIs(lookup('an', date(2002, 12, 23)), iso639_1.LANGUAGES['an'])
        self.assertIs(lookup('en', date(2008, 11, 3)), iso639_1.LANGUAGES['en'])
        self.assertIsNone(lookup('zz', date(2008, 11, 3)))

    def test_iso639_2_resolves_retired_codes(self) -> None:
        """
        Resolve former codes while keeping them out of the current collection.
        """
        replacements = {
            'jaw': 'jav',
            'mol': 'ron',
            'scc': 'srp',
            'scr': 'hrv',
        }
        self.assertEqual(set(iso639_2.RETIREMENTS), set(replacements))
        for code, successor in replacements.items():
            with self.subTest(code=code):
                self.assertNotIn(code, iso639_2.LANGUAGES)
                self.assertIs(
                    iso639_2.resolve_language(code.upper()),
                    iso639_2.LANGUAGES[successor],
                )
        self.assertEqual(iso639_2.RETIREMENTS['MOL'].effective, date(2008, 11, 3))
        self.assertIs(iso639_2.resolve_language('rum'), iso639_2.LANGUAGES['ron'])
        self.assertIsNone(iso639_2.resolve_language('invalid'))

    def test_iso639_2_looks_up_literal_codes_at_change_dates(self) -> None:
        """
        Apply dates to each literal code without following replacements.
        """
        lookup = iso639_2.lookup_language_at
        self.assertIs(lookup('SCC', date(2008, 6, 27)), iso639_2.RETIREMENTS['scc'])
        self.assertIsNone(lookup('scc', date(2008, 6, 28)))
        self.assertIs(lookup('srp', date(2008, 6, 28)), iso639_2.LANGUAGES['srp'])
        self.assertIsNone(lookup('cnr', date(2017, 12, 20)))
        self.assertIs(lookup('cnr', date(2017, 12, 21)), iso639_2.LANGUAGES['cnr'])
        self.assertIs(lookup('rum', date(2008, 11, 3)), iso639_2.LANGUAGES['ron'])
        self.assertIsNone(lookup('ro', date(2008, 11, 3)))

    def test_iso639_2_exposes_effective_dates(self) -> None:
        """
        Use published addition dates for current codes and change dates for retirements.
        """
        self.assertEqual(iso639_2.LANGUAGES['cnr'].effective, date(2017, 12, 21))
        self.assertIsNone(iso639_2.LANGUAGES['eng'].effective)
        self.assertIsNone(iso639_2.LANGUAGES['aka'].effective)
        self.assertEqual(iso639_2.RETIREMENTS['jaw'].effective, date(2001, 8, 13))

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
        self.assertEqual(iso639_5.LanguageGroupType.LANGUAGE_GROUP.value, 'L')
        self.assertEqual(iso639_5.LanguageGroupType.REMAINDER_GROUP.value, 'R')
        self.assertFalse(hasattr(germanic, 'name_fr'))
        self.assertIn(iso639_5.LANGUAGES['aav'], iso639_5.LANGUAGES.values())

    def test_iso639_2_group_type_uses_the_iso639_5_classification(self) -> None:
        """
        Resolve group codes even when ISO 639-3 has no matching record.
        """
        languages = iso639_2.LANGUAGES
        self.assertNotIn('afa', iso639_3.LANGUAGES)
        self.assertIs(
            languages['afa'].group_type, iso639_5.LanguageGroupType.REMAINDER_GROUP
        )
        self.assertIs(
            languages['alg'].group_type, iso639_5.LanguageGroupType.LANGUAGE_GROUP
        )
        for code in ('ara', 'eng', 'him'):
            with self.subTest(code=code):
                self.assertIsNone(languages[code].group_type)

    def test_iso639_5_resolves_footnote_references(self) -> None:
        """
        Read the first line of the matching footnote and retain empty notes.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'groups.csv'
        note = 'See note d.\r\nVoir la note d.'
        with path.open('w', encoding='utf-8', newline='') as snapshot:
            columns = (
                'alpha3',
                'name_en',
                'iso_639_2',
                'hierarchy',
                'notes',
                'footnote',
            )
            writer = csv.DictWriter(
                snapshot,
                fieldnames=columns,
                lineterminator='\n',
            )
            writer.writeheader()
            writer.writerows(
                [
                    {
                        'alpha3': 'ccn',
                        'name_en': 'North Caucasian languages',
                        'iso_639_2': '',
                        'hierarchy': 'cau : ccn',
                        'notes': 'g',
                        'footnote': note,
                    },
                    {
                        'alpha3': 'cau',
                        'name_en': 'Caucasian languages',
                        'iso_639_2': '',
                        'hierarchy': 'cau',
                        'notes': '',
                        'footnote': '',
                    },
                ],
            )

        groups = iso639_5.load_languages(path)
        self.assertEqual(groups['ccn']._notes, 'See note d.')
        self.assertEqual(groups['cau']._notes, '')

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

    def test_iso639_2_loads_its_own_snapshot(self) -> None:
        """
        Retain ISO 639-2 names and entries available only in that snapshot.
        """
        load_set_three = Mock()
        set_three = LanguageCollection(load_set_three)
        with patch.object(iso639_3, 'LANGUAGES', set_three):
            languages = LanguageCollection(iso639_2.load_languages)
            self.assertEqual(languages['ady'].name, 'Adyghe; Adygei')
            self.assertEqual(languages['him'].code, 'him')
            self.assertEqual(languages['qaa'].name, 'Reserved for local use')
            load_set_three.assert_not_called()

    def test_iso639_5_enumerates_individual_members_for_every_group(self) -> None:
        """
        Resolve and deduplicate individual entries for each bundled group.
        """
        for group in iso639_5.LANGUAGES.values():
            with self.subTest(group=group.code):
                members = group.members
                codes = [language.code for language in members]
                self.assertTrue(codes)
                self.assertEqual(codes, sorted(set(codes)))
                for language in members:
                    self.assertIs(language._scope, iso639_3.LanguageScope.INDIVIDUAL)
                    self.assertIs(language, iso639_3.LANGUAGES[language.code])

        self.assertIn(iso639_3.LANGUAGES['eng'], iso639_5.LANGUAGES['gem'].members)
        self.assertIn(iso639_3.LANGUAGES['eng'], iso639_5.LANGUAGES['ine'].members)
        self.assertIn(iso639_3.LANGUAGES['yue'], iso639_5.LANGUAGES['zhx'].members)
        self.assertIn(iso639_3.LANGUAGES['bho'], iso639_5.LANGUAGES['bih'].members)
        self.assertIn(iso639_3.LANGUAGES['vjk'], iso639_5.LANGUAGES['bih'].members)
        self.assertIn(iso639_3.LANGUAGES['xcl'], iso639_5.LANGUAGES['hyx'].members)
        self.assertEqual(
            set(iso639_5.LANGUAGES['crp'].members),
            {
                member
                for group in iso639_5.LANGUAGES['crp'].children
                for member in group.members
            },
        )

    def test_iso639_5_members_use_the_iso_hierarchy_for_group_links(self) -> None:
        """
        Follow published ISO group ancestry when CLDR supplies a different edge.
        """
        groups = {
            'roa': (
                'fr',
                'cpf',
            ),
            'cpf': ('ht',),
        }
        with patch.object(unicode_cldr, 'LANGUAGES', groups):
            self.assertIn(iso639_3.LANGUAGES['fra'], iso639_5.LANGUAGES['roa'].members)
            self.assertNotIn(
                iso639_3.LANGUAGES['hat'], iso639_5.LANGUAGES['roa'].members
            )
            self.assertIn(iso639_3.LANGUAGES['hat'], iso639_5.LANGUAGES['crp'].members)

    def test_unicode_cldr_languages_look_up_ordered_members(self) -> None:
        """
        Resolve a parent code case-insensitively in the published member order.
        """
        groups = unicode_cldr.LANGUAGES
        self.assertIs(groups['GEM'], groups['gem'])
        self.assertEqual(
            groups['gem'],
            (
                'gme',
                'gmq',
                'gmw',
            ),
        )

    def test_unicode_cldr_rejects_invalid_group_xml(self) -> None:
        """
        Reject a truncated CLDR snapshot or a duplicate group.
        """
        with self.assertRaisesRegex(ValueError, 'invalid CLDR language grouping XML'):
            unicode_cldr.parse_cldr_language_groups(b'<supplementalData>')
        with self.assertRaisesRegex(ValueError, 'duplicate CLDR language group'):
            unicode_cldr.parse_cldr_language_groups(
                b'<supplementalData><languageGroups>'
                b'<languageGroup parent="gem">en</languageGroup>'
                b'<languageGroup parent="gem">de</languageGroup>'
                b'</languageGroups></supplementalData>'
            )

    def test_iso639_3_memberships_link_active_and_retired_languages(self) -> None:
        """
        Enumerate active members and retain the published retired memberships.
        """
        arabic = iso639_3.LANGUAGES['ara']
        self.assertIs(arabic.memberships, iso639_3.MACROLANGUAGES['ARA'])
        self.assertIn(iso639_3.LANGUAGES['apc'], arabic.members)
        self.assertNotIn('ajp', {language.code for language in arabic.members})
        self.assertEqual(iso639_3.LANGUAGES['eng'].members, ())

        ajp = next(row for row in arabic.memberships if row._member_alpha3 == 'ajp')
        self.assertIs(ajp.status, iso639_3.MacrolanguageMemberStatus.RETIRED)
        self.assertIs(ajp.macrolanguage, arabic)
        self.assertIs(ajp.member, iso639_3.RETIREMENTS['ajp'])
        self.assertIs(ajp.member.replacement, iso639_3.LANGUAGES['apc'])

    def test_iso639_3_retirements_preserve_splits_and_unmapped_codes(self) -> None:
        """
        Resolve unambiguous aliases and expose split candidates separately.
        """
        frisian = iso639_3.RETIREMENTS['FRI']
        self.assertIs(frisian._reason, iso639_3.RetirementReason.CODE_CHANGE)
        self.assertEqual(frisian.effective, date(2005, 11, 16))
        self.assertIs(iso639_3.resolve_language('FRI'), iso639_3.LANGUAGES['fry'])
        self.assertIs(iso639_3.resolve_language('EN'), iso639_3.LANGUAGES['eng'])
        split = iso639_3.RETIREMENTS['bvs']
        self.assertIs(split._reason, iso639_3.RetirementReason.SPLIT)
        self.assertEqual(
            tuple(language.code for language in split.replacements), ('sfb', 'vgt')
        )
        self.assertIsNone(iso639_3.resolve_language('bvs'))
        self.assertIs(iso639_3.resolve_language('mwd'), iso639_3.LANGUAGES['dmw'])
        self.assertEqual(iso639_3.RETIREMENTS['aay'].replacements, ())
        self.assertIsNone(iso639_3.resolve_language('aay'))

    def test_iso639_3_follows_retirement_chains_and_handles_cycles(self) -> None:
        """
        Follow chained replacements and terminate if a source contains a cycle.
        """
        retirements = iso639_3.parse_retirements(
            'Id\tRef_Name\tRet_Reason\tChange_To\tRet_Remedy\tEffective\n'
            'qaa\tFirst code\tC\tqab\t\t2026-01-01\n'
            'qab\tSecond code\tM\teng\t\t2026-02-01\n'
            'qac\tCycle start\tD\tqad\t\t2026-02-01\n'
            'qad\tCycle end\tD\tqac\t\t2026-02-01\n'
            'qae\tFormer split\tC\tqaf\t\t2026-02-01\n'
            'qaf\tSplit\tS\t\tSplit into English [eng] and French [fra]\t2026-03-01\n'
            'qag\tPartial split\tS\t\tSplit into English [eng] and [qah]\t2026-03-01\n'
        )
        with patch.object(
            iso639_3, 'RETIREMENTS', LanguageCollection(lambda: retirements)
        ):
            self.assertIs(iso639_3.resolve_language('QAA'), iso639_3.LANGUAGES['eng'])
            self.assertIsNone(iso639_3.resolve_language('qac'))
            self.assertIsNone(iso639_3.resolve_language('qae'))
            self.assertIsNone(iso639_3.resolve_language('qag'))
            self.assertEqual(
                tuple(language.code for language in retirements['qae'].replacements),
                ('eng', 'fra'),
            )

    def test_iso639_3_rejects_invalid_membership_status_and_retirement_date(
        self,
    ) -> None:
        """
        Reject malformed supplemental data with its source line number.
        """
        with self.assertRaisesRegex(ValueError, 'invalid membership on line 2'):
            iso639_3.parse_macrolanguages('M_Id\tI_Id\tI_Status\nzho\tcmn\tX\n')
        with self.assertRaisesRegex(ValueError, 'invalid retirement on line 2'):
            iso639_3.parse_retirements(
                'Id\tRef_Name\tRet_Reason\tChange_To\tRet_Remedy\tEffective\n'
                'fri\tWestern Frisian\tC\tfry\t\t2026-02-30\n'
            )

    def test_iso639_3_exposes_scope_enum_members(self) -> None:
        """
        Convert published scope codes to string-compatible enum members.
        """
        languages = iso639_3.LANGUAGES
        self.assertIs(languages['eng']._scope, iso639_3.LanguageScope.INDIVIDUAL)
        self.assertIs(languages['hbs']._scope, iso639_3.LanguageScope.MACROLANGUAGE)
        self.assertIs(languages['und']._scope, iso639_3.LanguageScope.SPECIAL)
        self.assertEqual(languages['eng']._scope, 'I')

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
                snapshot = (
                    header + f'eng\teng\teng\ten\tI\t{code}\tEnglish\tExample comment\n'
                )
                language = iso639_3.parse_languages(snapshot)['eng']
                self.assertIs(language._type, expected)
                self.assertEqual(language._type, code)
                self.assertEqual(language._comment, 'Example comment')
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
                self.assertEqual(languages['QAZ']._alpha3b, 'qaz')
                self.assertEqual(languages['qba']._alpha3t, 'qba')
                self.assertEqual(languages['qba'].name, 'Reserved for local use')
                self.assertIsNot(languages['qaz'], languages['qba'])
                self.assertNotIn(code_range, languages)
                load.assert_called_once_with()
