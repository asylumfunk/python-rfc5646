"""
Test region subtag lookup and validation against geographic records.
"""

import re
from collections import Counter
from collections.abc import Iterator
from datetime import date
from itertools import chain
from itertools import product
from pathlib import Path
from string import ascii_uppercase
from subprocess import run
from sys import executable
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest import TestCase
from unittest.mock import patch

from rfc5646.geography import iso3166_1
from rfc5646.geography import iso3166_3
from rfc5646.geography import unm49
from rfc5646.subtag import iana
from rfc5646.subtag import region


def _region_codes() -> Iterator[str]:
    """
    Generate every syntactically possible region in conventional case.
    """
    letters = (''.join(pair) for pair in product(ascii_uppercase, repeat=2))
    numbers = (str(number).zfill(3) for number in range(1000))
    return chain(letters, numbers)


class RegionSubtagTests(TestCase):
    """
    Exercise region imports, private-use ranges and geographic resolution.
    """

    def test_region_imports_without_iana_or_geography(self) -> None:
        """
        Import the region module first in a fresh interpreter.
        """
        run(
            [
                executable,
                '-B',
                '-c',
                'import sys\n'
                'from rfc5646.subtag import region\n'
                'assert "rfc5646.subtag.iana" not in sys.modules\n'
                'assert "rfc5646.geography" not in sys.modules\n'
                'assert region.RegionSubtag("us", (), None).is_well_formed\n'
                'assert "_entries" not in vars(region.REGIONS)\n'
                'record = region.REGIONS["us"]\n'
                'assert record.reference.code == "US"\n'
                'assert region.REGIONS["US"] is record\n'
                'assert "rfc5646.subtag.iana" not in sys.modules\n'
                'from rfc5646.subtag import iana\n'
                'assert isinstance(record, region.RegionSubtag)\n'
                'assert iana.IanaSubtagRegistry().regions["uS"] is record\n',
            ],
            check=True,
        )

    def test_default_registries_share_regions(self) -> None:
        """
        Expose the same lazy mapping through both modules and new registries.
        """
        self.assertIs(iana.REGIONS, region.REGIONS)
        first = iana.IanaSubtagRegistry()
        second = iana.IanaSubtagRegistry()
        self.assertIs(first.regions, region.REGIONS)
        self.assertIs(second.regions, first.regions)

    def test_malformed_region_skips_registry_loading(self) -> None:
        """
        Inspect malformed input without building the shared region index.
        """
        run(
            [
                executable,
                '-B',
                '-c',
                'from rfc5646.subtag import iana\n'
                'tag = iana.LanguageTag(language="en", region="USA")\n'
                'assert tag.region.code == "USA"\n'
                'assert not tag.region.is_valid\n'
                'assert "_entries" not in vars(iana.REGIONS)\n'
                'assert iana.LanguageTag("en-us").region is iana.REGIONS["US"]\n',
            ],
            check=True,
        )

    def test_region_syntax(self) -> None:
        """
        Accept two lowercase ASCII letters or three ASCII digits.
        """
        for code in (
            'us',
            '001',
            '419',
            '000',
        ):
            self.assertIsNotNone(re.fullmatch(region.REGION_SYNTAX, code))
        for code in (
            '',
            'a',
            'abc',
            'a1',
            '12',
            '1234',
            'éu',
            '１２３',
        ):
            self.assertIsNone(re.fullmatch(region.REGION_SYNTAX, code))

    def test_all_region_codes_against_bundled_snapshot(self) -> None:
        """
        Check every legal code against the expanded raw IANA records.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['region']
        self.assertEqual(set(region.REGIONS), set(records))
        for code in _region_codes():
            with self.subTest(code=code):
                candidate = region.RegionSubtag(code.lower(), (), None)
                self.assertTrue(candidate.is_well_formed)
                self.assertEqual(candidate.is_valid, code in records)
                if code not in records:
                    with self.assertRaises(ValueError):
                        str(candidate)
                    continue

                entry = region.REGIONS[code]
                self.assertIs(entry, region.REGIONS[code.lower()])
                self.assertTrue(entry.is_valid)
                self.assertEqual(entry.code, code)
                self.assertEqual(str(candidate), str(entry))
                self.assertEqual(candidate.code, code.lower())

    def test_bundled_preferred_values(self) -> None:
        """
        Follow raw replacements independently and check stable rendering.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['region']
        for code, fields in records.items():
            with self.subTest(code=code):
                entry = region.REGIONS[code]
                self.assertEqual(
                    entry.deprecated, iana.registry_date(fields, 'Deprecated')
                )
                self.assertEqual(
                    entry.preferred_value,
                    iana.registry_value(fields, 'Preferred-Value') or None,
                )
                expected = code
                seen = set()
                while 'Preferred-Value' in records[expected]:
                    self.assertNotIn(expected, seen)
                    seen.add(expected)
                    expected = records[expected]['Preferred-Value'][0].upper()
                self.assertEqual(entry.canonical_code, expected)
                self.assertEqual(str(entry), expected)
                self.assertEqual(str(region.REGIONS[expected]), expected)

    def test_all_alpha_codes_against_iso_records(self) -> None:
        """
        Match exact alpha-2 codes in ISO precedence order without aliases.
        """
        expected = {}
        for collection in (
            iso3166_1.COUNTRIES,
            iso3166_1.USER_ASSIGNED,
            iso3166_1.RESERVED_CODES,
        ):
            for record in collection.values():
                if len(record.code) == 2:
                    expected.setdefault(record.code, record)
        former = iso3166_3.COUNTRIES.values()
        counts = Counter(country._alpha_2 for country in former)
        for country in former:
            if counts[country._alpha_2] == 1:
                expected.setdefault(country._alpha_2, country)

        for pair in product(ascii_uppercase, repeat=2):
            code = ''.join(pair)
            with self.subTest(code=code):
                self._check_reference(code, expected.get(code))

    def test_all_numeric_codes_against_un_records(self) -> None:
        """
        Give UN M49 geographic entries precedence over countries and areas.
        """
        expected = {}
        for collection in (
            unm49.PLANETS,
            unm49.REGIONS,
            unm49.SUBREGIONS,
            unm49.INTERMEDIATE_REGIONS,
            unm49.GROUPINGS,
            unm49.COUNTRIES,
        ):
            for record in collection.values():
                expected.setdefault(record.code, record)

        for number in range(1000):
            code = str(number).zfill(3)
            with self.subTest(code=code):
                self._check_reference(code, expected.get(code))

    def _check_reference(self, code: str, expected: object | None) -> None:
        """
        Check geographic identity independently of registration.

        Args:
            code: Uppercase alpha-2 or three-digit code.
            expected: Exact geographic record or `None` for an unresolved code.
        """
        candidate = region.RegionSubtag(code.lower(), (), None)
        if expected is None:
            self.assertNotIn(code, region.REGIONS)
            with self.assertRaises(ValueError):
                _ = candidate.reference
            return
        self.assertIs(candidate.reference, expected)
        if code in region.REGIONS:
            self.assertIs(region.REGIONS[code].reference, expected)

    def test_preferred_region_code(self) -> None:
        """
        Preserve unchanged spelling and follow replacements case-insensitively.
        """
        self.assertEqual(region.preferred_region_code('uS'), 'uS')
        self.assertEqual(region.preferred_region_code('419'), '419')
        self.assertEqual(region.preferred_region_code('bu'), 'MM')
        entries = {
            'aa': region.RegionSubtag('AA', (), None, preferred_value='Bb'),
            'bb': region.RegionSubtag('BB', (), None, preferred_value='CC'),
        }
        with patch.object(region, 'REGIONS', entries):
            candidate = region.RegionSubtag('aa', (), None)
            self.assertEqual(region.preferred_region_code('AA'), 'CC')
            self.assertEqual(candidate.canonical_code, 'CC')
            self.assertEqual(str(candidate), 'CC')
            entries['cc'] = region.RegionSubtag('CC', (), None, preferred_value='aA')
            with self.assertRaisesRegex(ValueError, 'Preferred-Value cycle'):
                _ = candidate.canonical_code
            with self.assertRaisesRegex(ValueError, 'Preferred-Value cycle'):
                str(candidate)

    def test_expands_private_region_ranges_in_order(self) -> None:
        """
        Index each code from both range spellings under its original spelling.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'regions.txt'
        snapshot = dedent(
            """\
            File-Date: 2026-11-18
            %%
            Type: language
            Subtag: en
            Description: English
            %%
            Type: region
            Subtag: QM..QZ
            Description: Private use
            Added: 2005-10-16
            %%
            Type: region
            Subtag: XY-XZ
            Description: Private use
            Added: 2005-10-16
            """
        )
        path.write_text(snapshot, encoding='utf-8')
        regions = iana.RegistryCollection(
            lambda: iana.read_registry(path, include_ranges=True),
            region.RegionSubtag,
        )
        private_codes = ['Q' + chr(letter) for letter in range(ord('M'), ord('Z') + 1)]
        private_codes.append('XY')
        private_codes.append('XZ')
        self.assertEqual(list(regions), private_codes)
        self.assertEqual(list(regions.values())[0], regions['qm'])
        for code in private_codes:
            entry = regions[code.lower()]
            self.assertEqual(entry.subtag, code)
            self.assertEqual(entry.added, date(2005, 10, 16))
        self.assertNotIn('QM..QZ', regions)
        self.assertNotIn('XY-XZ', regions)
        self.assertNotIn('QM..QZ', iana.read_registry(path)['region'])
        self.assertEqual(
            iana.registry_value(iana.read_registry(path)['region']['QM'], 'Subtag'),
            'QM',
        )

    def test_bundled_region_links_preserve_exact_codes(self) -> None:
        """
        Resolve the bundled registry including private and former alpha-2 codes.
        """
        regions = iana.IanaSubtagRegistry().regions
        private_codes = [
            'AA',
            'ZZ',
        ]
        private_codes.extend(f'Q{letter}' for letter in ascii_uppercase[12:])
        private_codes.extend(f'X{letter}' for letter in ascii_uppercase)
        for code in private_codes:
            with self.subTest(code=code):
                self.assertEqual(regions[code.lower()].reference.code, code)
        self.assertEqual(regions['EU'].reference.code, 'EU')
        self.assertEqual(regions['DD'].reference.code, 'DDDE')
        self.assertEqual(regions['YD'].reference.code, 'YDYE')

    def test_malformed_regions_have_no_geographic_matches(self) -> None:
        """
        Reject malformed codes before case conversion can turn ſS into SS.
        """
        for code in (
            'ſS',
            'KR',
            '００１',
            '０２０',
            'USA',
            '20',
            'A1',
            '',
        ):
            with self.subTest(code=code):
                record = region.RegionSubtag(code, (), None)
                self.assertFalse(record.is_well_formed)
                self.assertIsNone(record.iso_country)
                self.assertIsNone(record.unm49_country)
                self.assertIsNone(record.unm49_geography)
                with self.assertRaises(ValueError):
                    _ = record.reference

    def test_geographic_lookup_is_independent_of_registration(self) -> None:
        """
        Resolve Andorra's numeric code even though IANA registers only AD.
        """
        record = region.RegionSubtag('020', (), None)
        self.assertTrue(record.is_well_formed)
        self.assertFalse(record.is_valid)
        self.assertIsNone(record.iso_country)
        self.assertIsNone(record.unm49_geography)
        self.assertIs(record.reference, region.REGIONS['AD'].unm49_country)
        self.assertEqual(record.reference.code, '020')

    def test_historical_reference_preserves_the_original_code(self) -> None:
        """
        Keep Burma's reserved code while the ISO country lookup follows Myanmar.
        """
        record = region.RegionSubtag('bU', (), None)
        self.assertEqual(record.reference.code, 'BU')
        self.assertEqual(record.iso_country.code, 'MM')

    def test_rejects_an_unresolved_region(self) -> None:
        """
        Identify a missing region and its source when the collection loads.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'regions.txt'
        path.write_text(
            'File-Date: 2026-11-18\n%%\n'
            'Type: language\nSubtag: en\nDescription: English\n%%\n'
            'Type: region\nSubtag: 000\nDescription: Missing region\n',
            encoding='utf-8',
        )
        self.enterContext(patch.object(region, 'BUNDLED_REGISTRY_PATH', path))
        regions = iana.RegistryCollection(
            lambda: iana.read_registry(path),
            region.RegionSubtag,
            validate=region._validate_region,
        )
        with self.assertRaisesRegex(ValueError, r'regions\.txt.*000'):
            len(regions)

    def test_valid_region_rendering(self) -> None:
        """
        Check direct construction against the registry in any letter case.
        """
        examples = {
            'uS': 'US',
            '001': '001',
            '419': '419',
            'qM': 'QM',
            'bu': 'MM',
        }
        for code, expected in examples.items():
            with self.subTest(code=code):
                record = region.RegionSubtag(code, (), None)
                self.assertTrue(record.is_well_formed)
                self.assertTrue(record.is_valid)
                self.assertEqual(record.canonical_code, expected)
                self.assertEqual(str(record), expected)
                self.assertEqual(record.code, code)

    def test_invalid_region_inputs_remain_inspectable(self) -> None:
        """
        Distinguish unknown registrations from malformed component values.
        """
        examples = {
            'aB': True,
            '199': True,
            '': False,
            'USA': False,
            '1a': False,
            'US-x-test': False,
            'KR': False,
            '００１': False,
        }
        for code, is_well_formed in examples.items():
            with self.subTest(code=code):
                tag = iana.LanguageTag(language='en', region=code)
                record = tag.region
                self.assertIsInstance(record, region.RegionSubtag)
                self.assertIs(tag.region, record)
                self.assertEqual(record.code, code)
                self.assertEqual(record.is_well_formed, is_well_formed)
                self.assertFalse(record.is_valid)
                self.assertFalse(tag.is_valid)
                with self.assertRaises(ValueError):
                    str(record)
                with self.assertRaises(ValueError):
                    str(tag)

    def test_original_spelling_in_unregistered_tags(self) -> None:
        """
        Preserve case and Unicode lookalikes when extracting candidate codes.
        """
        for code in (
            'aB',
            '199',
            'KR',
        ):
            tag = iana.LanguageTag('en-' + code)
            self.assertEqual(tag.region.code, code)
            self.assertFalse(tag.region.is_valid)
            self.assertFalse(tag.is_valid)

    def test_region_across_tag_constructors(self) -> None:
        """
        Check registration, original identity and both rendering modes for every code.
        """
        for code in _region_codes():
            spelling = code.capitalize()
            entry = region.REGIONS.get(code)
            parsed = iana.LanguageTag('EN-' + spelling)
            structured = iana.LanguageTag(language='EN', region=spelling)
            for form, tag in (
                ('parsed', parsed),
                ('structured', structured),
            ):
                with self.subTest(code=code, form=form):
                    original = tag.region
                    self.assertTrue(original.is_well_formed)
                    self.assertEqual(tag.is_valid, entry is not None)
                    if entry is None:
                        self.assertEqual(original.code, spelling)
                        self.assertFalse(original.is_valid)
                        with self.assertRaises(ValueError):
                            str(tag)
                    else:
                        self.assertIs(original, entry)
                        canonical = 'en-' + entry.canonical_code
                        self.assertEqual(str(tag), canonical)
                        self.assertEqual(str(iana.LanguageTag(canonical)), canonical)

                    tag.canonicalize = False
                    if entry is None:
                        with self.assertRaises(ValueError):
                            str(tag)
                    else:
                        self.assertEqual(str(tag), 'en-' + code)
                    self.assertIs(tag.region, original)

    def test_tag_region_retains_original_record(self) -> None:
        """
        Keep a read-only registry record through both rendering modes.
        """
        for tag in (
            iana.LanguageTag('en-bU'),
            iana.LanguageTag(language='en', region='Bu'),
        ):
            self.assertIs(tag.region, region.REGIONS['BU'])
            self.assertEqual(str(tag), 'en-MM')
            self.assertEqual(str(tag.region), 'MM')
            self.assertEqual(tag.region.reference.code, 'BU')
            self.assertFalse(hasattr(tag.region, 'region'))
            tag.canonicalize = False
            self.assertEqual(str(tag), 'en-BU')
            self.assertEqual(tag.region.code, 'BU')
            with self.assertRaises(AttributeError):
                tag.region = None

    def test_components_exclude_region(self) -> None:
        """
        Expose only the explicit language and script through components.
        """
        tag = iana.LanguageTag('EN-latn-001')
        self.assertIs(tag.region, region.REGIONS['001'])
        self.assertEqual(tag.components, iana.TagComponents('en', 'Latn'))
        self.assertFalse(hasattr(tag.components, 'region'))
        self.assertEqual(
            iana.LanguageTag('x-us').components, iana.TagComponents(None, None)
        )

    def test_region_respects_component_boundaries(self) -> None:
        """
        Only a complete tag or an explicit region argument can supply US.
        """
        self.assertIs(iana.LanguageTag('en-US').region, region.REGIONS['US'])
        variants = [
            'US',
        ]
        for field, tag in (
            ('language', iana.LanguageTag(language='en-US')),
            ('extlang', iana.LanguageTag(language='en', extlang='US')),
            ('script', iana.LanguageTag(language='en', script='US')),
            ('variants', iana.LanguageTag(language='en', variants=variants)),
            ('grandfathered', iana.LanguageTag(grandfathered='en-US')),
        ):
            with self.subTest(field=field):
                self.assertFalse(tag.is_valid)
                self.assertIsNone(tag.region)

    def test_explicit_region_survives_invalid_components(self) -> None:
        """
        Preserve an explicit region even when another component is malformed.
        """
        tag = iana.LanguageTag(language='en-US', region='cA')
        self.assertFalse(tag.is_valid)
        self.assertIs(tag.region, region.REGIONS['CA'])

    def test_absent_region(self) -> None:
        """
        Ignore region-like codes outside the core of a regular tag.
        """
        for tag in (
            iana.LanguageTag('en'),
            iana.LanguageTag(language='en'),
            iana.LanguageTag('x-us'),
            iana.LanguageTag('en-u-ca-gregory'),
            iana.LanguageTag('en-t-de-DE'),
            iana.LanguageTag('sgn-BE-FR'),
            iana.LanguageTag(grandfathered='en-GB-oed'),
        ):
            self.assertIsNone(tag.region)

    def test_whole_tag_replacements(self) -> None:
        """
        Use the replacement's region for rendering only.
        """
        tag = iana.LanguageTag('en-GB-oed')
        self.assertEqual(str(tag), 'en-GB-oxendict')
        self.assertIsNone(tag.region)
        self.assertIs(iana.LanguageTag(str(tag)).region, region.REGIONS['GB'])

        tag = iana.LanguageTag(language='sgn', region='us')
        self.assertEqual(str(tag), 'ase')
        self.assertIsNone(iana.LanguageTag(str(tag)).region)
        self.assertIs(tag.region, region.REGIONS['US'])
        tag.canonicalize = False
        self.assertEqual(str(tag), 'sgn-US')

        replacements = {
            'en-us': iana.RedundantTag('en-US', (), None, preferred_value='en-BU'),
        }
        with patch.object(iana, 'REDUNDANT', replacements):
            tag = iana.LanguageTag('en-US')
            self.assertEqual(str(tag), 'en-MM')
            self.assertIs(tag.region, region.REGIONS['US'])
            self.assertIs(iana.LanguageTag(str(tag)).region, region.REGIONS['MM'])

    def test_variant_prefix_uses_the_core_region(self) -> None:
        """
        Check the Canadian variant prefix independently of Unicode region overrides.
        """
        valid = iana.LanguageTag('en-Latn-CA-newfound-u-rg-uszzzz')
        self.assertTrue(valid.variants.is_valid)
        self.assertEqual(str(valid), 'en-CA-newfound-u-rg-uszzzz')
        self.assertIs(valid.region, region.REGIONS['CA'])
        self.assertIs(valid.extensions.u['rg'].reference, region.REGIONS['US'])

        invalid = iana.LanguageTag('en-US-newfound-u-rg-cazzzz')
        self.assertIs(invalid.region, region.REGIONS['US'])
        self.assertTrue(invalid.extensions.u.is_valid)
        self.assertFalse(invalid.variants.is_valid)
        self.assertFalse(invalid.is_valid)
        with self.assertRaises(ValueError):
            str(invalid)

    def test_region_rendering_across_extensions_and_private_use(self) -> None:
        """
        Canonicalize the core and transformed source independently of the override.
        """
        extensions = [
            ('u', 'rg-419zzzz'),
            ('t', 'de-DD'),
        ]
        private_use = [
            'GB',
        ]
        for canonicalize, expected in (
            (True, 'en-MM-t-de-de-u-rg-419zzzz-x-gb'),
            (False, 'en-Latn-BU-u-rg-419zzzz-t-de-dd-x-gb'),
        ):
            parsed = iana.LanguageTag(
                'en-Latn-BU-u-rg-419zzzz-t-de-DD-x-GB', canonicalize=canonicalize
            )
            structured = iana.LanguageTag(
                language='en',
                script='Latn',
                region='BU',
                extensions=extensions,
                private_use=private_use,
                canonicalize=canonicalize,
            )
            for tag in (
                parsed,
                structured,
            ):
                self.assertEqual(str(tag), expected)
                self.assertIs(tag.region, region.REGIONS['BU'])
                self.assertIs(tag.extensions.t.source.region, region.REGIONS['DD'])
                self.assertIs(tag.extensions.u['rg'].reference, region.REGIONS['419'])
            rendered = iana.LanguageTag(expected, canonicalize=canonicalize)
            self.assertEqual(str(rendered), expected)

    def test_unregistered_regions_in_extensions(self) -> None:
        """
        Reject invalid extension regions while retaining the valid core region.
        """
        for source in (
            'en-CA-t-en-199',
            'en-CA-u-rg-000zzzz',
        ):
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                self.assertIs(tag.region, region.REGIONS['CA'])
                self.assertFalse(tag.is_valid)
                with self.assertRaises(ValueError):
                    str(tag)
