"""
Test loading saved locale reference files into the database.
"""

import json
from datetime import date
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from django_media_tracker.apps.locales import sync_files
from django_media_tracker.apps.locales.models import Country
from django_media_tracker.apps.locales.models import ExtendedLanguageSubtag
from django_media_tracker.apps.locales.models import IANARegistryImport
from django_media_tracker.apps.locales.models import Language
from django_media_tracker.apps.locales.models import LanguageScope
from django_media_tracker.apps.locales.models import PrimaryLanguageSubtag
from django_media_tracker.apps.locales.models import RegionSubtag
from django_media_tracker.apps.locales.models import ScriptSubtag
from django_media_tracker.apps.locales.models import VariantSubtag


class LocaleSyncDatabaseTests(TestCase):
    """
    Verify file overrides, relationships, repeat imports, and rollback.
    """

    def setUp(self) -> None:
        """
        Write a minimal set of synced reference files.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        self.data = root / 'data'
        self.enterContext(patch.object(sync_files, 'REFERENCE_DIRECTORY', self.data))
        self.data.mkdir()
        self.iana = root / 'registry.txt'
        self.iana.write_text(
            'File-Date: 2026-11-18\n'
            '%%\nType: language\nSubtag: en\nDescription: English\n'
            'Suppress-Script: Latn\nAdded: 2005-10-16\n'
            '%%\nType: language\nSubtag: he\nDescription: Hebrew\n'
            '%%\nType: language\nSubtag: tlh\nDescription: Klingon\n'
            '%%\nType: language\nSubtag: zh\nDescription: Chinese\n'
            'Scope: macrolanguage\n'
            '%%\nType: language\nSubtag: yue\nDescription: Cantonese\n'
            'Macrolanguage: zh\n'
            '%%\nType: language\nSubtag: cel\nDescription: Celtic\nScope: collection\n'
            '%%\nType: language\nSubtag: iw\nDescription: Hebrew\n'
            'Deprecated: 1989-01-01\nPreferred-Value: he\n'
            '%%\nType: language\nSubtag: qaa-qab\nDescription: Private use\n'
            'Scope: private-use\n'
            '%%\nType: extlang\nSubtag: yue\nDescription: Cantonese\nPrefix: zh\n'
            'Added: 2009-07-29\nPreferred-Value: yue\nDeprecated: 2010-01-01\n'
            '%%\nType: region\nSubtag: US\nDescription: United States\n'
            'Added: 2005-10-16\n'
            '%%\nType: region\nSubtag: BU\nDescription: Burma\nPreferred-Value: MM\n'
            '%%\nType: region\nSubtag: MM\nDescription: Myanmar\n'
            '%%\nType: region\nSubtag: 001\nDescription: World\n'
            '%%\nType: region\nSubtag: QM..QZ\nDescription: Private use\n'
            'Added: 2005-10-16\n'
            '%%\nType: script\nSubtag: Latn\nDescription: Latin\nAdded: 2005-10-16\n'
            '%%\nType: script\nSubtag: Qaai\nDescription: Inherited\n'
            'Preferred-Value: Zinh\n'
            '%%\nType: script\nSubtag: Zinh\nDescription: Inherited\n'
            '%%\nType: variant\nSubtag: alalc97\nDescription: ALA-LC Romanization\n'
            '%%\nType: variant\nSubtag: heploc\nDescription: Hepburn\n'
            'Preferred-Value: alalc97\n'
            '%%\nType: variant\nSubtag: boont\nDescription: Boontling\n'
            'Added: 2006-09-18\n'
            '%%\nType: redundant\nTag: en-boont\nDescription: Boontling\n'
            'Added: 2003-02-14\nDeprecated: 2010-01-01\nPreferred-Value: en-Latn\n'
            '%%\nType: grandfathered\nTag: i-klingon\nDescription: Klingon\n'
            'Added: 1999-05-26\nDeprecated: 2004-02-24\nPreferred-Value: tlh\n',
            encoding='utf-8',
        )
        self.write_rows(
            'country_iso-3166-1.json',
            'countries',
            [
                {
                    'alpha2_code': 'US',
                    'alpha3_code': 'USA',
                    'numeric_code': '840',
                    'short_name': 'UNITED STATES',
                    'short_name_lower_case': 'United States',
                    'full_name': 'United States of America',
                },
            ],
        )
        self.write_rows(
            'country_un-m-49.json',
            'countries',
            [
                {
                    'm49_code': '840',
                    'country_or_area': 'United States of America',
                    'global_code': '001',
                    'global_name': 'World from M49',
                    'region_code': '',
                    'region_name': '',
                    'subregion_code': '',
                    'subregion_name': '',
                    'intermediate_region_code': '',
                    'intermediate_region_name': '',
                },
            ],
        )
        (self.data / 'language_iso-639-3.tab').write_text(
            'Id\tPart2B\tPart2T\tPart1\tScope\tLanguage_Type\tRef_Name\tComment\n'
            'eng\teng\teng\ten\tI\tL\tEnglish from Set 3\t\n',
            encoding='utf-8',
        )
        self.write_rows(
            'language_iso-639-5.json',
            'languages',
            [
                {
                    'alpha3': 'cel',
                    'name_en': 'Celtic languages',
                },
            ],
        )
        (self.data / 'scripts_iso-15924.txt').write_text(
            'Latn;215;Latin from ISO 15924;latin;Latin;1.1;2004-05-01\n',
            encoding='utf-8',
        )

    def write_rows(
        self, filename: str, key: str, records: list[dict[str, str]]
    ) -> None:
        """
        Write one input dataset using the downloader's JSON structure.
        """
        payload = {
            key: records,
        }
        (self.data / filename).write_text(json.dumps(payload), encoding='utf-8')

    def test_sync_database_twice(self) -> None:
        """
        Import linked records and preserve IDs on repeated runs.
        """
        call_command('locale_sync_db', '--iana-path', str(self.iana), stdout=StringIO())
        country = Country.objects.get(alpha2='US')
        self.assertEqual(RegionSubtag.objects.get(code='US').country, country)
        self.assertEqual(RegionSubtag.objects.get(code='001').name, 'World from M49')
        self.assertIsNone(RegionSubtag.objects.get(code='001').country)
        private_regions = RegionSubtag.objects.filter(code__startswith='Q')
        self.assertEqual(private_regions.count(), 14)
        self.assertEqual(
            Language.from_string('en-QM').region.added_on, date(2005, 10, 16)
        )
        self.assertIsNone(private_regions.get(code='QZ').country)
        english = PrimaryLanguageSubtag.objects.get(code='en')
        self.assertEqual(english.scope, LanguageScope.INDIVIDUAL)
        self.assertEqual(english.name, 'English from Set 3')
        self.assertEqual(
            english.language_type, PrimaryLanguageSubtag.LanguageType.LIVING
        )
        self.assertEqual(english.suppress_script, ScriptSubtag.objects.get(code='Latn'))
        self.assertEqual(english.suppress_script.name, 'Latin from ISO 15924')
        self.assertEqual(
            PrimaryLanguageSubtag.objects.get(code='cel').name, 'Celtic languages'
        )
        extended = ExtendedLanguageSubtag.objects.get(language__code='yue')
        self.assertEqual(extended.scope, LanguageScope.INDIVIDUAL)
        self.assertEqual(extended.prefix.scope, LanguageScope.MACROLANGUAGE)
        self.assertEqual(
            PrimaryLanguageSubtag.objects.get(code='cel').scope,
            LanguageScope.COLLECTION,
        )
        self.assertEqual(extended.prefix.code, 'zh')
        self.assertEqual(extended.language.macrolanguage, extended.prefix)
        self.assertFalse(Language.objects.filter(primary_language__code='iw').exists())
        self.assertEqual(
            Language.from_string('qab').primary_language.scope,
            LanguageScope.PRIVATE_USE,
        )
        self.assertFalse(
            Language.objects.filter(
                primary_language__scope=LanguageScope.PRIVATE_USE
            ).exists()
        )
        self.assertIn('en-boont', {language.tag for language in Language.objects.all()})
        grandfathered = Language.objects.get(grandfathered_tag='i-klingon')
        self.assertEqual(grandfathered.tag, 'i-klingon')
        self.assertEqual(grandfathered.added_on, date(1999, 5, 26))
        tags_before = set(Language.objects.values_list('pk', flat=True))

        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())

        self.assertEqual(Country.objects.get(alpha2='US').pk, country.pk)
        self.assertEqual(private_regions.count(), 14)
        self.assertEqual(
            set(Language.objects.values_list('pk', flat=True)), tags_before
        )

    def test_preferred_values_are_imported_and_refreshed(self) -> None:
        """
        Store preferred values for every registry type and refresh existing rows.
        """
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        primary = PrimaryLanguageSubtag.objects.get(code='iw')
        self.assertEqual(primary.preferred_value.code, 'he')
        self.assertEqual(RegionSubtag.objects.get(code='BU').preferred_value.code, 'MM')
        self.assertEqual(
            ScriptSubtag.objects.get(code='Qaai').preferred_value.code, 'Zinh'
        )
        self.assertEqual(
            VariantSubtag.objects.get(code='heploc').preferred_value.code, 'alalc97'
        )
        extlang = ExtendedLanguageSubtag.objects.get(language__code='yue')
        self.assertEqual(extlang.preferred_value, extlang)
        redundant = Language.objects.get(variants__code='boont')
        self.assertEqual(redundant.preferred_value.tag, 'en-Latn')
        grandfathered = Language.objects.get(grandfathered_tag='i-klingon')
        self.assertEqual(grandfathered.preferred_value.tag, 'tlh')

        self.iana.write_text(
            self.iana.read_text(encoding='utf-8')
            .replace('Preferred-Value: he\n', '')
            .replace('Preferred-Value: en-Latn\n', 'Preferred-Value: en\n'),
            encoding='utf-8',
        )
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        primary.refresh_from_db()
        redundant.refresh_from_db()
        self.assertIsNone(primary.preferred_value)
        self.assertEqual(redundant.preferred_value.tag, 'en')

    def test_registry_file_date_logs_each_successful_import(self) -> None:
        """
        Append a row on success, including repeats, and skip failed imports.
        """
        self.assertFalse(IANARegistryImport.objects.exists())
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        self.assertEqual(IANARegistryImport.objects.get().file_date, date(2026, 11, 18))

        registry = self.iana.read_text(encoding='utf-8')
        newer_registry = registry.replace(
            'File-Date: 2026-11-18', 'File-Date: 2026-11-19'
        )
        self.iana.write_text(
            newer_registry.replace('Scope: collection', 'Scope: invalid'),
            encoding='utf-8',
        )
        with self.assertRaises(CommandError):
            call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        self.assertEqual(IANARegistryImport.objects.get().file_date, date(2026, 11, 18))

        self.iana.write_text(
            newer_registry.replace('File-Date: 2026-11-19', 'File-Date: 2026-11-31'),
            encoding='utf-8',
        )
        with self.assertRaisesMessage(CommandError, 'invalid IANA registry file date'):
            call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        self.assertEqual(IANARegistryImport.objects.get().file_date, date(2026, 11, 18))

        self.iana.write_text(newer_registry, encoding='utf-8')
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        self.iana.write_text(registry, encoding='utf-8')
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        self.assertEqual(
            list(
                IANARegistryImport.objects.order_by('pk').values_list(
                    'file_date', flat=True
                )
            ),
            [
                date(2026, 11, 18),
                date(2026, 11, 19),
                date(2026, 11, 18),
            ],
        )

    def test_invalid_input_rolls_back_changes(self) -> None:
        """
        Keep the transaction from partially updating the reference tables.
        """
        path = self.data / 'language_iso-639-3.tab'
        path.write_text('invalid header', encoding='utf-8')

        with self.assertRaisesMessage(CommandError, path.name):
            call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())

        self.assertFalse(Country.objects.exists())
        self.assertFalse(RegionSubtag.objects.exists())

    def test_registration_dates_are_imported_and_refreshed(self) -> None:
        """
        Store the dates for each record and backfill an existing whole tag.
        """
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        english = PrimaryLanguageSubtag.objects.get(code='en')
        self.assertEqual(english.added_on, date(2005, 10, 16))
        self.assertEqual(english.suppress_script.added_on, date(2005, 10, 16))
        self.assertEqual(
            RegionSubtag.objects.get(code='US').added_on, date(2005, 10, 16)
        )
        self.assertEqual(
            ExtendedLanguageSubtag.objects.get(language__code='yue').added_on,
            date(2009, 7, 29),
        )
        bare_tag = Language.objects.get(
            primary_language=english, script__isnull=True, variants__isnull=True
        )
        self.assertIsNone(bare_tag.added_on)
        tag = Language.objects.get(primary_language=english, variants__code='boont')
        self.assertEqual(tag.variants.get().added_on, date(2006, 9, 18))
        self.assertEqual(tag.added_on, date(2003, 2, 14))
        Language.objects.filter(pk=tag.pk).update(added_on=None)

        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        tag.refresh_from_db()

        self.assertEqual(tag.added_on, date(2003, 2, 14))

    def test_deprecation_dates_are_imported_and_refreshed(self) -> None:
        """
        Import deprecated whole tags and refresh their dates and extlang dates.
        """
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        extlang = ExtendedLanguageSubtag.objects.get(language__code='yue')
        redundant = Language.objects.get(variants__code='boont')
        grandfathered = Language.objects.get(grandfathered_tag='i-klingon')
        self.assertEqual(extlang.deprecated_on, date(2010, 1, 1))
        self.assertEqual(redundant.deprecated_on, date(2010, 1, 1))
        self.assertEqual(grandfathered.deprecated_on, date(2004, 2, 24))
        self.assertIsNone(
            Language.objects.get(
                primary_language__code='en', script__isnull=True, variants__isnull=True
            ).deprecated_on
        )

        registry = self.iana.read_text(encoding='utf-8')
        self.iana.write_text(
            registry.replace('Deprecated: 2010-01-01\n', '').replace(
                'Deprecated: 2004-02-24\n', 'Deprecated: 2004-02-25\n'
            ),
            encoding='utf-8',
        )
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        extlang.refresh_from_db()
        redundant.refresh_from_db()
        grandfathered.refresh_from_db()
        self.assertIsNone(extlang.deprecated_on)
        self.assertIsNone(redundant.deprecated_on)
        self.assertEqual(grandfathered.deprecated_on, date(2004, 2, 25))

    def test_extlang_scope_is_refreshed_from_its_own_record(self) -> None:
        """
        Store an explicit extlang scope and reset it to individual when omitted.
        """
        registry = self.iana.read_text(encoding='utf-8')
        self.iana.write_text(
            registry.replace('Prefix: zh\n', 'Prefix: zh\nScope: macrolanguage\n'),
            encoding='utf-8',
        )
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        extlang = ExtendedLanguageSubtag.objects.get(language__code='yue')
        self.assertEqual(extlang.scope, LanguageScope.MACROLANGUAGE)
        self.assertEqual(extlang.language.scope, LanguageScope.INDIVIDUAL)

        self.iana.write_text(registry, encoding='utf-8')
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        extlang.refresh_from_db()

        self.assertEqual(extlang.scope, LanguageScope.INDIVIDUAL)

    def test_descriptions_and_comments_are_preserved_and_refreshed(self) -> None:
        """
        Keep ordered registry descriptions and comments for all record types.
        """
        registry = self.iana.read_text(encoding='utf-8')
        self.iana.write_text(
            registry.replace(
                'Description: ',
                'Comments: First comment\nComments: Second comment\n'
                'Description: Test description\nDescription: ',
            ),
            encoding='utf-8',
        )
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        english = PrimaryLanguageSubtag.objects.get(code='en')
        records = (
            (english, 'English'),
            (ScriptSubtag.objects.get(code='Latn'), 'Latin'),
            (RegionSubtag.objects.get(code='001'), 'World'),
            (VariantSubtag.objects.get(code='boont'), 'Boontling'),
            (ExtendedLanguageSubtag.objects.get(language__code='yue'), 'Cantonese'),
            (Language.objects.get(variants__code='boont'), 'Boontling'),
            (Language.objects.get(grandfathered_tag='i-klingon'), 'Klingon'),
        )
        for entry, original in records:
            with self.subTest(model=type(entry).__name__, description=original):
                self.assertEqual(
                    entry.comments,
                    [
                        'First comment',
                        'Second comment',
                    ],
                )
                self.assertEqual(
                    entry.descriptions,
                    [
                        'Test description',
                        original,
                    ],
                )
        self.assertEqual(english.name, 'English from Set 3')

        self.iana.write_text(registry, encoding='utf-8')
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        for entry, original in records:
            entry.refresh_from_db()
            self.assertEqual(entry.descriptions, [original])
            self.assertEqual(entry.comments, [])

    def test_variant_prefixes_are_imported_in_order_and_refreshed(self) -> None:
        """
        Store every recommended prefix and clear the list when omitted.
        """
        registry = self.iana.read_text(encoding='utf-8')
        self.iana.write_text(
            registry.replace(
                'Description: Boontling\nAdded: 2006-09-18',
                'Description: Boontling\nPrefix: en-Latn\nPrefix: en\n'
                'Added: 2006-09-18',
            ),
            encoding='utf-8',
        )
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        variant = VariantSubtag.objects.get(code='boont')
        self.assertEqual(
            variant.prefixes,
            [
                'en-Latn',
                'en',
            ],
        )

        self.iana.write_text(registry, encoding='utf-8')
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        variant.refresh_from_db()
        self.assertEqual(variant.prefixes, [])

    def test_extlang_relationships_are_refreshed_from_its_own_record(self) -> None:
        """
        Store and clear extlang metadata independently of the primary language.
        """
        registry = self.iana.read_text(encoding='utf-8')
        self.iana.write_text(
            registry.replace(
                'Prefix: zh\n', 'Prefix: zh\nSuppress-Script: Latn\nMacrolanguage: zh\n'
            ),
            encoding='utf-8',
        )
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        extlang = ExtendedLanguageSubtag.objects.get(language__code='yue')
        self.assertEqual(extlang.suppress_script.code, 'Latn')
        self.assertEqual(extlang.macrolanguage.code, 'zh')
        self.assertIsNone(extlang.language.suppress_script)

        self.iana.write_text(registry, encoding='utf-8')
        call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())
        extlang.refresh_from_db()

        self.assertIsNone(extlang.suppress_script)
        self.assertIsNone(extlang.macrolanguage)
        self.assertEqual(extlang.language.macrolanguage.code, 'zh')
        self.assertEqual(extlang.prefix.code, 'zh')

    def test_unknown_scope_rejects_import(self) -> None:
        """
        Reject an unknown registry scope without partially loading the database.
        """
        registry = self.iana.read_text(encoding='utf-8')
        self.iana.write_text(
            registry.replace('Scope: collection', 'Scope: unknown'),
            encoding='utf-8',
        )
        with self.assertRaisesMessage(CommandError, 'unknown'):
            call_command('locale_sync_db', iana_path=self.iana, stdout=StringIO())

        self.assertFalse(PrimaryLanguageSubtag.objects.exists())
        self.assertFalse(Country.objects.exists())
