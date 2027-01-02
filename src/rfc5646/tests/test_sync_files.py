"""
Test locale reference sync without network access.
"""

import csv
import json
from argparse import ArgumentParser
from hashlib import sha256
from io import StringIO
from os import utime
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.error import URLError

from rfc5646.bin import refresh_data
from rfc5646.geography import iso3166_1
from rfc5646.geography import unm49
from rfc5646.refresh import data

DATASETS = data.DATASETS


def call_command(command: str, *, stdout: StringIO, **options: str | Path) -> None:
    """
    Run the standalone refresh with command-line defaults and fixture overrides.
    """
    parser = ArgumentParser(prog=command)
    data.add_path_arguments(parser, 'Output')
    arguments = vars(parser.parse_args([]))
    for name, value in options.items():
        if name in arguments:
            key = name
        else:
            key = name.removesuffix('_path')
        arguments[key] = value
    refresh_data.SnapshotRefresh().run(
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
        self.output = self.root / 'src' / 'rfc5646' / 'data'
        self.enterContext(patch.object(data, 'REFERENCE_DIRECTORY', self.output))
        self.readme_path = self.root / 'LICENSES' / 'README.markdown'
        self.readme_path.parent.mkdir()
        self.readme_path.write_text(
            '## Data sources\n\n'
            f'{refresh_data.README_TABLE_START}\n'
            '| [language_iso-639-5.csv](../src/rfc5646/data/language_iso-639-5.csv) '
            '| source | CSV | UTF-8 | Derived | Restricted | '
            '2020-01-01 | 2020-01-01 |\n'
            f'{refresh_data.README_TABLE_END}\n\n'
            '13. <a id="snapshot-note-13"></a>'
            '[language_iso-639-5.csv](../src/rfc5646/data/language_iso-639-5.csv):\n'
            '    - Snapshot: Derived\n',
            encoding='utf-8',
        )
        self.enterContext(patch.object(refresh_data, 'README_PATH', self.readme_path))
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
            data.ISO_COUNTRY_ASSIGNMENTS_URL: (
                b'{"3166-1":[{"alpha_2":"AU","alpha_3":"AUS","numeric":"036"}]}'
            ),
            data.ISO_SUBDIVISIONS_URL: self.subdivisions,
            data.ISO_FORMER_COUNTRIES_URL: self.former_countries,
            data.ISO_COUNTRY_DETAILS_URL: (
                b'{"countries":[{"alpha2_code":"AU","alpha3_code":"AUS",'
                b'"numeric_code":36,"short_name":"AUSTRALIA",'
                b'"short_name_lower_case":"Australia",'
                b'"status":"Officially assigned","subdivisions":[]},'
                b'{"alpha2_code":"GF","alpha3_code":"ASC",'
                b'"short_name":"Ascension Island","status":"Exceptionally reserved"},'
                b'{"alpha2_code":"DD","alpha3_code":"DDR",'
                b'"short_name":"German Democratic Republic","status":"Formerly used"}]}'
            ),
            f'{data.ISO_COUNTRY_NAMES_URL}-EN.csv': (
                b'Alpha-2,Alpha-3,Numeric,Short Name,Full Name,Independent,Remarks\n'
                b'AU,AUS,036,Australia,,true,\n'
            ),
            data.M49_URL: (
                f'<table id="downloadTableEN"><tr>{m49_header}</tr><tr>'
                f'{world}<td>Australia</td><td>036</td><td>AU</td><td>AUS</td>'
                '<td></td><td></td><td></td></tr></table>'
            ).encode(),
            data.M49_HISTORY_URL: (
                '<div id="changes"><div><h2>Recent changes</h2></div>'
                f'{history}<p><a name="ftn4"></a><sup>4</sup> Dissolved in 2010.</p>'
                '</div><table class="table table-striped"><tr><td>Other pane</td>'
                '</tr></table>'
            ).encode(),
            data.ISO_639_2_URL: (
                b'\xef\xbb\xbfeng||en|English|anglais\r\nace|||Achinese|aceh\r\n'
            ),
            data.ISO_639_2_CHANGES_URL: (
                b'<table border="1"><tr><th>ISO 639-1 Code<th>ISO 639-2 Code'
                b'<th>English name of Language<th>French name of Language'
                b'<th>Date Added or Changed<th>Category of Change<th>Notes'
                b'</tr><tr><td>jv<td>jav [-jaw]<td>Javanese<td>javanais'
                b'<td>2001-08-13<td>CC<td>Withdrawn</tr></table>'
            ),
            data.ISO_639_3_URL: (
                b'\xef\xbb\xbfId\tPart2B\tPart2T\tPart1\tScope\tLanguage_Type\t'
                b'Ref_Name\tComment\r\neng\teng\teng\ten\tI\tL\tEnglish\t\r\n'
            ),
            data.ISO_639_3_MACROLANGUAGES_URL: (
                b'\xef\xbb\xbfM_Id\tI_Id\tI_Status\r\nzho\tcmn\tA\r\n'
            ),
            data.ISO_639_3_RETIREMENTS_URL: (
                b'\xef\xbb\xbfId\tRef_Name\tRet_Reason\tChange_To\tRet_Remedy\tEffective\r\n'
                b'fri\tWestern Frisian\tC\tfry\t\t2005-11-16\r\n'
            ),
            data.ISO_639_5_URL: (
                b'<table class="Dynamic639-5OutputTables"><tr><th>Header</th></tr>'
                b'<tr><td>gem</td><td>Germanic languages</td><td>germaniques</td>'
                b'<td></td><td>ine : gem</td><td>a</td></tr>'
                b'<tr><td colspan="6"><ol><li id="note-a">Note text</li></ol></td></tr>'
                b'</table>'
            ),
            data.ISO_15924_URL: (
                b'\xef\xbb\xbf# header\r\nLatn;215;Latin;latin;Latin;1.1;2004-05-01\r\n'
            ),
            data.CLDR_SCRIPT_METADATA_URL: self.script_metadata,
            data.CLDR_LANGUAGE_GROUPS_URL: (
                b'<?xml version="1.0" encoding="UTF-8"?>\r\n'
                b'<supplementalData><languageGroups>'
                b'<languageGroup parent="gem">en de</languageGroup>'
                b'</languageGroups></supplementalData>\r\n'
            ),
            data.IANA_URL: self.registry,
        }

        self.sources[data.CLDR_BCP47_INDEX] = json.dumps(
            [dict(name=name) for name in data.t.SNAPSHOT_NAMES + data.u.SNAPSHOT_NAMES]
        ).encode()
        self.cldr_sha = 'a' * 40
        for dataset in DATASETS:
            if dataset.commit_history_url is None:
                continue
            name = Path(dataset.filename).name
            self.sources[dataset.commit_history_url] = json.dumps(
                [
                    dict(
                        sha=self.cldr_sha,
                        commit=dict(committer=dict(date='2026-11-20T12:00:00Z')),
                    ),
                ]
            ).encode()
            url = dataset.sources[0][1].replace('/main/', f'/{self.cldr_sha}/', 1)
            self.sources[url] = (data.t.SNAPSHOT_DIRECTORY / name).read_bytes()

    def _download(self, url: str) -> data.DownloadedSource:
        return data.DownloadedSource(self.sources[url], '2026-12-01')

    def test_saves_all_datasets_and_honors_path_override(self) -> None:
        """
        Save every dataset and retain the source and derived country fields.
        """
        iana_path = self.root / 'custom' / 'registry.txt'
        with patch.object(
            data, 'download_with_metadata', side_effect=self._download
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
        primary = self.output / 'country_iso-3166-1.csv'
        self.assertEqual(
            primary.read_bytes(), self.sources[f'{data.ISO_COUNTRY_NAMES_URL}-EN.csv']
        )
        country = iso3166_1.load_countries(primary)['AU']
        self.assertEqual(country._numeric_code, '036')
        self.assertEqual(country.name, 'Australia')
        self.assertEqual(country._status, 'Officially assigned')
        self.assertIsNone(country._change_history)
        supplemental = self.output / 'country_iso-3166-1_reserved.csv'
        supplemental_text = supplemental.read_text(encoding='utf-8')
        self.assertNotIn('GF', supplemental_text)
        self.assertIn(
            'DD,DDR,,German Democratic Republic,Formerly used', supplemental_text
        )
        reservations = iso3166_1._load_reserved_codes(supplemental)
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
            self.sources[data.ISO_639_2_URL],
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
            self.sources[data.ISO_639_3_URL],
        )
        self.assertFalse((self.output / 'language_iso-639-3.json').exists())
        self.assertEqual(
            (self.output / 'language_iso-639-3-macrolanguages.tab').read_bytes(),
            self.sources[data.ISO_639_3_MACROLANGUAGES_URL],
        )
        self.assertEqual(
            (self.output / 'language_iso-639-3-retirements.tab').read_bytes(),
            self.sources[data.ISO_639_3_RETIREMENTS_URL],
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
            self.sources[data.ISO_15924_URL],
        )
        self.assertFalse((self.output / 'scripts_iso-15924.json').exists())
        self.assertEqual(fetch.call_count, len(self.sources))
        generated_readme = self.readme_path.read_text(encoding='utf-8')
        for name in data.t.SNAPSHOT_NAMES + data.u.SNAPSHOT_NAMES:
            row = next(
                line
                for line in generated_readme.splitlines()
                if line.startswith(f'| [cldr/common/bcp47/{name}]')
            )
            self.assertIn('| 2026-11-20 |', row)

        self.assertIn(
            '[country_iso-3166-1.csv](../src/rfc5646/data/country_iso-3166-1.csv) |',
            generated_readme,
        )
        self.assertIn(
            'Derived<sup><a href="#snapshot-note-13">13</a></sup> | Restricted |',
            generated_readme,
        )
        self.assertIn(
            '| Bundled file | Data source | Format | Encoding | Snapshot | '
            'Status | Remote Date | Last Synced |',
            generated_readme,
        )
        self.assertIn('| Copy | Unverified |', generated_readme)
        self.assertIn('2026-11-18', generated_readme)
        self.assertTrue(generated_readme.endswith('    - Snapshot: Derived\n'))
        self.assertNotIn(' UTC', generated_readme)
        self.assertNotIn('HTTP', generated_readme)
        self.assertEqual(
            (self.output / 'language_unicode-cldr-groups.xml').read_bytes(),
            self.sources[data.CLDR_LANGUAGE_GROUPS_URL],
        )

    def test_disagreeing_assignments_preserve_both_snapshots(self) -> None:
        """
        Reject a code disagreement before replacing either ISO 3166-1 snapshot.
        """
        with patch.object(data, 'download_with_metadata', side_effect=self._download):
            call_command('locale_sync_files', stdout=StringIO())
            primary = self.output / 'country_iso-3166-1.csv'
            reserved = self.output / 'country_iso-3166-1_reserved.csv'
            old_primary = primary.read_bytes()
            old_reserved = reserved.read_bytes()
            self.sources[data.ISO_COUNTRY_ASSIGNMENTS_URL] = self.sources[
                data.ISO_COUNTRY_ASSIGNMENTS_URL
            ].replace(b'036', b'037')
            with self.assertRaisesRegex(ValueError, 'Conflicting assignments.*AU'):
                call_command('locale_sync_files', stdout=StringIO())
        self.assertEqual(primary.read_bytes(), old_primary)
        self.assertEqual(reserved.read_bytes(), old_reserved)

    def test_refresh_only_replaces_changed_files(self) -> None:
        """
        Keep the modification time of identical files during a mixed refresh.
        """
        with patch.object(data, 'download_with_metadata', side_effect=self._download):
            call_command('locale_sync_files', stdout=StringIO())
            unchanged = self.output / 'country_un-m-49.csv'
            utime(unchanged, (1, 1))
            original_mtime = unchanged.stat().st_mtime_ns
            readme = self.readme_path.read_text(encoding='utf-8')
            original_row = next(
                row
                for row in readme.splitlines()
                if row.startswith('| [country_un-m-49.csv]')
            )
            registry_row = next(
                row
                for row in readme.splitlines()
                if row.startswith('| [language_iana-subtag-registry.txt]')
            )
            old_registry_row = registry_row.rsplit(' | ', 1)[0] + ' | 1970-01-01 |'
            self.readme_path.write_text(
                readme.replace(registry_row, old_registry_row), encoding='utf-8'
            )

            registry = self.registry.replace(b'2026-11-18', b'2026-11-19')
            self.sources[data.IANA_URL] = registry
            output = StringIO()
            call_command('locale_sync_files', stdout=output)

        self.assertEqual(unchanged.stat().st_mtime_ns, original_mtime)
        self.assertEqual(
            (self.output / 'language_iana-subtag-registry.txt').read_bytes(), registry
        )
        self.assertIn('Unchanged un-m-49 at ', output.getvalue())
        self.assertIn('Saved iana to ', output.getvalue())
        updated_readme = self.readme_path.read_text(encoding='utf-8')
        self.assertIn(original_row, updated_readme)
        self.assertIn(registry_row.replace('2026-11-18', '2026-11-19'), updated_readme)

    def test_refresh_records_sil_download_checksums(self) -> None:
        """
        Recompute checksums for bundled downloads and ignore custom destinations.
        """
        filename = 'language_iso-639-3.tab'
        with patch.object(data, 'download_with_metadata', side_effect=self._download):
            call_command('locale_sync_files', stdout=StringIO())
            original = self.read_json(data.SIL_CHECKSUMS_FILENAME)
            self.assertCountEqual(original, data.SIL_SNAPSHOT_FILENAMES)
            self.assertEqual(
                original[filename], sha256(self.sources[data.ISO_639_3_URL]).hexdigest()
            )

            changed = self.sources[data.ISO_639_3_URL] + b'\r\n'
            self.sources[data.ISO_639_3_URL] = changed
            call_command(
                'locale_sync_files',
                iso_639_3=self.root / 'custom.tab',
                stdout=StringIO(),
            )
            self.assertEqual(self.read_json(data.SIL_CHECKSUMS_FILENAME), original)

            call_command('locale_sync_files', stdout=StringIO())
            self.assertEqual((self.output / filename).read_bytes(), changed)
            original[filename] = sha256(changed).hexdigest()
            self.assertEqual(self.read_json(data.SIL_CHECKSUMS_FILENAME), original)

    def test_readme_table_tracks_added_and_removed_dataset_definitions(self) -> None:
        """
        Reconcile the README table with the current dataset registry.
        """
        readme_before = self.readme_path.read_text(encoding='utf-8')
        readme_before = readme_before.replace(
            f'{refresh_data.README_TABLE_END}',
            '| obsolete source<br>`obsolete.json` | JSON | Copy | 2020-01-01 | '
            '2020-01-01 |\n'
            f'{refresh_data.README_TABLE_END}',
        )
        self.readme_path.write_text(readme_before, encoding='utf-8')
        reduced_datasets = DATASETS[:-1]
        with (
            patch.object(data, 'DATASETS', reduced_datasets),
            patch.object(data, 'download_with_metadata', side_effect=self._download),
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
        self.sources[data.M49_HISTORY_URL] = b'<div id="changes"></div>'
        with (
            patch.object(data, 'download_with_metadata', side_effect=self._download),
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
        self.output.mkdir(parents=True)
        destination = self.output / 'country_un-m-49.csv'
        destination.write_bytes(b'previous data')

        def fetch(url: str) -> data.DownloadedSource:
            if url == data.M49_URL:
                raise URLError('offline')
            return self._download(url)

        with (
            patch.object(data, 'download_with_metadata', side_effect=fetch),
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
        with patch.object(data, 'download_with_metadata', side_effect=self._download):
            call_command('locale_sync_files', iso_3166_2=destination, stdout=StringIO())
        self.assertEqual(destination.read_bytes(), self.subdivisions)
        self.assertFalse((self.output / 'country_iso-3166-2.json').exists())

        self.sources[data.ISO_SUBDIVISIONS_URL] = b'{"3166-2": []}'
        with (
            patch.object(data, 'download_with_metadata', side_effect=self._download),
            self.assertRaisesRegex(ValueError, 'No ISO 3166-2 subdivision records'),
        ):
            call_command('locale_sync_files', iso_3166_2=destination, stdout=StringIO())
        self.assertEqual(destination.read_bytes(), self.subdivisions)

    def test_invalid_former_country_response_preserves_overridden_path(self) -> None:
        """
        Honor the former country path override and preserve it on invalid data.
        """
        destination = self.root / 'former-countries.json'
        with patch.object(data, 'download_with_metadata', side_effect=self._download):
            call_command('locale_sync_files', iso_3166_3=destination, stdout=StringIO())
        self.assertEqual(destination.read_bytes(), self.former_countries)
        self.assertFalse((self.output / 'country_iso-3166-3.json').exists())

        self.sources[data.ISO_FORMER_COUNTRIES_URL] = b'{"3166-3": []}'
        with (
            patch.object(data, 'download_with_metadata', side_effect=self._download),
            self.assertRaisesRegex(ValueError, 'No ISO 3166-3 former country records'),
        ):
            call_command('locale_sync_files', iso_3166_3=destination, stdout=StringIO())
        self.assertEqual(destination.read_bytes(), self.former_countries)

    def test_invalid_cldr_response_preserves_previous_file(self) -> None:
        """
        Keep a prior CSV when the remote response lacks script metadata.
        """
        self.output.mkdir(parents=True)
        path = self.output / 'scripts_unicode-cldr-metadata.csv'
        path.write_bytes(self.script_metadata)
        self.sources[data.CLDR_SCRIPT_METADATA_URL] = b'<html>Error</html>'

        with (
            patch.object(data, 'download_with_metadata', side_effect=self._download),
            self.assertRaisesRegex(ValueError, 'Invalid Unicode CLDR'),
        ):
            call_command('locale_sync_files', stdout=StringIO())

        self.assertEqual(path.read_bytes(), self.script_metadata)
        self.assertEqual(
            (self.output / 'language_iana-subtag-registry.txt').read_bytes(),
            self.registry,
        )

    def test_invalid_transform_xml_preserves_snapshot(self) -> None:
        """
        Keep the previous transform file if its replacement is malformed.
        """
        self.enterContext(patch.object(data, 'download_with_metadata', self._download))
        call_command('rfc5646-refresh', stdout=StringIO())
        name = 'transform.xml'
        path = self.output / 'cldr/common/bcp47' / name
        previous = path.read_bytes()
        pinned_base = data.CLDR_BCP47_BASE.replace('/main/', f'/{self.cldr_sha}/', 1)
        self.sources[f'{pinned_base}/{name}'] = b'<broken'
        with self.assertRaisesRegex(ValueError, 'Invalid CLDR transform XML'):
            call_command('rfc5646-refresh', stdout=StringIO())
        self.assertEqual(path.read_bytes(), previous)

    def test_invalid_locale_xml_preserves_snapshot(self) -> None:
        """
        Keep the previous locale file if its replacement is malformed.
        """
        self.enterContext(patch.object(data, 'download_with_metadata', self._download))
        call_command('rfc5646-refresh', stdout=StringIO())
        name = 'calendar.xml'
        path = self.output / 'cldr/common/bcp47' / name
        previous = path.read_bytes()
        pinned_base = data.CLDR_BCP47_BASE.replace('/main/', f'/{self.cldr_sha}/', 1)
        self.sources[f'{pinned_base}/{name}'] = b'<broken'
        with self.assertRaisesRegex(ValueError, 'Invalid CLDR locale XML'):
            call_command('rfc5646-refresh', stdout=StringIO())
        self.assertEqual(path.read_bytes(), previous)

    def read_json(self, filename: str) -> dict[str, list[dict[str, object]]]:
        """
        Read a generated dataset from its default path.
        """
        return json.loads((self.output / filename).read_text(encoding='utf-8'))
