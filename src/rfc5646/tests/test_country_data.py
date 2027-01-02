"""
Test country lookups from local snapshots and the combined view.
"""

import csv
import json
from collections.abc import Mapping
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from unittest.mock import patch

from rfc5646 import geography
from rfc5646.geography import iso3166_1
from rfc5646.geography import unm49
from rfc5646.geography.common import CountryCollection
from rfc5646.subtag import iana
from rfc5646.subtag import region


class CountryDataTests(TestCase):
    """
    Exercise country data without a database or network access.
    """

    def setUp(self) -> None:
        """
        Write snapshots with a shared code and an unmatched entry in each source.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        self.iso_path = root / 'iso.json'
        self.un_path = root / 'un.csv'
        self.iso_records = [
            {
                'alpha2_code': 'AD',
                'alpha3_code': 'AND',
                'numeric_code': '020',
                'short_name': 'ANDORRA',
                'short_name_lower_case': 'Andorra',
            },
            {
                'alpha2_code': 'TW',
                'alpha3_code': 'TWN',
                'numeric_code': '158',
                'short_name': 'TAIWAN',
                'short_name_lower_case': 'Taiwan',
            },
        ]
        self.un_records = [
            {
                'country_or_area': 'Andorra (UN)',
                'm49_code': '020',
                'global_code': '001',
                'global_name': 'World',
                'region_code': '150',
                'region_name': 'Europe',
                'subregion_code': '039',
                'subregion_name': 'Southern Europe',
                'intermediate_region_code': '',
                'intermediate_region_name': '',
                'iso_alpha2_code': 'AD',
                'iso_alpha3_code': 'AND',
            },
            {
                'country_or_area': 'Example area',
                'm49_code': '999',
                'global_code': '001',
                'global_name': 'World',
                'region_code': '',
                'region_name': '',
                'subregion_code': '',
                'subregion_name': '',
                'intermediate_region_code': '',
                'intermediate_region_name': '',
            },
        ]
        self.write_snapshot(self.iso_path, self.iso_records)
        self.write_un_snapshot(self.un_records)

    def write_snapshot(
        self, path: Path, records: Sequence[Mapping[str, object]]
    ) -> None:
        """
        Save country records in the sync command's JSON format.
        """
        path.write_text(json.dumps({'countries': records}), encoding='utf-8')

    def write_un_snapshot(self, records: Sequence[Mapping[str, str]]) -> None:
        """
        Save an English UN Overview CSV fixture.
        """
        with self.un_path.open('w', encoding='utf-8', newline='') as snapshot:
            writer = csv.writer(snapshot)
            writer.writerow(unm49.COUNTRY_COLUMNS)
            writer.writerows(
                [record.get(column, '') for column in unm49.COUNTRY_COLUMNS.values()]
                for record in records
            )

    def test_collection_loads_once_and_indexes_case_insensitively(self) -> None:
        """
        Support lazy, case-insensitive lookup and one iteration per record.
        """
        load = Mock(side_effect=lambda: iso3166_1.load_countries(self.iso_path))
        countries = CountryCollection(load)
        load.assert_not_called()

        self.assertEqual(countries['ad']._numeric_code, '020')
        self.assertEqual(countries['AD']._short_name_lower_case, 'Andorra')
        self.assertEqual(list(countries), ['AD', 'TW'])
        self.assertEqual(len(countries.values()), 2)
        self.assertIsNone(countries.get('XX'))
        load.assert_called_once_with()

    def test_un_country_collection_accepts_m49_codes(self) -> None:
        """
        Resolve padded M49 codes for countries and areas without adding keys.
        """
        countries = unm49.UNM49CountryCollection(
            lambda: unm49._load_countries(self.un_path),
            alpha3_code=lambda country: country._iso_alpha3_code,
        )

        self.assertIs(countries['020'], countries['AD'])
        self.assertIs(countries['020'], countries['and'])
        self.assertEqual(countries['999'].name, 'Example area')
        self.assertIsNone(countries.get('20'))
        self.assertIsNone(countries.get('000'))
        self.assertEqual(
            list(countries),
            [
                'AD',
                '999',
            ],
        )

    def test_meta_collection_accepts_numeric_codes(self) -> None:
        """
        Resolve padded numeric codes to the same records as alpha-2 codes.
        """
        countries = geography.MetaCountryCollection(
            lambda: geography._combine_countries(
                iso3166_1.load_countries(self.iso_path),
                unm49._load_countries(self.un_path),
            ),
        )

        self.assertIs(countries['020'], countries['ad'])
        self.assertIs(countries.get('158'), countries['TW'])
        self.assertEqual(countries['999'].name, 'Example area')
        self.assertIsNone(countries.get('000'))
        self.assertEqual(
            list(countries),
            [
                '999',
                'AD',
                'TW',
            ],
        )

    def test_un_history_indexes_every_change_and_resolves_successors(self) -> None:
        """
        Preserve grouped rows and link splits, merges, and historical successors.
        """
        history = unm49.HISTORY
        self.assertIsNone(history.get('20'))
        self.assertIsNone(history.get('000'))
        self.assertIsNone(unm49.COUNTRIES.get('200'))
        self.assertEqual(history['200'].records[0].country_or_area, 'Czechoslovakia')
        self.assertEqual(
            history['200'].successors,
            (
                unm49.COUNTRIES['203'],
                unm49.COUNTRIES['703'],
            ),
        )
        self.assertEqual(history['278'].successors, (unm49.COUNTRIES['276'],))
        self.assertIs(history['532'].records[0], history['530'].records[0])
        self.assertIn('Aruba', history['532'].records[0].footnotes[0])
        self.assertIs(history['532'].successors[0], history['530'])
        self.assertEqual(
            history['532'].successors[0].successor_codes, ('531', '534', '535')
        )
        self.assertIs(history['062'].successors[0], unm49.SUBREGIONS['034'])
        self.assertIs(history['062'].successors[1], unm49.SUBREGIONS['143'])
        self.assertEqual(len(history['807'].records), 2)
        self.assertEqual(history['274'].successors, ())
        self.assertEqual(len(history['810'].successors), 15)
        for entry in history.values():
            with self.subTest(code=entry.code):
                self.assertEqual(
                    tuple(successor.code for successor in entry.successors),
                    entry.successor_codes,
                )

    def test_un_history_derives_successor_codes_from_snapshot_notes(self) -> None:
        """
        Discover new links from the source and deduplicate repeated references.
        """
        path = self.un_path.with_suffix('.json')
        path.write_text(
            '{"history":['
            '{"change_type":"code_change","m49_codes":["902"],'
            '"country_or_area":"New area","date_of_change":"2026",'
            '"note":"Formerly part of Former area (numerical code 900)."},'
            '{"change_type":"code_reintroduced","m49_codes":["903"],'
            '"country_or_area":"Reintroduced area","date_of_change":null,'
            '"note":"See footnote 1/"},'
            '{"change_type":"code_no_longer_in_use","m49_codes":["900"],'
            '"country_or_area":"Former area","date_of_change":null,'
            '"note":"As of 2026, refer to New area (code 902)."}],'
            '"notes":{"ftn1":"Reintroduced area (numerical code 903) formed '
            'from Former area (numerical code 900)."}}',
            encoding='utf-8',
        )
        history = unm49._load_history(path)
        self.assertEqual(
            history['900'].successor_codes,
            (
                '902',
                '903',
            ),
        )
        self.assertEqual(history['902'].successor_codes, ())

    def test_country_collections_accept_alpha3_aliases(self) -> None:
        """
        Resolve alpha-3 aliases without adding entries or losing primary keys.
        """
        self.un_records[1]['iso_alpha3_code'] = 'EXA'
        self.write_un_snapshot(self.un_records)
        iso_records = iso3166_1.load_countries(self.iso_path)
        un_records = unm49._load_countries(self.un_path)
        self.enterContext(patch.dict(iso3166_1.COUNTRIES.__dict__))
        self.enterContext(patch.dict(unm49.COUNTRIES.__dict__))
        for collection, records in (
            (iso3166_1.COUNTRIES, iso_records),
            (unm49.COUNTRIES, un_records),
        ):
            collection.__dict__['_countries'] = records
            collection.__dict__.pop('_countries_by_alpha3_code', None)
            self.assertIs(collection['aNd'], records['AD'])
            self.assertIsNone(collection.get('ABC'))
            self.assertEqual(list(collection), list(records))

        countries = self._patch_geography()
        self.assertIs(countries['and'], countries['020'])
        self.assertIs(countries['TWN'], countries['TW'])
        self.assertIs(countries['exa'], countries['999'])
        self.assertIsNone(countries.get('ZZZ'))
        self.assertEqual(len(countries), 3)
        self.assertIs(unm49.PLANETS['001'].countries['EXA'], countries['999'])
        self.assertIsNone(unm49.PLANETS['001'].countries.get('TWN'))

    def test_iso_country_change_history_parses_dates(self) -> None:
        """
        Parse ISO dates while preserving the rest of each history entry.
        """
        record = dict(
            self.iso_records[0],
            change_history=[
                {
                    'date': '2015-11-27',
                    'short_description_en': 'Update List Source',
                },
            ],
        )
        self.write_snapshot(
            self.iso_path,
            [
                record,
                self.iso_records[1],
            ],
        )
        iso_countries = iso3166_1.load_countries(self.iso_path)
        countries = geography._combine_countries(iso_countries, {})

        self.assertEqual(
            iso_countries['AD']._change_history,
            [
                {
                    'date': date(2015, 11, 27),
                    'short_description_en': 'Update List Source',
                },
            ],
        )
        self.assertIsNone(iso_countries['TW']._change_history)
        self.assertIs(
            countries['AD']._change_history, iso_countries['AD']._change_history
        )

    def test_composite_proxies_both_sources_and_retains_unmatched_entries(self) -> None:
        """
        Expose both source records and retain UN areas without ISO codes.
        """
        iso_countries = iso3166_1.load_countries(self.iso_path)
        un_countries = unm49._load_countries(self.un_path)
        countries = geography._combine_countries(iso_countries, un_countries)
        andorra = countries['AD']

        self.assertEqual(set(countries), {'999', 'AD', 'TW'})
        self.assertEqual(andorra.name, 'Andorra')
        self.assertEqual(andorra.code, 'AD')
        self.assertEqual(iso_countries['AD'].name, 'Andorra')
        self.assertEqual(iso_countries['AD'].code, 'AD')
        self.assertEqual(un_countries['AD'].name, 'Andorra (UN)')
        self.assertEqual(un_countries['AD'].code, '020')
        self.assertIs(andorra._iso3166_1, iso_countries['AD'])
        self.assertIs(andorra._unm49, un_countries['AD'])
        self.assertEqual(andorra._alpha3_code, 'AND')
        self.assertEqual(andorra._region_name, 'Europe')
        self.assertEqual(andorra._m49_code, '020')
        self.assertIsNone(countries['TW']._region_name)
        self.assertIsNone(countries['999']._short_name)
        self.assertEqual(countries['999'].name, 'Example area')
        with self.assertRaises(AttributeError):
            getattr(andorra, 'unrecognized_field')

    def test_un_country_membership_flags_are_booleans(self) -> None:
        """
        Convert populated flags to True and empty or omitted flags to False.
        """
        for flag in (
            'least_developed_countries',
            'landlocked_developing_countries',
            'small_island_developing_states',
        ):
            with self.subTest(flag=flag):
                countries = unm49._load_countries(self.un_path)
                self.assertIs(getattr(countries['AD'], f'_{flag}'), False)

                self.un_records[0][flag] = 'x'
                self.un_records[1][flag] = ''
                self.write_un_snapshot(self.un_records)
                countries = unm49._load_countries(self.un_path)
                self.assertIs(getattr(countries['AD'], f'_{flag}'), True)
                self.assertIs(getattr(countries['999'], f'_{flag}'), False)

    def test_un_geography_links_regions_and_combined_countries(self) -> None:
        """
        Build a deduplicated hierarchy and resolve links in both directions.
        """
        for record in self.un_records:
            record.update(
                region_code='150',
                region_name='Europe',
                subregion_code='039',
                subregion_name='Southern Europe',
                intermediate_region_code='999',
                intermediate_region_name='Example intermediate region',
            )
        self.write_un_snapshot(self.un_records)
        countries = self._patch_geography()

        planet = unm49.PLANETS['001']
        region = planet.children['150']
        subregion = region.children['039']
        intermediate = subregion.children['999']
        self.assertEqual(planet.name, 'World')
        self.assertEqual(region.name, 'Europe')
        self.assertEqual(subregion.name, 'Southern Europe')
        self.assertEqual(intermediate.name, 'Example intermediate region')
        self.assertIs(region, unm49.REGIONS['150'])
        self.assertIs(subregion, unm49.SUBREGIONS['039'])
        self.assertIs(intermediate, unm49.INTERMEDIATE_REGIONS['999'])
        self.assertIs(region.parent, planet)
        self.assertIs(subregion.parent, region)
        self.assertIs(intermediate.parent, subregion)
        self.assertIs(planet['150'], region)
        self.assertIs(region['039'], subregion)
        self.assertIs(subregion['999'], intermediate)
        self.assertFalse(intermediate.children)
        self.assertIsInstance(intermediate.countries, geography.MetaCountryCollection)
        self.assertIs(intermediate.countries['ad'], countries['AD'])
        self.assertIs(intermediate.countries['020'], countries['AD'])
        self.assertIs(intermediate.countries['999'], countries['999'])
        self.assertIsNone(intermediate.countries.get('TW'))
        andorra = unm49.COUNTRIES['AD']
        self.assertIs(andorra.planet, planet)
        self.assertIs(andorra.region, region)
        self.assertIs(andorra.subregion, subregion)
        self.assertIs(andorra.intermediate_region, intermediate)
        self.assertIs(andorra.parent, intermediate)
        self.assertIs(countries['AD'].planet, planet)
        self.assertIs(countries['AD'].region, region)
        self.assertIs(countries['AD'].subregion, subregion)
        self.assertIs(countries['AD'].intermediate_region, intermediate)
        self.assertIs(countries['AD'].parent, intermediate)

    def test_un_geography_assigns_countries_to_deepest_classified_node(self) -> None:
        """
        Keep direct country assignments separate from geographic children.
        """
        region_only = dict(
            self.un_records[1],
            country_or_area='Example region-only area',
            m49_code='998',
            region_code='150',
            region_name='Europe',
        )
        self.un_records.append(region_only)
        self.write_un_snapshot(self.un_records)
        countries = self._patch_geography()
        world = unm49.PLANETS['001']
        europe = world['150']
        southern_europe = europe['039']
        unclassified = unm49.PLANETS['']

        self.assertEqual(list(world.children), ['150'])
        self.assertEqual(list(europe.children), ['039'])
        self.assertFalse(southern_europe.children)
        self.assertFalse(unclassified.children)
        self.assertEqual(list(world.countries), ['999'])
        self.assertEqual(list(europe.countries), ['998'])
        self.assertEqual(list(southern_europe.countries), ['AD'])
        self.assertEqual(list(unclassified.countries), ['TW'])
        self.assertIs(world.countries['999'], countries['999'])
        self.assertIs(europe.countries['998'], countries['998'])
        self.assertIs(southern_europe.countries['020'], countries['AD'])
        self.assertIs(unclassified.countries['tw'], countries['TW'])
        world_area = unm49.COUNTRIES['999']
        self.assertIs(world_area.planet, world)
        self.assertIsNone(world_area.region)
        self.assertIsNone(world_area.subregion)
        self.assertIsNone(world_area.intermediate_region)
        self.assertIs(world_area.parent, world)
        self.assertIs(unm49.COUNTRIES['998'].parent, europe)
        self.assertIs(unm49.COUNTRIES['AD'].parent, southern_europe)
        self.assertIs(countries['999'].parent, world)
        self.assertIs(countries['998'].parent, europe)
        self.assertIs(countries['AD'].parent, southern_europe)
        self.assertIs(countries['TW'].parent, unclassified)
        self.assertIsNone(countries['999'].region)
        self.assertIsNone(countries['TW'].planet)
        self.assertIsNone(countries['TW'].region)
        self.assertIsNone(countries['TW'].subregion)
        self.assertIsNone(countries['TW'].intermediate_region)

    def test_un_geography_preserves_codes_after_missing_levels(self) -> None:
        """
        Keep named regions reachable when their parent level has no code.
        """
        self.un_records[0].update(region_code='', region_name='')
        self.un_records[1].update(
            region_code='150',
            region_name='Europe',
            intermediate_region_code='998',
            intermediate_region_name='Example intermediate region',
        )
        self.write_un_snapshot(self.un_records)
        countries = self._patch_geography()
        world = unm49.PLANETS['001']
        southern_europe = world['039']
        intermediate = world['150']['998']

        self.assertIs(southern_europe, unm49.SUBREGIONS['039'])
        self.assertIs(southern_europe.parent, world)
        self.assertIs(southern_europe.countries['AD'], countries['AD'])
        self.assertIs(intermediate, unm49.INTERMEDIATE_REGIONS['998'])
        self.assertIs(intermediate.parent, world['150'])
        self.assertIs(intermediate.countries['999'], countries['999'])

    def test_iana_regions_link_to_iso_countries_and_un_geography(self) -> None:
        """
        Resolve exact alpha-2 and geographic codes in both directions.
        """
        self.un_records[0].update(
            region_code='019',
            region_name='Americas',
            subregion_code='021',
            subregion_name='Northern America',
            intermediate_region_code='998',
            intermediate_region_name='Example intermediate region',
        )
        self.write_un_snapshot(self.un_records)
        self._patch_geography()
        iso_records = iso3166_1.load_countries(self.iso_path)
        self.enterContext(
            patch.dict(iso3166_1.COUNTRIES.__dict__, _countries=iso_records)
        )
        region_codes = (
            'AD',
            'TW',
            'AN',
            'QM..QZ',
            '001',
            '019',
            '021',
            '998',
            '003',
            '020',
            '999',
        )
        registry = iana.RegistryCollection(
            lambda: {
                'region': {code: {'Description': [code]} for code in region_codes},
            },
            region.RegionSubtag,
        )
        self.enterContext(patch.object(region, 'REGIONS', registry))

        taiwan = iso_records['TW']
        self.assertIs(taiwan.iana_region, registry['tw'])
        self.assertIs(registry['tw'].iso_country, taiwan)
        self.assertIsNone(registry['tw'].unm49_geography)
        self.assertIs(iso_records['AD'].iana_region, registry['AD'])
        self.assertIsNone(registry['AN'].iso_country)
        self.assertIsNone(registry['QM..QZ'].iso_country)
        self.assertIsNone(registry['QM..QZ'].unm49_geography)
        andorra = unm49.COUNTRIES['AD']
        self.assertIs(andorra.iana_region, registry['020'])
        with patch.object(region, 'REGIONS', dict(AD=registry['AD'])):
            self.assertIsNone(andorra.iana_region)
        self.assertIs(registry['ad'].unm49_country, andorra)
        self.assertIs(registry['ad'].reference, iso_records['AD'])
        self.assertIs(registry['020'].reference, andorra)
        self.assertIs(registry['AN'].reference, iso3166_1.RESERVED_CODES['AN'])
        self.assertIs(registry['020'].unm49_country, andorra)
        area = unm49.COUNTRIES['999']
        self.assertIs(area.iana_region, registry['999'])
        self.assertIs(registry['999'].unm49_country, area)
        self.assertIsNone(registry['TW'].unm49_country)
        self.assertIsNone(registry['QM..QZ'].unm49_country)
        self.assertIsNone(registry['021'].unm49_country)
        self.assertIsNone(registry['003'].unm49_country)

        for node in (
            unm49.PLANETS['001'],
            unm49.REGIONS['019'],
            unm49.SUBREGIONS['021'],
            unm49.INTERMEDIATE_REGIONS['998'],
        ):
            with self.subTest(code=node.code):
                iana_region = registry[node.code]
                self.assertIs(node.iana_region, iana_region)
                self.assertIs(iana_region.unm49_geography, node)
                self.assertIsNone(iana_region.iso_country)

        self.assertIsNone(unm49.PLANETS[''].iana_region)
        self.assertIs(registry['003'].unm49_geography, unm49.GROUPINGS['003'])
        self.assertIs(registry['003'].reference, unm49.GROUPINGS['003'])
        self.assertIs(registry['021'].reference, unm49.SUBREGIONS['021'])
        self.assertIs(unm49.GROUPINGS['003'].iana_region, registry['003'])
        self.assertIsNone(registry['020'].unm49_geography)

    def test_north_america_groups_three_regions_without_changing_parents(self) -> None:
        """
        Include all three member regions and exclude the South America branch.
        """
        for code, name, country_code, is_northern in (
            ('021', 'Northern America', '124', True),
            ('013', 'Central America', '484', False),
            ('029', 'Caribbean', '192', False),
            ('005', 'South America', '076', False),
        ):
            if is_northern:
                subregion_code = code
                subregion_name = name
                intermediate_code = ''
                intermediate_name = ''
            else:
                subregion_code = '419'
                subregion_name = 'Latin America and the Caribbean'
                intermediate_code = code
                intermediate_name = name
            self.un_records.append(
                dict(
                    self.un_records[1],
                    m49_code=country_code,
                    region_code='019',
                    region_name='Americas',
                    subregion_code=subregion_code,
                    subregion_name=subregion_name,
                    intermediate_region_code=intermediate_code,
                    intermediate_region_name=intermediate_name,
                ),
            )
        self.write_un_snapshot(self.un_records)
        countries = self._patch_geography()
        americas = unm49.REGIONS['019']
        north_america = unm49.GROUPINGS['003']

        self.assertEqual(north_america.name, 'North America')
        self.assertEqual(list(north_america.children), ['021', '013', '029'])
        self.assertIs(north_america['021'], americas['021'])
        self.assertIs(north_america['013'], americas['419']['013'])
        self.assertIs(north_america['029'], americas['419']['029'])
        self.assertIs(north_america['021'].parent, americas)
        self.assertIs(north_america['013'].parent, americas['419'])
        self.assertNotIn('003', americas.children)
        self.assertEqual(set(north_america.countries), {'124', '484', '192'})
        self.assertIs(north_america.countries['484'], countries['484'])
        self.assertNotIn('076', north_america.countries)

    def _patch_geography(self) -> geography.MetaCountryCollection:
        un_countries = unm49.UNM49CountryCollection(
            lambda: unm49._load_countries(self.un_path)
        )
        countries = geography.MetaCountryCollection(
            lambda: geography._combine_countries(
                iso3166_1.load_countries(self.iso_path),
                un_countries,
            ),
        )
        self.enterContext(patch.object(unm49, 'COUNTRIES', un_countries))
        self.enterContext(patch.object(geography, 'COUNTRIES', countries))
        unm49._geography.cache_clear()
        self.addCleanup(unm49._geography.cache_clear)
        for collection in (
            unm49.PLANETS,
            unm49.REGIONS,
            unm49.SUBREGIONS,
            unm49.INTERMEDIATE_REGIONS,
        ):
            self.enterContext(patch.dict(collection.__dict__))
            collection.__dict__.pop('_countries', None)
        return countries

    def test_duplicate_country_keys_are_rejected(self) -> None:
        """
        Prevent duplicate codes from silently replacing snapshot entries.
        """
        self.write_snapshot(self.iso_path, self.iso_records * 2)
        self.write_un_snapshot(self.un_records * 2)

        with self.assertRaisesRegex(ValueError, 'duplicate ISO 3166-1'):
            iso3166_1.load_countries(self.iso_path)
        with self.assertRaisesRegex(ValueError, 'duplicate UN M49'):
            unm49._load_countries(self.un_path)
