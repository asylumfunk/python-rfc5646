"""
Test typed collections loaded from a local IANA registry snapshot.
"""

from datetime import date
from pathlib import Path
from string import ascii_uppercase
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest import TestCase
from unittest.mock import patch

from rfc5646.language import iso639_1
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.script import iso15924
from rfc5646.script.common import ScriptCollection
from rfc5646.subtag import iana


class IanaSubtagRegistryTests(TestCase):
    """
    Exercise local parsing without a database or network access.
    """

    def setUp(self) -> None:
        """
        Supply an isolated ISO snapshot with a registered script and private-use codes.
        """
        self.root = Path(self.enterContext(TemporaryDirectory()))
        iso_path = self.root / 'iso.txt'
        iso_path.write_text('Latn;215;Latin;;;;2004-05-01\n', encoding='utf-8')
        self.iso_scripts = ScriptCollection(lambda: iso15924.load_scripts(iso_path))
        self.enterContext(patch.object(iso15924, 'SCRIPTS', self.iso_scripts))

    def _fixture_registry(self, path: Path) -> iana.IanaSubtagRegistry:
        def load() -> iana.Registry:
            return iana.read_registry(path, include_ranges=True)

        self.enterContext(patch.object(iana, 'BUNDLED_REGISTRY_PATH', path))
        self.enterContext(patch.object(iana, '_load_bundled_registry', load))
        variants = iana.RegistryCollection(load, iana.VariantSubtag)
        with patch.object(iana, 'VARIANTS', variants):
            return iana.IanaSubtagRegistry()

    def test_registry_accepts_only_bundled_data(self) -> None:
        """
        Reject caller-selected snapshot paths and share the bundled variants.
        """
        with self.assertRaises(TypeError):
            iana.IanaSubtagRegistry(self.root / 'other.txt')
        with self.assertRaises(TypeError):
            iana.IanaSubtagRegistry(path=self.root / 'other.txt')
        self.assertIs(iana.IanaSubtagRegistry().variants, iana.VARIANTS)

    def script_registry(self, script_codes: tuple[str, ...]) -> iana.IanaSubtagRegistry:
        """
        Build a registry containing the requested script records.
        """
        path = self.root / 'scripts.txt'
        path.write_text(
            'File-Date: 2026-11-18\n%%\n'
            'Type: language\nSubtag: en\nDescription: English\n'
            + ''.join(
                f'%%\nType: script\nSubtag: {code}\n'
                'Description: Test script\nAdded: 2005-10-16\n'
                for code in script_codes
            ),
            encoding='utf-8',
        )
        return self._fixture_registry(path)

    def test_snapshot_rejects_duplicate_identifiers_with_different_case(self) -> None:
        """
        Check whole tags, subtags, and overlapping ranges before indexing.
        """
        path = self.root / 'duplicates.txt'
        cases = (
            ('variant', 'Subtag', 'rozaj', 'ROZAJ'),
            ('grandfathered', 'Tag', 'i-klingon', 'I-KLINGON'),
            ('language', 'Subtag', 'qaa..qab', 'QAB'),
            ('region', 'Subtag', 'qm', 'QM..QN'),
            ('script', 'Subtag', 'Qaaa..Qabx', 'qaaa..qabx'),
        )
        for kind, field, first, second in cases:
            with self.subTest(kind=kind, first=first, second=second):
                path.write_text(
                    'File-Date: 2026-11-18\n%%\n'
                    'Type: language\nSubtag: en\nDescription: English\n'
                    f'%%\nType: {kind}\n{field}: {first}\nDescription: First\n'
                    f'%%\nType: {kind}\n{field}: {second}\nDescription: Second\n',
                    encoding='utf-8',
                )
                with self.assertRaisesRegex(ValueError, f'duplicate {kind}'):
                    iana.read_registry_snapshot(path)

    def test_snapshot_preserves_spelling_across_record_types(self) -> None:
        """
        Allow the same identifier in separate record types.
        """
        path = self.root / 'codes.txt'
        path.write_text(
            'File-Date: 2026-11-18\n%%\n'
            'Type: language\nSubtag: YUE\nDescription: Cantonese\n'
            '%%\nType: extlang\nSubtag: yue\nDescription: Cantonese\n',
            encoding='utf-8',
        )
        _, records = iana.read_registry_snapshot(path)
        self.assertIn('YUE', records['language'])
        self.assertIn('yue', records['extlang'])

    def test_links_expanded_private_use_scripts(self) -> None:
        """
        Resolve every individual private-use subtag with its IANA metadata.
        """
        registry = self.script_registry(('Qaaa..Qabx',))
        scripts = registry.scripts
        self.assertEqual(set(scripts), set(self.iso_scripts) - {'Latn'})
        self.assertNotIn('Qaaa..Qabx', scripts)
        for entry in scripts.values():
            with self.subTest(code=entry.code):
                self.assertIs(entry.iso_script, self.iso_scripts[entry.code])
                self.assertEqual(entry.added, date(2005, 10, 16))
                self.assertEqual(entry.descriptions, ('Test script',))

    def test_rejects_scripts_without_iso_match(self) -> None:
        """
        Reject unmatched scripts on first use of the script collection.
        """
        registry = self.script_registry(('Abcd',))
        self.assertIn('en', registry.languages)
        with self.assertRaisesRegex(ValueError, r'scripts\.txt.*Abcd.*ISO 15924'):
            len(registry.scripts)

    def test_rejects_duplicate_expanded_script(self) -> None:
        """
        Detect overlap with an explicit code regardless of case.
        """
        registry = self.script_registry(('Qaaa..Qabx', 'qaba'))
        with self.assertRaisesRegex(
            ValueError, 'duplicate script registry record qaba'
        ):
            len(registry.scripts)

    def test_iterates_and_indexes_all_registry_record_types(self) -> None:
        """
        Preserve canonical keys, repeated fields, and private-use ranges.
        """
        snapshot = dedent(
            """\
            File-Date: 2026-11-18
            %%
            Type: language
            Subtag: en
            Description: English
            Added: 2005-10-16
            Suppress-Script: Latn
            %%
            Type: language
            Subtag: qaa..qab
            Description: Private use
            Added: 2005-10-16
            Scope: private-use
            %%
            Type: extlang
            Subtag: yue
            Description: Yue Chinese
            Description: Cantonese
            Added: 2009-07-29
            Preferred-Value: yue
            Prefix: zh
            Macrolanguage: zh
            %%
            Type: script
            Subtag: Latn
            Description: Latin
            Added: 2005-10-16
            %%
            Type: region
            Subtag: AN
            Description: Netherlands Antilles
            Added: 2005-10-16
            Deprecated: 2011-01-07
            Comments: See BQ, CW,
              and SX
            Comments: Example second comment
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
            %%
            Type: variant
            Subtag: rozaj
            Description: Resian
            Added: 2005-10-16
            Prefix: sl
            Prefix: sl-IT
            %%
            Type: grandfathered
            Tag: i-klingon
            Description: Klingon
            Added: 1999-05-26
            Deprecated: 2004-02-24
            Preferred-Value: tlh
            %%
            Type: redundant
            Tag: zh-Hant
            Description: Chinese in traditional script
            Added: 2003-05-30
            """
        )
        path = Path(self.enterContext(TemporaryDirectory())) / 'registry.txt'
        registry = self._fixture_registry(path)
        path.write_text(snapshot, encoding='utf-8')

        self.assertIsInstance(registry.languages['EN'], iana.LanguageSubtag)
        self.assertEqual(registry.languages['en'].suppress_script, 'Latn')
        self.assertEqual(registry.languages['QAB'].scope, 'private-use')
        self.assertEqual(registry.languages['qaa'].subtag, 'qaa')
        self.assertNotIn('qaa..qab', registry.languages)
        self.assertIsInstance(registry.extlangs['YUE'], iana.ExtlangSubtag)
        self.assertEqual(
            registry.extlangs['yue'].descriptions,
            (
                'Yue Chinese',
                'Cantonese',
            ),
        )
        self.assertEqual(registry.extlangs['yue'].macrolanguage, 'zh')
        self.assertEqual(registry.extlangs['yue'].added, date(2009, 7, 29))
        self.assertIsInstance(registry.scripts['latn'], iana.ScriptSubtag)
        self.assertEqual(registry.scripts['latn'].subtag, 'Latn')
        self.assertIs(registry.scripts['latn'].iso_script, self.iso_scripts['Latn'])
        self.assertIsInstance(registry.regions['an'], iana.RegionSubtag)
        self.assertEqual(registry.regions['an'].deprecated, date(2011, 1, 7))
        self.assertEqual(
            registry.regions['an'].comments,
            (
                'See BQ, CW, and SX',
                'Example second comment',
            ),
        )
        private_codes = ['Q' + chr(letter) for letter in range(ord('M'), ord('Z') + 1)]
        private_codes.extend(('XY', 'XZ'))
        self.assertEqual(list(registry.regions), ['AN', *private_codes])
        self.assertEqual(list(registry.regions.values())[0], registry.regions['an'])
        for code in private_codes:
            entry = registry.regions[code.lower()]
            self.assertEqual(entry.subtag, code)
            self.assertEqual(entry.added, date(2005, 10, 16))
        self.assertNotIn('QM..QZ', registry.regions)
        self.assertNotIn('XY-XZ', registry.regions)
        self.assertIsInstance(registry.variants['ROZAJ'], iana.VariantSubtag)
        self.assertEqual(
            registry.variants['rozaj'].prefixes,
            (
                'sl',
                'sl-IT',
            ),
        )
        self.assertIsInstance(
            registry.grandfathered['I-KLINGON'], iana.GrandfatheredTag
        )
        self.assertEqual(registry.grandfathered['i-klingon'].preferred_value, 'tlh')
        self.assertIsInstance(registry.redundant['zh-hant'], iana.RedundantTag)
        self.assertEqual(registry.redundant['zh-hant'].tag, 'zh-Hant')
        self.assertNotIn('QM..QZ', iana.read_registry(path)['region'])
        self.assertEqual(
            iana.registry_value(iana.read_registry(path)['region']['QM'], 'Subtag'),
            'QM',
        )

    def test_bundled_primary_language_links(self) -> None:
        """
        Verify exact links across the ISO tables and the supplemental assignment.
        """
        languages = iana.IanaSubtagRegistry().languages
        self.assertIs(languages['EN'].language, iso639_1.LANGUAGES['en'])
        self.assertIs(languages['haw'].language, iso639_2.LANGUAGES['haw'])
        self.assertIs(languages['yue'].language, iso639_3.LANGUAGES['yue'])
        self.assertIs(languages['aav'].language, iso639_5.LANGUAGES['aav'])
        self.assertIs(languages['iw'].language, iso639_1.RETIREMENTS['iw'])
        self.assertEqual(languages['iw'].preferred_value, 'he')
        self.assertEqual(
            languages['asw'].language.name, 'Australian Indigenous Sign Languages'
        )
        private_codes = {code for code in languages if 'qaa' <= code <= 'qtz'}
        self.assertEqual(len(private_codes), 520)
        for code in private_codes:
            with self.subTest(code=code):
                self.assertIs(languages[code].language, iso639_2.LANGUAGES[code])

    def test_rejects_invalid_primary_language_links(self) -> None:
        """
        Report aliases and unresolved codes with the snapshot path.
        """
        path = self.root / 'languages.txt'
        for code in ('ger', 'qzz', 'zzzz'):
            with self.subTest(code=code):
                path.write_text(
                    'File-Date: 2026-11-18\n%%\nType: language\n'
                    f'Subtag: {code}\nDescription: Invalid test subtag\n',
                    encoding='utf-8',
                )
                with self.assertRaisesRegex(ValueError, rf'languages\.txt.*{code}'):
                    len(self._fixture_registry(path).languages)

    def test_bundled_region_links_preserve_exact_codes(self) -> None:
        """
        Resolve the bundled registry including private and former alpha-2 codes.
        """
        regions = iana.IanaSubtagRegistry().regions
        private_codes = ['AA', 'ZZ']
        private_codes.extend(f'Q{letter}' for letter in ascii_uppercase[12:])
        private_codes.extend(f'X{letter}' for letter in ascii_uppercase)
        for code in private_codes:
            with self.subTest(code=code):
                self.assertEqual(regions[code.lower()].region.code, code)
        self.assertEqual(regions['EU'].region.code, 'EU')
        self.assertEqual(regions['DD'].region.code, 'DDDE')
        self.assertEqual(regions['YD'].region.code, 'YDYE')

    def test_rejects_an_unresolved_region(self) -> None:
        """
        Identify a missing region and its source when the collection loads.
        """
        path = self.root / 'regions.txt'
        path.write_text(
            'File-Date: 2026-11-18\n%%\n'
            'Type: language\nSubtag: en\nDescription: English\n%%\n'
            'Type: region\nSubtag: 000\nDescription: Missing region\n',
            encoding='utf-8',
        )
        registry = self._fixture_registry(path)
        with self.assertRaisesRegex(ValueError, r'regions\.txt.*000'):
            len(registry.regions)

    def test_rejects_an_invalid_snapshot_header(self) -> None:
        """
        Report an invalid registry header when the collection is first used.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'registry.txt'
        path.write_text('Invalid header\n', encoding='utf-8')
        registry = self._fixture_registry(path)

        with self.assertRaisesRegex(ValueError, 'invalid IANA registry header'):
            len(registry.languages)


class LanguageTagTests(TestCase):
    """
    Exercise RFC 5646 tag handling with local registry data.
    """

    def test_canonical_rendering(self) -> None:
        """
        Apply registry replacements and omit redundant scripts.
        """
        examples = (
            ('BH', 'bih', 'bh'),
            ('en-latn', 'en', 'en-Latn'),
            ('i-KLINGON', 'tlh', 'i-klingon'),
            ('zh-cmn', 'cmn', 'zh-cmn'),
            ('en-bu', 'en-MM', 'en-BU'),
            ('x-EXAMPLE', 'x-example', 'x-example'),
            ('qaa-qaba-qm', 'qaa-Qaba-QM', 'qaa-Qaba-QM'),
            ('EN-u-CA-gregory-t-DE', 'en-t-de-u-ca-gregory', 'en-u-ca-gregory-t-de'),
            (
                'sl-IT-rozaj-biske-1994',
                'sl-IT-rozaj-biske-1994',
                'sl-IT-rozaj-biske-1994',
            ),
            ('es-419', 'es-419', 'es-419'),
        )
        for source, canonical, conventional in examples:
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                self.assertTrue(tag.is_valid)
                self.assertEqual(str(tag), canonical)
                tag.canonicalize = False
                self.assertEqual(str(tag), conventional)

    def test_constructs_from_components(self) -> None:
        """
        Render structured, private-use-only, and grandfathered keyword forms.
        """
        tag = iana.LanguageTag(
            language='SR', script='latn', region='rs', private_use=['EXAMPLE']
        )
        self.assertTrue(tag.is_valid)
        self.assertEqual(str(tag), 'sr-Latn-RS-x-example')
        self.assertEqual(str(iana.LanguageTag(private_use=['EXAMPLE'])), 'x-example')
        self.assertEqual(str(iana.LanguageTag(grandfathered='i-klingon')), 'tlh')
        with self.assertRaises(TypeError):
            iana.LanguageTag('en', region='US')

    def test_rejects_invalid_tags(self) -> None:
        """
        Reject malformed syntax, unknown registrations, and incompatible prefixes.
        """
        tags = (
            iana.LanguageTag('en-US-Latn'),
            iana.LanguageTag('en-yue'),
            iana.LanguageTag('en-rozaj'),
            iana.LanguageTag('sl-1994-rozaj'),
            iana.LanguageTag('sl-rozaj-ROZAJ'),
            iana.LanguageTag('en-u-ca-gregory-U-ca-buddhist'),
            iana.LanguageTag('en-a-value'),
            iana.LanguageTag('es-199'),
            iana.LanguageTag('en-x'),
            iana.LanguageTag('en–US'),
            iana.LanguageTag(language='en-US'),
            iana.LanguageTag(language='en', extensions=[('u', 'ca-gregory-t-de')]),
        )
        for index, tag in enumerate(tags):
            with self.subTest(index=index):
                self.assertFalse(tag.is_valid)
                for canonicalize in (True, False):
                    tag.canonicalize = canonicalize
                    with self.assertRaises(ValueError):
                        str(tag)
