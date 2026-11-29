"""
Test country lookups from local snapshots and the combined view.
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from unittest.mock import patch

from django_media_tracker.apps.locales.data.countries import CountryCollection
from django_media_tracker.apps.locales.data.countries import iso3166_1
from django_media_tracker.apps.locales.data.countries import meta
from django_media_tracker.apps.locales.data.countries import unm49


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
        self.un_path = root / 'un.json'
        self.iso_records = [
            {
                'alpha2_code': 'AD',
                'alpha3_code': 'AND',
                'numeric_code': '020',
                'short_name': 'ANDORRA',
                'short_name_lower_case': 'Andorra',
                'short_name_fr': 'ANDORRE',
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
        self.write_snapshot(self.un_path, self.un_records)

    def write_snapshot(self, path: Path, records: list[dict[str, str]]) -> None:
        """
        Save country records in the sync command's JSON format.
        """
        path.write_text(json.dumps({'countries': records}), encoding='utf-8')

    def test_collection_loads_once_and_indexes_case_insensitively(self) -> None:
        """
        Support lazy, case-insensitive lookup and one iteration per record.
        """
        load = Mock(side_effect=lambda: iso3166_1.load_countries(self.iso_path))
        countries = CountryCollection(load)
        load.assert_not_called()

        self.assertEqual(countries['ad'].numeric_code, '020')
        self.assertEqual(countries['AD'].short_name_fr, 'ANDORRE')
        self.assertEqual(list(countries), ['AD', 'TW'])
        self.assertEqual(len(countries.values()), 2)
        self.assertIsNone(countries.get('XX'))
        load.assert_called_once_with()

    def test_meta_collection_accepts_numeric_codes(self) -> None:
        """
        Resolve padded numeric codes to the same records as alpha-2 codes.
        """
        countries = meta.MetaCountryCollection(
            lambda: meta.combine_countries(
                iso3166_1.load_countries(self.iso_path),
                unm49.load_countries(self.un_path),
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

    def test_composite_proxies_both_sources_and_retains_unmatched_entries(self) -> None:
        """
        Expose both source records and retain UN areas without ISO codes.
        """
        iso_countries = iso3166_1.load_countries(self.iso_path)
        un_countries = unm49.load_countries(self.un_path)
        countries = meta.combine_countries(iso_countries, un_countries)
        andorra = countries['AD']

        self.assertEqual(set(countries), {'999', 'AD', 'TW'})
        self.assertEqual(andorra.name, 'Andorra')
        self.assertIs(andorra.iso3166_1, iso_countries['AD'])
        self.assertIs(andorra.unm49, un_countries['AD'])
        self.assertEqual(andorra.alpha3_code, 'AND')
        self.assertEqual(andorra.region_name, 'Europe')
        self.assertEqual(andorra.m49_code, '020')
        self.assertIsNone(countries['TW'].region_name)
        self.assertIsNone(countries['999'].short_name)
        self.assertEqual(countries['999'].name, 'Example area')
        with self.assertRaises(AttributeError):
            getattr(andorra, 'unrecognized_field')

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
        self.write_snapshot(self.un_path, self.un_records)
        un_countries = unm49.load_countries(self.un_path)
        countries = meta.MetaCountryCollection(
            lambda: meta.combine_countries(
                iso3166_1.load_countries(self.iso_path),
                un_countries,
            ),
        )
        self.enterContext(patch.object(unm49, 'COUNTRIES', un_countries))
        self.enterContext(patch.object(meta, 'COUNTRIES', countries))
        for collection in (
            unm49.PLANETS,
            unm49.REGIONS,
            unm49.SUBREGIONS,
            unm49.INTERMEDIATE_REGIONS,
        ):
            self.enterContext(patch.dict(collection.__dict__))
            collection.__dict__.pop('_countries', None)
            self.assertEqual(len(collection), 1)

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
        self.assertIs(intermediate['ad'], countries['AD'])
        self.assertIs(intermediate['020'], countries['AD'])
        self.assertIs(intermediate['999'], countries['999'])
        with self.assertRaises(KeyError):
            intermediate['TW']
        children = intermediate.children
        self.assertIsInstance(children, meta.MetaCountryCollection)
        self.assertIs(children['ad'], countries['AD'])
        self.assertIs(children['020'], countries['AD'])
        self.assertIs(children['999'], countries['999'])
        self.assertIsNone(children.get('TW'))

    def test_duplicate_country_keys_are_rejected(self) -> None:
        """
        Prevent duplicate codes from silently replacing snapshot entries.
        """
        self.write_snapshot(self.iso_path, self.iso_records * 2)
        self.write_snapshot(self.un_path, self.un_records * 2)

        with self.assertRaisesRegex(ValueError, 'duplicate ISO 3166-1'):
            iso3166_1.load_countries(self.iso_path)
        with self.assertRaisesRegex(ValueError, 'duplicate UN M49'):
            unm49.load_countries(self.un_path)
