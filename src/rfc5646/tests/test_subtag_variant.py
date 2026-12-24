"""
Test RFC 5646 variant subtags and their integration with language tags.
"""

from copy import deepcopy
from pathlib import Path
from pickle import dumps
from pickle import loads
from subprocess import run
from sys import executable
from tempfile import TemporaryDirectory
from unittest import TestCase

from rfc5646.subtag import iana


class VariantSubtagTests(TestCase):
    """
    Exercise variant lookup, validation, and rendering.
    """

    def test_variant_module_imports_without_iana(self) -> None:
        """
        Load variants before the facade and verify public aliases in either order.
        """
        checks = (
            'assert iana.VariantSubtag is variant.VariantSubtag\n'
            'assert iana.VariantCollection is variant.VariantCollection\n'
            'assert iana.VARIANTS is variant.VARIANTS\n'
            'assert iana.LanguageTag("sl-rozaj").variants["rozaj"] '
            'is variant.VARIANTS["rozaj"]\n'
        )
        for imports in (
            'import sys\n'
            'from rfc5646.subtag import variant\n'
            'assert variant.VARIANTS["rozaj"].is_valid\n'
            'assert "rfc5646.subtag.iana" not in sys.modules\n'
            'from rfc5646.subtag import iana\n',
            'from rfc5646.subtag import iana\nfrom rfc5646.subtag import variant\n',
        ):
            run(
                [
                    executable,
                    '-B',
                    '-c',
                    imports + checks,
                ],
                check=True,
            )

    def test_cached_variants_survive_tag_serialization(self) -> None:
        """
        Accessing variants preserves copying, pickling, and read-only lookups.
        """
        tag = iana.LanguageTag('sl-rozaj-biske')
        variants = tag.variants
        for restored in (deepcopy(tag), loads(dumps(tag))):
            self.assertEqual(restored.variants, variants)
            self.assertEqual(str(restored), 'sl-rozaj-biske')
            with self.assertRaises(TypeError):
                restored.variants['biske'] = variants['rozaj']

    def test_rejects_non_ascii_variant_keys(self) -> None:
        """
        A Kelvin sign must not become an ASCII k during lookup.
        """
        key = 'bis\N{KELVIN SIGN}e'
        for entries in (iana.VARIANTS, iana.LanguageTag('sl-rozaj-biske').variants):
            self.assertNotIn(key, entries)
            with self.assertRaises(KeyError):
                entries[key]
        invalid = iana.LanguageTag(language='sl', variants=['rozaj', key])
        self.assertFalse(invalid.variants.is_well_formed)
        self.assertNotIn('biske', invalid.variants)

    def test_custom_variant_snapshot_is_independent(self) -> None:
        """
        Read variant records from a custom snapshot without changing bundled records.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        path = root / 'variants.txt'
        path.write_text(
            'File-Date: 2026-11-18\n%%\n'
            'Type: language\nSubtag: en\nDescription: English\n'
            '%%\nType: variant\nSubtag: rozaj\nDescription: Custom record\n',
            encoding='utf-8',
        )
        custom = iana.IanaSubtagRegistry(path).variants
        self.assertEqual(custom['rozaj'].descriptions, ('Custom record',))
        self.assertIsNot(custom['rozaj'], iana.VARIANTS['rozaj'])
        self.assertNotIn('biske', custom)
        self.assertIn('biske', iana.VARIANTS)

    def test_exposes_ordered_read_only_variant_records(self) -> None:
        """
        Index original records case-insensitively and keep variant order.
        """
        variants = iana.LanguageTag('sl-ROZAJ-biske-1994').variants
        self.assertEqual(list(variants), ['rozaj', 'biske', '1994'])
        self.assertIs(variants['ROZAJ'], iana.VARIANTS['rozaj'])
        self.assertTrue(variants.is_well_formed)
        self.assertTrue(variants.is_valid)
        self.assertEqual(str(variants), 'rozaj-biske-1994')
        with self.assertRaises(TypeError):
            variants['rozaj'] = variants['biske']

    def test_distinguishes_variant_syntax_from_registration(self) -> None:
        """
        Preserve invalid component values and enforce uniqueness and prefixes.
        """
        cases = (
            (iana.LanguageTag('sl-rozaj-ROZAJ'), False),
            (iana.LanguageTag('sl-biske-rozaj'), True),
            (iana.LanguageTag('en-zzzzz'), True),
            (iana.LanguageTag(language='en', variants=('abc!',)), False),
        )
        for tag, well_formed in cases:
            with self.subTest(variants=list(tag.variants)):
                self.assertEqual(tag.variants.is_well_formed, well_formed)
                self.assertFalse(tag.variants.is_valid)
                self.assertFalse(tag.is_valid)
                with self.assertRaises(ValueError):
                    str(tag.variants)
        self.assertFalse(cases[2][0].variants['zzzzz'].is_valid)
        self.assertFalse(cases[3][0].variants['abc!'].is_well_formed)

    def test_renders_variant_preferred_value(self) -> None:
        """
        Resolve a deprecated variant and allow conventional tag rendering.
        """
        tag = iana.LanguageTag('ja-Latn-hepburn-HEPLOC')
        self.assertEqual(tag.variants['heploc'].canonical_code, 'alalc97')
        self.assertEqual(str(tag.variants), 'hepburn-alalc97')
        self.assertEqual(str(tag), 'ja-Latn-hepburn-alalc97')
        tag.canonicalize = False
        self.assertEqual(str(tag), 'ja-Latn-hepburn-heploc')

    def test_returns_empty_variants_when_absent(self) -> None:
        """
        Expose empty, valid collections for tags without a variant sequence.
        """
        for source in ('en', 'x-rozaj', 'art-lojban'):
            with self.subTest(source=source):
                variants = iana.LanguageTag(source).variants
                self.assertEqual(len(variants), 0)
                self.assertTrue(variants.is_well_formed)
                self.assertTrue(variants.is_valid)
                self.assertEqual(str(variants), '')
