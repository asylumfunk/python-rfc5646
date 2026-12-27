"""
Test RFC 5646 variant subtags and their integration with language tags.
"""

from copy import copy
from copy import deepcopy
from dataclasses import asdict
from pickle import dumps
from pickle import loads
from subprocess import run
from sys import executable
from unittest import TestCase

from rfc5646.subtag import iana
from rfc5646.subtag import variant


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

    def test_public_modules_keep_cached_snapshot_private(self) -> None:
        """
        Public snapshot reads expose independent data.
        """
        for module in (iana, variant):
            self.assertFalse(hasattr(module, 'load_bundled_registry'))
        snapshot = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        snapshot['variant'].pop('rozaj')
        self.assertTrue(iana.LanguageTag('sl-rozaj').is_valid)

    def test_variants_property_is_read_only(self) -> None:
        """
        Keep validation tied to the original variants before and after caching.
        """
        tag = iana.LanguageTag('en-zzzzz')
        replacement = iana.LanguageTag('sl-rozaj').variants
        with self.assertRaises(AttributeError):
            tag.variants = replacement

        original = tag.variants
        with self.assertRaises(AttributeError):
            tag.variants = replacement
        with self.assertRaises(AttributeError):
            del tag.variants

        self.assertIs(tag.variants, original)
        self.assertIn('zzzzz', tag.variants)
        self.assertFalse(tag.is_valid)
        with self.assertRaises(ValueError):
            str(tag)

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

    def test_bundled_variants_survive_copying_and_pickling(self) -> None:
        """
        Preserve public fields and preferred values through serialization.
        """
        record = iana.VARIANTS['heploc']
        self.assertIs(record, iana.VARIANTS['HEPLOC'])
        for restored in (copy(record), deepcopy(record), loads(dumps(record))):
            self.assertEqual(asdict(restored), asdict(record))
            self.assertTrue(restored.is_valid)
            self.assertEqual(restored.canonical_code, 'alalc97')

    def test_direct_records_consult_bundled_variants_after_copying(self) -> None:
        """
        Preserve fallback lookups for directly constructed records.
        """
        known = iana.VariantSubtag('HEPLOC', (), None)
        unknown = iana.VariantSubtag('ZZZZZ', (), None)
        for record in (known, deepcopy(known), loads(dumps(known))):
            self.assertTrue(record.is_valid)
            self.assertEqual(record.canonical_code, 'alalc97')
        self.assertFalse(loads(dumps(unknown)).is_valid)
        self.assertEqual(unknown.canonical_code, 'zzzzz')

    def test_validation_callback_uses_bundled_registration(self) -> None:
        """
        Local metadata cannot override the bundled variant registrations.
        """
        validated_codes: list[str] = []

        def validate(record: iana.VariantSubtag) -> None:
            self.assertEqual(record.is_valid, record.code == 'heploc')
            validated_codes.append(record.canonical_code)

        def load() -> iana.Registry:
            return {
                'variant': {
                    'heploc': {
                        'Description': ['Source'],
                        'Preferred-Value': ['zzzzz'],
                    },
                    'zzzzz': {
                        'Description': ['Unknown'],
                    },
                },
            }

        entries = iana.RegistryCollection(load, iana.VariantSubtag, validate=validate)
        self.assertEqual(validated_codes, [])
        self.assertIs(entries['heploc'], entries['HEPLOC'])
        self.assertEqual(validated_codes, ['alalc97', 'zzzzz'])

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

    def test_variant_prefix_casing_across_constructors(self) -> None:
        """
        Match ASCII prefixes consistently without folding Unicode lookalikes.
        """
        cases = (
            ('SL', None, None, 'rozaj', 'rozaj', 'sl-rozaj'),
            (
                'ja',
                'Latn',
                None,
                'hepburn-heploc',
                'hepburn-alalc97',
                'ja-Latn-hepburn-alalc97',
            ),
            ('EN', None, 'CA', 'newfound', 'newfound', 'en-CA-newfound'),
            ('EN', None, None, 'rozaj', None, None),
            ('\N{KELVIN SIGN}ea', None, None, 'barla', None, None),
        )
        for language, script, region, suffix, expected_variants, expected_tag in cases:
            prefix = tuple(filter(None, (language, script, region)))
            codes = tuple(suffix.split('-'))
            source = '-'.join((*prefix, *codes))
            with self.subTest(source=source):
                parsed = iana.LanguageTag(source)
                structured = iana.LanguageTag(
                    language=language, script=script, region=region, variants=codes
                )
                direct = variant.VariantCollection(codes, prefix)
                for variants in (direct, parsed.variants, structured.variants):
                    self.assertEqual(variants.is_valid, expected_variants is not None)
                    if expected_variants is None:
                        with self.assertRaises(ValueError):
                            str(variants)
                    else:
                        self.assertEqual(str(variants), expected_variants)
                for tag in (parsed, structured):
                    self.assertEqual(tag.is_valid, expected_tag is not None)
                    if expected_tag is None:
                        with self.assertRaises(ValueError):
                            str(tag)
                    else:
                        self.assertEqual(str(tag), expected_tag)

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

    def test_rejects_variants_with_duplicate_canonical_codes(self) -> None:
        """
        Reject preferred-value collisions in either order and rendering mode.
        """
        for source in (
            'ja-Latn-hepburn-heploc-alalc97',
            'ja-Latn-hepburn-alalc97-heploc',
        ):
            for canonicalize in (True, False):
                with self.subTest(source=source, canonicalize=canonicalize):
                    tag = iana.LanguageTag(source, canonicalize=canonicalize)
                    self.assertTrue(tag.variants.is_well_formed)
                    self.assertFalse(tag.variants.is_valid)
                    self.assertFalse(tag.is_valid)
                    with self.assertRaises(ValueError):
                        str(tag.variants)
                    with self.assertRaises(ValueError):
                        str(tag)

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

    def test_grandfathered_tags_exclude_variants_in_both_constructors(self) -> None:
        """
        Treat art-lojban as a whole registration even with an explicit variant.
        """
        codes = [
            'lojban',
        ]
        tags = (
            iana.LanguageTag('art-lojban'),
            iana.LanguageTag(language='art', variants=codes),
        )
        for tag in tags:
            self.assertTrue(tag.is_valid)
            self.assertEqual(len(tag.variants), 0)
            self.assertTrue(tag.variants.is_well_formed)
            self.assertTrue(tag.variants.is_valid)
            self.assertEqual(str(tag.variants), '')
            self.assertEqual(str(tag), 'jbo')

    def test_returns_empty_variants_when_absent(self) -> None:
        """
        Expose empty, valid collections for tags without a variant sequence.
        """
        for source in (
            'en',
            'x-rozaj',
        ):
            with self.subTest(source=source):
                variants = iana.LanguageTag(source).variants
                self.assertEqual(len(variants), 0)
                self.assertTrue(variants.is_well_formed)
                self.assertTrue(variants.is_valid)
                self.assertEqual(str(variants), '')
