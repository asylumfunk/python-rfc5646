"""
Test loading locally synced ISO 3166 subdivisions and former countries.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from django_media_tracker.apps.locales.data.countries import CountryCollection
from django_media_tracker.apps.locales.data.countries import iso3166_1
from django_media_tracker.apps.locales.data.countries import iso3166_2
from django_media_tracker.apps.locales.data.countries import iso3166_3
from django_media_tracker.apps.locales.data.countries import meta


class ISO3166DataTests(TestCase):
    """
    Exercise published JSON fields and code lookup with local fixtures.
    """

    def setUp(self) -> None:
        """
        Create a temporary path for a saved reference file.
        """
        self.path = Path(self.enterContext(TemporaryDirectory())) / 'snapshot.json'

    def test_subdivision_lookup(self) -> None:
        """
        Index subdivisions by full code and resolve their parent codes.
        """
        subdivisions = CountryCollection(lambda: iso3166_2.load_subdivisions(self.path))
        self.path.write_text(
            '{"3166-2":['
            '{"code":"AZ-NX","name":"Naxçıvan","type":"Autonomous republic"},'
            '{"code":"AZ-BAB","name":"Babək","type":"Rayon","parent":"AZ-NX"}'
            ']}',
            encoding='utf-8',
        )

        self.assertEqual(len(subdivisions), 2)
        self.assertEqual(subdivisions['az-bab'].name, 'Babək')
        self.assertEqual(subdivisions['az-bab'].type, 'Rayon')
        self.assertEqual(subdivisions['az-bab'].parent_code, 'AZ-NX')
        self.assertEqual(subdivisions['az-nx'].parent_code, 'AZ')

    def test_country_and_subdivision_relationships(self) -> None:
        """
        Resolve the same records in both directions using their code prefix.
        """
        iso_azerbaijan = iso3166_1.ISO3166Country(
            'AZ', 'AZE', '031', 'AZERBAIJAN', 'Azerbaijan'
        )
        countries = CountryCollection(
            lambda: meta.combine_countries(
                {
                    'AZ': iso_azerbaijan,
                },
                {},
            ),
        )
        azerbaijan = countries['az']
        subdivisions = {
            'AZ-NX': iso3166_2.ISO3166Subdivision('AZ-NX', 'Naxçıvan', 'Region'),
            'AZ-BAB': iso3166_2.ISO3166Subdivision('AZ-BAB', 'Babək', 'Rayon', 'AZ-NX'),
            'AD-02': iso3166_2.ISO3166Subdivision('AD-02', 'Canillo', 'Parish'),
        }
        with (
            patch.object(meta, 'COUNTRIES', countries),
            patch.object(iso3166_2, 'SUBDIVISIONS', subdivisions),
        ):
            self.assertIs(subdivisions['AZ-BAB'].parent, azerbaijan)
            self.assertIsNone(subdivisions['AD-02'].parent)
            children = azerbaijan.children
            self.assertEqual(
                set(children),
                {
                    'NX',
                    'BAB',
                },
            )
            self.assertIs(children['nx'], subdivisions['AZ-NX'])
            self.assertIs(children.get('BAB'), subdivisions['AZ-BAB'])
            self.assertIs(children['az-nx'], subdivisions['AZ-NX'])
            self.assertIs(children.get('AZ-BAB'), subdivisions['AZ-BAB'])
            self.assertIsNone(children.get('AD-02'))
            self.assertEqual(children['NX'].parent_code, 'AZ')
            self.assertIs(azerbaijan['nx'], subdivisions['AZ-NX'])
            self.assertIs(azerbaijan['az-bab'], subdivisions['AZ-BAB'])
            with self.assertRaises(KeyError):
                azerbaijan['AD-02']

    def test_former_country_lookup(self) -> None:
        """
        Preserve entries that share a former alpha-2 code.
        """
        self.path.write_text(
            '{"3166-3":['
            '{"alpha_2":"CS","alpha_3":"CSK","alpha_4":"CSHH",'
            '"name":"Czechoslovakia","withdrawal_date":"1993","numeric":"200"},'
            '{"alpha_2":"CS","alpha_3":"SCG","alpha_4":"CSXX",'
            '"name":"Serbia and Montenegro","withdrawal_date":"2006-09-26",'
            '"comment":"Former state union"}'
            ']}',
            encoding='utf-8',
        )
        countries = CountryCollection(lambda: iso3166_3.load_countries(self.path))

        self.assertEqual(set(countries), {'CSHH', 'CSXX'})
        self.assertEqual(countries['cshh'].numeric, '200')
        self.assertEqual(countries['cshh'].withdrawal_date, '1993')
        self.assertIsNone(countries['cshh'].comment)
        self.assertIsNone(countries['csxx'].numeric)
        self.assertEqual(countries['csxx'].comment, 'Former state union')

    def test_duplicate_keys_raise(self) -> None:
        """
        Reject repeated codes instead of silently replacing records.
        """
        subdivision = '{"code":"AD-02","name":"Canillo","type":"Parish"}'
        country = (
            '{"alpha_2":"AI","alpha_3":"AFI","alpha_4":"AIDJ",'
            '"name":"French Afars and Issas","withdrawal_date":"1977"}'
        )
        self.path.write_text(
            f'{{"3166-2":[{subdivision},{subdivision}],'
            f'"3166-3":[{country},{country}]}}',
            encoding='utf-8',
        )

        with self.assertRaisesRegex(ValueError, 'duplicate ISO 3166-2'):
            iso3166_2.load_subdivisions(self.path)
        with self.assertRaisesRegex(ValueError, 'duplicate ISO 3166-3'):
            iso3166_3.load_countries(self.path)
