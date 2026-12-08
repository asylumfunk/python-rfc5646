"""
Test locale reference sync without network access.
"""

import csv
import json
from argparse import ArgumentParser
from io import StringIO
from os import utime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import URLError

from rfc5646 import refresh as locale_sync_files
from rfc5646 import sync_files
from rfc5646.geography import iso3166_1
from rfc5646.geography import unm49

DATASETS = sync_files.DATASETS


def call_command(command: str, *, stdout: StringIO, **options: str | Path) -> None:
    """
    Run the standalone refresh with command-line defaults and fixture overrides.
    """
    parser = ArgumentParser(prog=command)
    sync_files.add_path_arguments(parser, 'Output')
    arguments = vars(parser.parse_args([]))
    for name, value in options.items():
        key = name if name in arguments else name.removesuffix('_path')
        arguments[key] = value
    locale_sync_files.SnapshotRefresh().run(
        arguments, report=lambda message: stdout.write(message + '\n')
    )


class LocaleSyncFilesTests(TestCase):
    """
    Exercise source conversion, destination handling, and failed downloads.
    """

    def setUp(self) -> None:
        """
        Set up a temporary project root and representative publisher responses.
        """
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.output = self.root / 'data'
        self.enterContext(patch.object(sync_files, 'REFERENCE_DIRECTORY', self.output))
        self.readme_path = self.root / 'README.markdown'
        self.readme_path.write_text(
            '## Data sources\n\n'
            f'{locale_sync_files.README_TABLE_START}\n'
            f'{locale_sync_files.README_TABLE_END}\n',
            encoding='utf-8',
        )
        self.enterContext(
            patch.object(locale_sync_files, 'README_PATH', self.readme_path)
        )
        world = '<td>001</td><td>World</td>' + '<td></td>' * 6
        m49_header = ''.join(f'<td>{column}</td>' for column in unm49.COUNTRY_COLUMNS)
        self.registry = (
            b'File-Date: 2026-11-18\n%%\nType: language\nSubtag: zh\n'
            b'Scope: macrolanguage\nAdded: 2005-10-16\n'
        )
        self.script_metadata = (
            b',,,\r\nWR,Name,Script_Code,RTL?\r\n1,Arabic,Arab,Yes\r\n'
        )
        self.subdivisions = (
            b'{"3166-2": [{"code": "AU-NSW", '
            b'"name": "New South Wales", "type": "State"}]}\n'
        )
        self.former_countries = (
            b'{"3166-3": [{"alpha_2": "AN", "alpha_4": "ANHH", '
            b'"name": "Netherlands Antilles", "withdrawal_date": "2010-12-15"}]}\n'
        )
        historical_tables = (
            (
                'Country, area or region numerical codes added or changed since 1982:',
                '<th>Date of change</th>',
                '<td>531</td><td>Cura&ccedil;ao</td><td>2010</td><td>See note 4.</td>',
            ),
            (
                'Name changes with no change in code since 1982:',
                '',
                '<td>028</td><td>Antigua and Barbuda</td><td>Formerly Antigua</td>',
            ),
            (
                'Codes not in current use since 1982:',
                '',
                '<td>530, 532</td><td>Netherlands Antilles</td><td>See note 4.</td>',
            ),
            (
                'Re-introduced to the M49 numerical code list from the '
                'ISO-3166 numerical code list.',
                '',
                '<td>010</td><td>Antarctica</td><td></td>',
            ),
            (
                'Removed from the M49 numerical code list',
                '',
                '<td>830</td><td>Channel Islands</td><td></td>',
            ),
        )
        history = ''.join(
            f'<h4>{title}</h4><table class="table table-striped">'
            f'<tr><th>Numerical code</th><th>Country or area</th>{date_heading}'
            f'<th>Note</th></tr><tr>{row}</tr></table>'
            for title, date_heading, row in historical_tables
        )
        self.sources = {
            sync_files.ISO_COUNTRY_ASSIGNMENTS_URL: (
                b'{"3166-1":[{"alpha_2":"AU","alpha_3":"AUS","numeric":"036"}]}'
            ),
            sync_files.ISO_SUBDIVISIONS_URL: self.subdivisions,
            sync_files.ISO_FORMER_COUNTRIES_URL: self.former_countries,
            sync_files.ISO_COUNTRY_DETAILS_URL: (
                b'{"countries":[{"alpha2_code":"AU","alpha3_code":"AUS",'
                b'"numeric_code":36,"short_name":"AUSTRALIA",'
                b'"short_name_lower_case":"Australia",'
                b'"status":"Officially assigned","subdivisions":[]},'
                b'{"alpha2_code":"GF","alpha3_code":"ASC",'
                b'"short_name":"Ascension Island","status":"Exceptionally reserved"}]}'
            ),
            f'{sync_files.ISO_COUNTRY_NAMES_URL}-EN.csv': (
                b'Alpha-2,Alpha-3,Numeric,Independent,Remarks\nAU,AUS,036,false,\n'
            ),
            sync_files.M49_URL: (
                f'<table id="downloadTableEN"><tr>{m49_header}</tr><tr>'
                f'{world}<td>Australia</td><td>036</td><td>AU</td><td>AUS</td>'
                '<td></td><td></td><td></td></tr></table>'
            ).encode(),
            sync_files.M49_HISTORY_URL: (
                '<div id="changes"><div><h2>Recent changes</h2></div>'
                f'{history}<p><a name="ftn4"></a><sup>4</sup> Dissolved in 2010.</p>'
                '</div><table class="table table-striped"><tr><td>Other pane</td>'
                '</tr></table>'
            ).encode(),
            sync_files.ISO_639_2_URL: (
                b'\xef\xbb\xbfeng||en|English|anglais\r\nace|||Achinese|aceh\r\n'
            ),
            sync_files.ISO_639_2_CHANGES_URL: (
                b'<table border="1"><tr><th>ISO 639-1 Code<th>ISO 639-2 Code'
                b'<th>English name of Language<th>French name of Language'
                b'<th>Date Added or Changed<th>Category of Change<th>Notes'
                b'</tr><tr><td>jv<td>jav [-jaw]<td>Javanese<td>javanais'
                b'<td>2001-08-13<td>CC<td>Withdrawn</tr></table>'
            ),
            sync_files.ISO_639_3_URL: (
                b'\xef\xbb\xbfId\tPart2B\tPart2T\tPart1\tScope\tLanguage_Type\t'
                b'Ref_Name\tComment\r\neng\teng\teng\ten\tI\tL\tEnglish\t\r\n'
            ),
            sync_files.ISO_639_3_MACROLANGUAGES_URL: (
                b'\xef\xbb\xbfM_Id\tI_Id\tI_Status\r\nzho\tcmn\tA\r\n'
            ),
            sync_files.ISO_639_3_RETIREMENTS_URL: (
                b'\xef\xbb\xbfId\tRef_Name\tRet_Reason\tChange_To\tRet_Remedy\tEffective\r\n'
                b'fri\tWestern Frisian\tC\tfry\t\t2005-11-16\r\n'
            ),
            sync_files.ISO_639_5_URL: (
                b'<table class="Dynamic639-5OutputTables"><tr><th>Header</th></tr>'
                b'<tr><td>gem</td><td>Germanic languages</td><td>germaniques</td>'
                b'<td></td><td>ine : gem</td><td>a</td></tr>'
                b'<tr><td colspan="6"><ol><li id="note-a">Note text</li></ol></td></tr>'
                b'</table>'
            ),
            sync_files.ISO_15924_URL: (
                b'\xef\xbb\xbf# header\r\nLatn;215;Latin;latin;Latin;1.1;2004-05-01\r\n'
            ),
            sync_files.CLDR_SCRIPT_METADATA_URL: self.script_metadata,
            sync_files.CLDR_LANGUAGE_GROUPS_URL: (
                b'<?xml version="1.0" encoding="UTF-8"?>\r\n'
                b'<supplementalData><languageGroups>'
                b'<languageGroup parent="gem">en de</languageGroup>'
                b'</languageGroups></supplementalData>\r\n'
            ),
            sync_files.IANA_URL: self.registry,
        }

    def _download(self, url: str) -> sync_files.DownloadedSource:
        return sync_files.DownloadedSource(self.sources[url], '2026-12-01')

    def test_saves_all_datasets_and_honors_path_override(self) -> None:
        """
        Save every dataset and retain the source and derived country fields.
        """
        iana_path = self.root / 'custom' / 'registry.txt'
        with patch.object(
            sync_files, 'download_with_metadata', side_effect=self._download
        ) as fetch:
            call_command('locale_sync_files', iana_path=iana_path, stdout=StringIO())

        self.assertEqual(iana_path.read_bytes(), self.registry)
        self.assertFalse((self.output / 'language_iana-subtag-registry.txt').exists())
        self.assertEqual(
            (self.output / 'scripts_unicode-cldr-metadata.csv').read_bytes(),
            self.script_metadata,
        )
        for dataset in DATASETS[:-1]:
            self.assertTrue((self.output / dataset.filename).is_file())
        country_records = self.read_json('country_iso-3166-1_details.json')['countries']
        country = next(row for row in country_records if row['alpha2_code'] == 'AU')
        self.assertEqual(str(country['numeric_code']).zfill(3), '036')
        self.assertEqual(country['short_name_lower_case'], 'Australia')
        self.assertNotIn('short_name_fr', country)
        self.assertEqual(
            (self.output / 'country_iso-3166-1_fallback.csv').read_text(
                encoding='utf-8'
            ),
            'Alpha-2,Alpha-3,Numeric,Name,Independent,Remarks\n',
        )
        self.assertFalse((self.output / 'country_iso-3166-1_reserved.json').exists())
        reservations = iso3166_1._load_reserved_codes(
            self.output / 'country_iso-3166-1_details.json'
        )
        self.assertEqual(len(reservations), 1)
        self.assertEqual(reservations['AC'].alpha3_code, 'ASC')
        self.assertEqual(reservations['AC'].name, 'Ascension Island')
        self.assertEqual(
            (self.output / 'country_iso-3166-2.json').read_bytes(),
            self.subdivisions,
        )
        self.assertEqual(
            (self.output / 'country_iso-3166-3.json').read_bytes(),
            self.former_countries,
        )
        m49_path = self.output / 'country_un-m-49.csv'
        self.assertEqual(
            m49_path.read_bytes(),
            (
                ','.join(unm49.COUNTRY_COLUMNS)
                + '\n'
                + ','.join(
                    [
                        '001',
                        'World',
                        '',
                        '',
                        '',
                        '',
                        '',
                        '',
                        'Australia',
                        '036',
                        'AU',
                        'AUS',
                        '',
                        '',
                        '',
                    ]
                )
            ).encode('utf-8'),
        )
        history = self.read_json('country_un-m-49_history.json')
        changes = history['history']
        self.assertEqual(
            [record['change_type'] for record in changes],
            [
                'code_change',
                'name_change',
                'code_no_longer_in_use',
                'code_reintroduced',
                'code_removed',
            ],
        )
        self.assertEqual(changes[0]['country_or_area'], 'Curaçao')
        self.assertEqual(changes[0]['date_of_change'], '2010')
        self.assertEqual(
            changes[2]['m49_codes'],
            [
                '530',
                '532',
            ],
        )
        self.assertIsNone(changes[2]['date_of_change'])
        self.assertEqual(changes[2]['note'], 'See note 4.')
        self.assertEqual(history['notes']['ftn4'], 'Dissolved in 2010.')
        self.assertFalse((self.output / 'language_iso-639-1.json').exists())
        self.assertEqual(
            (self.output / 'language_iso-639-2.txt').read_bytes(),
            self.sources[sync_files.ISO_639_2_URL],
        )
        self.assertFalse((self.output / 'language_iso-639-2.json').exists())
        self.assertEqual(
            (self.output / 'language_iso-639-2_changes.csv').read_bytes(),
            b'ISO 639-1 Code,ISO 639-2 Code,English name of Language,'
            b'French name of Language,Date Added or Changed,Category of Change,Notes\n'
            b'jv,jav [-jaw],Javanese,javanais,2001-08-13,CC,Withdrawn\n',
        )
        self.assertEqual(
            (self.output / 'language_iso-639-3.tab').read_bytes(),
            self.sources[sync_files.ISO_639_3_URL],
        )
        self.assertFalse((self.output / 'language_iso-639-3.json').exists())
        self.assertEqual(
            (self.output / 'language_iso-639-3-macrolanguages.tab').read_bytes(),
            self.sources[sync_files.ISO_639_3_MACROLANGUAGES_URL],
        )
        self.assertEqual(
            (self.output / 'language_iso-639-3-retirements.tab').read_bytes(),
            self.sources[sync_files.ISO_639_3_RETIREMENTS_URL],
        )
        with (self.output / 'language_iso-639-5.csv').open(
            encoding='utf-8', newline=''
        ) as source:
            iso639_5_record = next(csv.DictReader(source))
        self.assertEqual(iso639_5_record['notes'], 'a')
        self.assertEqual(iso639_5_record['footnote'], 'Note text')
        self.assertNotIn('name_fr', iso639_5_record)
        self.assertEqual(
            (self.output / 'scripts_iso-15924.txt').read_bytes(),
            self.sources[sync_files.ISO_15924_URL],
        )
        self.assertFalse((self.output / 'scripts_iso-15924.json').exists())
        self.assertEqual(fetch.call_count, len(self.sources))
        generated_readme = self.readme_path.read_text(encoding='utf-8')
        self.assertIn(
            '[country_iso-3166-1_details.json](data/country_iso-3166-1_details.json)',
            generated_readme,
        )
        self.assertIn(
            'Derived<sup><a href="#derived-snapshot-note-4">4</a></sup>',
            generated_readme,
        )
        self.assertIn(
            '| Format | Encoding | Snapshot | Remote Date | Last Synced |',
            generated_readme,
        )
        self.assertIn('2026-11-18', generated_readme)
        self.assertNotIn(' UTC', generated_readme)
        self.assertNotIn('HTTP', generated_readme)
        self.assertNotIn('2026-01-05', generated_readme)
        self.assertEqual(
            (self.output / 'language_unicode-cldr-groups.xml').read_bytes(),
            self.sources[sync_files.CLDR_LANGUAGE_GROUPS_URL],
        )

    def test_refresh_only_replaces_changed_files(self) -> None:
        """
        Keep the modification time of identical files during a mixed refresh.
        """
        with patch.object(
            sync_files, 'download_with_metadata', side_effect=self._download
        ):
            call_command('locale_sync_files', stdout=StringIO())
            unchanged = self.output / 'country_un-m-49.csv'
            utime(unchanged, (1, 1))
            original_mtime = unchanged.stat().st_mtime_ns

            registry = self.registry.replace(b'2026-11-18', b'2026-11-19')
            self.sources[sync_files.IANA_URL] = registry
            output = StringIO()
            call_command('locale_sync_files', stdout=output)

        self.assertEqual(unchanged.stat().st_mtime_ns, original_mtime)
        self.assertEqual(
            (self.output / 'language_iana-subtag-registry.txt').read_bytes(), registry
        )
        self.assertIn('Unchanged un-m-49 at ', output.getvalue())
        self.assertIn('Saved iana to ', output.getvalue())

    def test_readme_table_tracks_added_and_removed_dataset_definitions(self) -> None:
        """
        Reconcile the README table with the current dataset registry.
        """
        readme_before = self.readme_path.read_text(encoding='utf-8')
        readme_before = readme_before.replace(
            f'{locale_sync_files.README_TABLE_END}',
            '| obsolete source<br>`obsolete.json` | JSON | Copy | 2020-01-01 | '
            '2020-01-01 |\n'
            f'{locale_sync_files.README_TABLE_END}',
        )
        self.readme_path.write_text(readme_before, encoding='utf-8')
        reduced_datasets = DATASETS[:-1]
        with (
            patch.object(sync_files, 'DATASETS', reduced_datasets),
            patch.object(locale_sync_files, 'DATASETS', reduced_datasets),
            patch.object(
                sync_files, 'download_with_metadata', side_effect=self._download
            ),
        ):
            call_command('locale_sync_files', stdout=StringIO())

        generated_readme = self.readme_path.read_text(encoding='utf-8')
        self.assertNotIn('obsolete.json', generated_readme)
        self.assertNotIn('language_iana-subtag-registry.txt', generated_readme)
        self.assertIn('## Data sources', generated_readme)

    def test_invalid_m49_history_preserves_the_overridden_destination(self) -> None:
        """
        Report a missing change table without overwriting the existing snapshot.
        """
        destination = self.root / 'history.json'
        destination.write_bytes(b'previous data')
        self.sources[sync_files.M49_HISTORY_URL] = b'<div id="changes"></div>'
        with (
            patch.object(
                sync_files, 'download_with_metadata', side_effect=self._download
            ),
            self.assertRaisesRegex(ValueError, 'un-m-49-history'),
        ):
            call_command(
                'locale_sync_files', un_m_49_history_path=destination, stdout=StringIO()
            )
        self.assertEqual(destination.read_bytes(), b'previous data')
        self.assertTrue((self.output / 'country_un-m-49.csv').is_file())

    def test_failed_download_preserves_file_and_other_datasets_still_save(self) -> None:
        """
        Leave existing files untouched on failure and report the failed dataset.
        """
        self.output.mkdir()
        destination = self.output / 'country_un-m-49.csv'
        destination.write_bytes(b'previous data')

        def fetch(url: str) -> sync_files.DownloadedSource:
            if url == sync_files.M49_URL:
                raise URLError('offline')
            return self._download(url)

        with (
            patch.object(sync_files, 'download_with_metadata', side_effect=fetch),
            self.assertRaisesRegex(ValueError, 'un-m-49'),
        ):
            call_command('locale_sync_files', stdout=StringIO())
        self.assertEqual(destination.read_bytes(), b'previous data')
        self.assertEqual(
            (self.output / 'language_iana-subtag-registry.txt').read_bytes(),
            self.registry,
        )

    def test_invalid_subdivision_response_preserves_overridden_path(self) -> None:
        """
        Honor the subdivision path override and preserve it on invalid data.
        """
        destination = self.root / 'subdivisions.json'
        with patch.object(
            sync_files, 'download_with_metadata', side_effect=self._download
        ):
            call_command('locale_sync_files', iso_3166_2=destination, stdout=StringIO())
        self.assertEqual(destination.read_bytes(), self.subdivisions)
        self.assertFalse((self.output / 'country_iso-3166-2.json').exists())

        self.sources[sync_files.ISO_SUBDIVISIONS_URL] = b'{"3166-2": []}'
        with (
            patch.object(
                sync_files, 'download_with_metadata', side_effect=self._download
            ),
            self.assertRaisesRegex(ValueError, 'No ISO 3166-2 subdivision records'),
        ):
            call_command('locale_sync_files', iso_3166_2=destination, stdout=StringIO())
        self.assertEqual(destination.read_bytes(), self.subdivisions)

    def test_invalid_former_country_response_preserves_overridden_path(self) -> None:
        """
        Honor the former country path override and preserve it on invalid data.
        """
        destination = self.root / 'former-countries.json'
        with patch.object(
            sync_files, 'download_with_metadata', side_effect=self._download
        ):
            call_command('locale_sync_files', iso_3166_3=destination, stdout=StringIO())
        self.assertEqual(destination.read_bytes(), self.former_countries)
        self.assertFalse((self.output / 'country_iso-3166-3.json').exists())

        self.sources[sync_files.ISO_FORMER_COUNTRIES_URL] = b'{"3166-3": []}'
        with (
            patch.object(
                sync_files, 'download_with_metadata', side_effect=self._download
            ),
            self.assertRaisesRegex(ValueError, 'No ISO 3166-3 former country records'),
        ):
            call_command('locale_sync_files', iso_3166_3=destination, stdout=StringIO())
        self.assertEqual(destination.read_bytes(), self.former_countries)

    def test_invalid_cldr_response_preserves_previous_file(self) -> None:
        """
        Keep a prior CSV when the remote response lacks script metadata.
        """
        self.output.mkdir()
        path = self.output / 'scripts_unicode-cldr-metadata.csv'
        path.write_bytes(self.script_metadata)
        self.sources[sync_files.CLDR_SCRIPT_METADATA_URL] = b'<html>Error</html>'

        with (
            patch.object(
                sync_files, 'download_with_metadata', side_effect=self._download
            ),
            self.assertRaisesRegex(ValueError, 'Invalid Unicode CLDR'),
        ):
            call_command('locale_sync_files', stdout=StringIO())

        self.assertEqual(path.read_bytes(), self.script_metadata)
        self.assertEqual(
            (self.output / 'language_iana-subtag-registry.txt').read_bytes(),
            self.registry,
        )

    def read_json(self, filename: str) -> dict[str, list[dict[str, object]]]:
        """
        Read a generated dataset from its default path.
        """
        return json.loads((self.output / filename).read_text(encoding='utf-8'))
