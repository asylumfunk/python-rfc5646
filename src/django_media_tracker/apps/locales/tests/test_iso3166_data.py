"""
Test loading locally synced ISO 3166 subdivisions and former countries.
"""

from pathlib import Path
from string import ascii_uppercase
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from django_media_tracker.apps.locales import geography
from django_media_tracker.apps.locales.geography import iso3166_1
from django_media_tracker.apps.locales.geography import iso3166_2
from django_media_tracker.apps.locales.geography import iso3166_3
from django_media_tracker.apps.locales.geography.common import CountryCollection
from django_media_tracker.apps.locales.subtag import iana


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
        subdivisions = CountryCollection(
            lambda: iso3166_2._load_subdivisions(self.path)
        )
        self.path.write_text(
            '{"3166-2":['
            '{"code":"AZ-EX","name":"Example","type":"District","parent":"AZ-BAB"},'
            '{"code":"AZ-BAB","name":"Babək","type":"Rayon","parent":"AZ-NX"},'
            '{"code":"AZ-NX","name":"Naxçıvan","type":"Autonomous republic"}'
            ']}',
            encoding='utf-8',
        )

        self.assertEqual(len(subdivisions), 3)
        self.assertEqual(subdivisions['az-bab'].name, 'Babək')
        self.assertEqual(subdivisions['az-bab']._type, 'Rayon')
        self.assertEqual(subdivisions['az-bab']._parent_code, 'AZ')
        self.assertEqual(subdivisions['az-bab']._alpha2, 'BAB')
        self.assertEqual(subdivisions['az-bab'].code, 'AZ-BAB')
        self.assertEqual(subdivisions['az-nx']._parent_code, 'AZ')
        self.assertIs(subdivisions['az-bab'].parent, subdivisions['az-nx'])
        children = subdivisions['az-nx'].children
        self.assertEqual(list(children), ['BAB'])
        self.assertIs(children['bab'], subdivisions['az-bab'])
        self.assertIs(children['az-bab'], subdivisions['az-bab'])
        self.assertIsNone(children.get('EX'))
        self.assertIs(children['BAB'].children['EX'], subdivisions['AZ-EX'])
        self.assertFalse(subdivisions['AZ-EX'].children)

    def test_country_and_subdivision_relationships(self) -> None:
        """
        Resolve the same records in both directions using their code prefix.
        """
        iso_azerbaijan = iso3166_1.ISO3166Country(
            'AZ', 'AZE', '031', 'AZERBAIJAN', 'Azerbaijan'
        )
        countries = CountryCollection(
            lambda: geography._combine_countries(
                {
                    'AZ': iso_azerbaijan,
                },
                {},
            ),
        )
        azerbaijan = countries['az']
        nakhchivan = iso3166_2.ISO3166Subdivision('NX', 'Naxçıvan', 'Region', 'AZ')
        subdivisions = {
            'AZ-NX': nakhchivan,
            'AZ-BAB': iso3166_2.ISO3166Subdivision(
                'BAB', 'Babək', 'Rayon', 'AZ', _subdivision_parent=nakhchivan
            ),
            'AD-02': iso3166_2.ISO3166Subdivision('02', 'Canillo', 'Parish', 'AD'),
        }
        with (
            patch.object(geography, 'COUNTRIES', countries),
            patch.object(iso3166_2, 'SUBDIVISIONS', subdivisions),
        ):
            self.assertIs(subdivisions['AZ-BAB'].parent, nakhchivan)
            self.assertIs(nakhchivan.parent, azerbaijan)
            self.assertIsNone(subdivisions['AD-02'].parent)
            children = azerbaijan.children
            self.assertEqual(
                set(children),
                {
                    'NX',
                },
            )
            self.assertIs(children['nx'], subdivisions['AZ-NX'])
            self.assertIsNone(children.get('BAB'))
            self.assertIs(children['az-nx'], subdivisions['AZ-NX'])
            self.assertIsNone(children.get('AZ-BAB'))
            self.assertIsNone(children.get('AD-02'))
            self.assertEqual(children['NX']._parent_code, 'AZ')
            self.assertIs(azerbaijan['nx'], subdivisions['AZ-NX'])
            with self.assertRaises(KeyError):
                azerbaijan['az-bab']
            with self.assertRaises(KeyError):
                azerbaijan['AD-02']

    def test_invalid_subdivision_hierarchy_raises(self) -> None:
        """
        Reject a missing parent or a cycle in a published hierarchy.
        """
        for parent, message in (
            ('AZ-NX', 'Unknown ISO 3166-2 parent'),
            ('AZ-BAB', 'cycle'),
        ):
            with self.subTest(parent=parent):
                self.path.write_text(
                    '{"3166-2":[{"code":"AZ-BAB","name":"Babək","type":"Rayon",'
                    f'"parent":"{parent}"}}]}}',
                    encoding='utf-8',
                )
                with self.assertRaisesRegex(ValueError, message):
                    iso3166_2._load_subdivisions(self.path)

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
        countries = CountryCollection(lambda: iso3166_3._load_countries(self.path))

        self.assertEqual(set(countries), {'CSHH', 'CSXX'})
        self.assertEqual(countries['cshh'].code, 'CSHH')
        self.assertEqual(countries['csxx'].name, 'Serbia and Montenegro')
        self.assertEqual(countries['cshh']._numeric, '200')
        self.assertEqual(countries['cshh']._withdrawal_date, '1993')
        self.assertIsNone(countries['cshh']._comment)
        self.assertIsNone(countries['csxx']._numeric)
        self.assertEqual(countries['csxx']._comment, 'Former state union')

    def test_current_country_lookup_resolves_unambiguous_historical_codes(self) -> None:
        """
        Follow preferred values and former codes while preserving current keys.
        """
        self.path.write_text(
            '{"3166-3":['
            '{"alpha_2":"BU","alpha_3":"BUR","alpha_4":"BUMM",'
            '"name":"Burma","withdrawal_date":"1989","numeric":"104"},'
            '{"alpha_2":"AI","alpha_3":"AFI","alpha_4":"AIDJ",'
            '"name":"French Afars and Issas","withdrawal_date":"1977"},'
            '{"alpha_2":"CS","alpha_3":"CSK","alpha_4":"CSHH",'
            '"name":"Czechoslovakia","withdrawal_date":"1993","numeric":"200"},'
            '{"alpha_2":"YU","alpha_3":"YUG","alpha_4":"YUCS",'
            '"name":"Yugoslavia","withdrawal_date":"2003","numeric":"891"}'
            ']}',
            encoding='utf-8',
        )
        former = iso3166_3._load_countries(self.path)
        current = {
            'MM': iso3166_1.ISO3166Country('MM', 'MMR', '104', 'MYANMAR', 'Myanmar'),
            'AI': iso3166_1.ISO3166Country('AI', 'AIA', '660', 'ANGUILLA', 'Anguilla'),
            'DJ': iso3166_1.ISO3166Country('DJ', 'DJI', '262', 'DJIBOUTI', 'Djibouti'),
            'GB': iso3166_1.ISO3166Country(
                'GB', 'GBR', '826', 'UNITED KINGDOM', 'United Kingdom'
            ),
        }
        countries = iso3166_1.ISO3166CountryCollection(
            lambda: current, alpha3_code=lambda country: country._alpha3_code
        )
        historic_region = iana.RegionSubtag(
            code='BU', descriptions=('Burma',), added=None, preferred_value='MM'
        )
        alias = iana.RegionSubtag(
            code='ZZ', descriptions=('Test alias',), added=None, preferred_value='BU'
        )
        with (
            patch.object(iso3166_3, 'COUNTRIES', former),
            patch.object(iso3166_1, 'COUNTRIES', countries),
            patch.object(iana, 'REGIONS', dict(BU=historic_region, ZZ=alias)),
        ):
            combined = geography.MetaCountryCollection(
                lambda: geography._combine_countries(countries, {})
            )
            for code in ('bu', 'BUR', 'bumm', '104', 'MMR', 'ZZ'):
                with self.subTest(code=code):
                    self.assertIs(countries[code], current['MM'])
                    self.assertIs(combined[code], combined['MM'])
            self.assertIs(historic_region.iso_country, current['MM'])
            self.assertIs(countries['AI'], current['AI'])
            self.assertIs(countries['AIDJ'], current['DJ'])
            self.assertIs(countries['AFI'], current['DJ'])
            self.assertIs(countries['uk'], current['GB'])
            for code in ('CS', 'CSHH', '200', 'YU', 'YUCS', '891'):
                self.assertIsNone(countries.get(code))
                self.assertIsNone(combined.get(code))
            self.assertEqual(list(countries), list(current))
            self.assertEqual(set(combined), set(current))

    def test_current_country_lookup_recognizes_user_assigned_alpha2_codes(self) -> None:
        """
        Expand every user-assigned alpha-2 code as a separate lookup entry.
        """
        assigned = iso3166_1.ISO3166Country('AD', 'AND', '020', 'ANDORRA', 'Andorra')
        countries = iso3166_1.ISO3166CountryCollection(
            lambda: {
                'AD': assigned,
            },
        )
        expected = {
            'AA',
            *('Q' + letter for letter in ascii_uppercase[12:]),
            *('X' + letter for letter in ascii_uppercase),
            'ZZ',
        }
        self.assertEqual(
            {code for code in iso3166_1.USER_ASSIGNED if len(code) == 2}, expected
        )
        for code in expected:
            with self.subTest(code=code):
                entry = countries[code.lower()]
                self.assertIs(entry, iso3166_1.USER_ASSIGNED[code])
                self.assertEqual(entry.code, code)
                self.assertEqual(entry._status, 'User-assigned')
                self.assertEqual(entry._alpha3_code, '')
                self.assertEqual(entry._numeric_code, '')
        self.assertIs(countries['AD'], assigned)
        self.assertEqual(list(countries), ['AD'])
        self.assertIsNone(countries.get('QM-QZ'))
        self.assertIsNone(countries.get('XA..XZ'))

    def test_user_assigned_alpha3_and_numeric_lookup(self) -> None:
        """
        Resolve each reserved code independently of the other code formats.
        """
        countries = iso3166_1.ISO3166CountryCollection(dict)
        alpha2_prefixes = tuple(
            code for code in iso3166_1.USER_ASSIGNED if len(code) == 2
        )
        alpha3 = {
            prefix + suffix for prefix in alpha2_prefixes for suffix in ascii_uppercase
        }
        numeric = {str(number) for number in range(900, 1000)}
        self.assertEqual(
            {code for code in iso3166_1.USER_ASSIGNED if len(code) == 3},
            alpha3 | numeric,
        )
        for code in alpha3 | numeric:
            with self.subTest(code=code):
                placeholder = countries[code.lower()]
                self.assertIs(placeholder, iso3166_1.USER_ASSIGNED[code])
                self.assertEqual(placeholder.code, code)
                self.assertEqual(placeholder._alpha2_code, '')
                self.assertEqual(
                    placeholder._alpha3_code, code if code.isalpha() else ''
                )
                self.assertEqual(
                    placeholder._numeric_code, code if code.isdecimal() else ''
                )
                self.assertIsNone(placeholder.iana_region)
        for code in ('900-999', 'QMA-QZZ', '899', '1000', 'QAA', 'ZZ0'):
            self.assertIsNone(countries.get(code))
        self.assertEqual(list(countries), [])

    def test_reserved_codes_distinguish_status_and_shared_numeric_codes(self) -> None:
        """
        Resolve reservations independently of published countries and aliases.
        """
        reservations = iso3166_1.RESERVED_CODES
        self.assertIs(reservations['asc'], reservations['AC'])
        self.assertIs(
            reservations['AC'].status, iso3166_1.ReservationStatus.EXCEPTIONAL
        )
        self.assertIs(
            reservations['bur'].status, iso3166_1.ReservationStatus.TRANSITIONAL
        )
        self.assertIs(
            reservations['AP'].status, iso3166_1.ReservationStatus.INDETERMINATE
        )
        self.assertIs(reservations['680'], reservations['crq'])
        self.assertEqual(
            reservations.lookup_all('891'),
            (
                reservations['CS'],
                reservations['YU'],
            ),
        )
        with self.assertRaises(KeyError):
            reservations['891']
        self.assertEqual(reservations.lookup_all('GF'), ())
        self.assertEqual(reservations.lookup_all('ZZ'), ())
        self.assertEqual(iso3166_1.COUNTRIES['UK'].code, 'GB')
        self.assertEqual(iso3166_1.COUNTRIES['104'].code, 'MM')

    def test_assigned_and_reserved_views_share_one_snapshot(self) -> None:
        """
        Select assigned and reserved entries from the same local file.
        """
        self.path.write_text(
            '{"countries":['
            '{"alpha2_code":"US","alpha3_code":"USA","numeric_code":840,'
            '"short_name":"UNITED STATES",'
            '"short_name_lower_case":"United States",'
            '"independent":"Yes","status":"Officially assigned"},'
            '{"alpha2_code":"GB","alpha3_code":"GBR","numeric_code":826,'
            '"short_name":"UNITED KINGDOM",'
            '"short_name_lower_case":"United Kingdom",'
            '"independent":"No","status":"Officially assigned"},'
            '{"alpha2_code":"AQ","alpha3_code":"ATA","numeric_code":10,'
            '"short_name":"ANTARCTICA",'
            '"short_name_lower_case":"Antarctica",'
            '"independent":"","status":"Officially assigned"},'
            '{"alpha2_code":"GF","alpha3_code":"ASC",'
            '"short_name":"Ascension Island",'
            '"status":"Exceptionally reserved"},'
            '{"alpha2_code":"AN","alpha3_code":"ANT","numeric_code":530,'
            '"short_name":"Netherlands Antilles",'
            '"status":"Transitionally reserved"}]}',
            encoding='utf-8',
        )

        countries = iso3166_1.load_countries(self.path)
        reservations = iso3166_1.ISO3166ReservedCodeCollection(
            lambda: iso3166_1._load_reserved_codes(self.path)
        )

        self.assertEqual(set(countries), {'AQ', 'GB', 'US'})
        self.assertEqual(countries['US']._numeric_code, '840')
        self.assertIs(countries['US']._independent, True)
        self.assertIs(countries['GB']._independent, False)
        self.assertIsNone(countries['AQ']._independent)
        self.assertEqual(set(reservations), {'AC', 'AN'})
        self.assertIs(
            reservations['AC'].status,
            iso3166_1.ReservationStatus.EXCEPTIONAL,
        )
        self.assertEqual(reservations['530'].code, 'AN')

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
            iso3166_2._load_subdivisions(self.path)
        with self.assertRaisesRegex(ValueError, 'duplicate ISO 3166-3'):
            iso3166_3._load_countries(self.path)
