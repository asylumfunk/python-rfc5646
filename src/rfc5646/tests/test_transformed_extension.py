"""
Exercise the RFC 6497 grammar and bundled transform registry.
"""

import json
from unittest import TestCase
from unittest.mock import patch

from rfc5646.refresh import data
from rfc5646.subtag.extension import t
from rfc5646.subtag.extension.common import ExtensionValueType
from rfc5646.subtag.extension.t import TransformedLanguageTag
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.language import LANGUAGES
from rfc5646.subtag.whole_tag import GRANDFATHERED
from rfc5646.subtag.whole_tag import REDUNDANT


class TransformedLanguageTests(TestCase):
    """
    Check primary language records within the restricted transformed source grammar.
    """

    def test_all_grandfathered_sources_are_invalid(self) -> None:
        """
        Reject every grandfathered source even when its replacement is permitted.
        """
        for code, record in GRANDFATHERED.items():
            with self.subTest(code=code):
                source = TransformedLanguageTag(code.swapcase())
                self.assertIs(source.whole_tag, record)
                self.assertTrue(source.is_grandfathered)
                self.assertIsNone(source.language)
                self.assertFalse(source.is_valid)
                self.assertFalse(t.TransformedExtension('t-' + code).is_valid)
                tag = LanguageTag('en-t-' + code)
                self.assertFalse(tag.is_valid)
                for item in (
                    source,
                    tag,
                ):
                    with self.assertRaises(ValueError):
                        str(item)

    def test_redundant_sources_round_trip_with_locale_extensions(self) -> None:
        """
        Preserve original source records while canonicalizing nested extensions.
        """
        for code, record in REDUNDANT.items():
            with self.subTest(code=code):
                original = 'en-u-kn-t-' + code.lower() + '-m0-ungegn'
                tag = LanguageTag(original.upper(), canonicalize=False)
                source = tag.extensions.t.source
                self.assertIsInstance(source, TransformedLanguageTag)
                self.assertIs(source.whole_tag, record)
                self.assertTrue(source.is_redundant)
                self.assertTrue(source.is_valid)
                self.assertIsNone(tag.whole_tag)
                self.assertEqual(str(tag), original)
                tag.canonicalize = True
                canonical = 'en-t-' + str(record).lower() + '-m0-ungegn-u-kn'
                self.assertEqual(str(tag), canonical)
                self.assertEqual(str(LanguageTag(canonical)), canonical)
                self.assertIs(tag.extensions.t.source, source)
                self.assertIs(source.whole_tag, record)
                tag.canonicalize = False
                self.assertEqual(str(tag), original)

    def test_source_language_lengths_are_distinct_from_primary_syntax(self) -> None:
        """
        Exclude four-letter sources while retaining explicit language candidates.
        """
        for length in range(1, 10):
            with self.subTest(length=length):
                code = 'ABCDEFGHI'[:length]
                source = TransformedLanguageTag(language=code)
                self.assertEqual(source.language.is_well_formed, 2 <= length <= 8)
                allowed = 2 <= length <= 3 or 5 <= length <= 8
                self.assertEqual(source.is_well_formed, allowed)
                self.assertEqual(TransformedLanguageTag(code).is_well_formed, allowed)
                if code in LANGUAGES:
                    self.assertIs(source.language, LANGUAGES[code])
                    self.assertTrue(source.is_valid)
                else:
                    self.assertEqual(source.language.code, code)
                    self.assertFalse(source.is_valid)

    def test_only_short_source_languages_allow_an_extended_language(self) -> None:
        """
        Apply the source length restriction independently of prefix registration.
        """
        for length in range(2, 9):
            with self.subTest(length=length):
                code = 'ABCDEFGH'[:length]
                for source in (
                    TransformedLanguageTag(code + '-CMN'),
                    TransformedLanguageTag(language=code, extlang='CMN'),
                ):
                    self.assertEqual(source.is_well_formed, length <= 3)
                    self.assertFalse(source.is_valid)

    def test_excluded_source_components_do_not_supply_a_language(self) -> None:
        """
        Preserve recognizable primary records even when source syntax fails.
        """
        for value in (
            'en-t-fr',
            'en-u-ca-gregory',
            'en-x-fr',
            'x-fr',
            'i-klingon',
            'en-GB-oed',
        ):
            with self.subTest(value=value):
                tag = LanguageTag(value)
                self.assertTrue(tag.is_valid)
                source = TransformedLanguageTag(value)
                self.assertFalse(source.is_well_formed)
                self.assertFalse(source.is_valid)
                self.assertIs(source.language, tag.language)

    def test_invalid_sources_preserve_both_primary_languages(self) -> None:
        """
        Distinguish parseable invalid sources from missing or malformed sources.
        """
        for value in (
            'eng',
            'en-cmn',
        ):
            with self.subTest(value=value):
                tag = LanguageTag('iw-t-' + value)
                source = tag.extensions.t.source
                self.assertIsInstance(source, TransformedLanguageTag)
                self.assertTrue(source.is_well_formed)
                self.assertFalse(source.is_valid)
                self.assertFalse(tag.is_valid)
                self.assertIs(tag.language, LANGUAGES['iw'])
                self.assertEqual(source.language.code, value.partition('-')[0])

        malformed = LanguageTag('iw-t-abcd')
        self.assertFalse(malformed.is_valid)
        self.assertIsNone(malformed.extensions.t.source)
        self.assertIs(malformed.language, LANGUAGES['iw'])
        fields_only = LanguageTag('iw-t-x0-eng')
        self.assertTrue(fields_only.is_valid)
        self.assertIsNone(fields_only.extensions.t.source)
        self.assertIs(fields_only.language, LANGUAGES['iw'])

    def test_grandfathered_source_has_no_primary_language(self) -> None:
        """
        Keep the outer language while treating the excluded source as a whole.
        """
        tag = LanguageTag('iw-t-art-lojban')
        source = tag.extensions.t.source
        self.assertIsInstance(source, TransformedLanguageTag)
        self.assertTrue(source.is_well_formed)
        self.assertFalse(source.is_valid)
        self.assertFalse(tag.is_valid)
        self.assertIs(tag.language, LANGUAGES['iw'])
        self.assertIsNone(source.language)

    def test_deprecated_languages_render_independently_of_original_records(
        self,
    ) -> None:
        """
        Replace both languages and suppress their scripts at each rendering level.
        """
        original = 'iw-Hebr-IL-t-in-latn-m0-ungegn'
        tag = LanguageTag(original, canonicalize=False)
        extension = tag.extensions.t
        source = extension.source
        self.assertIs(tag.language, LANGUAGES['iw'])
        self.assertIs(source.language, LANGUAGES['in'])
        self.assertEqual(str(tag), original)
        self.assertEqual(str(extension), 't-id-m0-ungegn')
        self.assertEqual(str(source), 'id')

        source.canonicalize = False
        self.assertEqual(str(extension), 't-id-m0-ungegn')
        extension.canonicalize = False
        tag.canonicalize = True
        self.assertEqual(str(tag), 'he-IL-t-id-m0-ungegn')
        self.assertEqual(str(extension), 't-in-latn-m0-ungegn')
        self.assertEqual(str(source), 'in-Latn')
        self.assertIs(tag.language, LANGUAGES['iw'])
        self.assertIs(tag.extensions.t.source.language, LANGUAGES['in'])

    def test_source_extended_language_replacement_preserves_the_prefix(self) -> None:
        """
        Follow ar-ajp through ajp to apc without replacing the stored Arabic record.
        """
        source = TransformedLanguageTag(language='AR', extlang='AJP')
        tag = LanguageTag('en-t-ar-ajp')
        self.assertEqual(str(tag), 'en-t-apc')
        self.assertIs(tag.language, LANGUAGES['en'])
        for item in (
            source,
            tag.extensions.t.source,
        ):
            self.assertTrue(item.is_valid)
            self.assertEqual(str(item), 'apc')
            item.canonicalize = False
            self.assertEqual(str(item), 'ar-ajp')
            self.assertIs(item.language, LANGUAGES['ar'])


class TransformedExtensionTests(TestCase):
    """
    Verify standalone extensions, integrated tags, and snapshot validation.
    """

    def test_source_variant_syntax_does_not_require_registration(self) -> None:
        """
        Accept unknown variants syntactically and reject case-insensitive duplicates.
        """
        with patch('rfc5646.subtag.variant.VARIANTS', None):
            self.assertTrue(TransformedLanguageTag('en-zzzzz').is_well_formed)
            self.assertFalse(TransformedLanguageTag('sl-rozaj-ROZAJ').is_well_formed)

    def test_singleton(self) -> None:
        self.assertEqual(t.TransformedExtension.SINGLETON, 't')
        tag = LanguageTag('en')
        self.assertIsInstance(
            tag.extensions[t.TransformedExtension.SINGLETON], t.TransformedExtension
        )

    def test_lazy_loading_and_shared_registry(self) -> None:
        t.allowed_keys.cache_clear()
        with patch.object(t, 'read_snapshot', wraps=t.read_snapshot) as read:
            extension = t.TransformedExtension('t-m0-names')
            other = t.TransformedExtension('t-x0-example')
            self.assertTrue(extension.is_well_formed)
            self.assertTrue(other.is_well_formed)
            read.assert_not_called()
            self.assertTrue(extension.is_valid)
            self.assertIs(extension._allowed_keys, other._allowed_keys)
            self.assertIs(extension._allowed_keys, t.allowed_keys())
            self.assertTrue(other.is_valid)
            self.assertEqual(read.call_count, len(t.SNAPSHOT_NAMES))
        with self.assertRaises(AttributeError):
            extension._allowed_keys = t.allowed_keys()

    def test_value_types(self) -> None:
        keys = t.allowed_keys()
        self.assertIs(keys['m0'].value_type, ExtensionValueType.SINGLE)
        self.assertIs(keys['x0'].value_type, ExtensionValueType.ANY)
        for value_type in ('multiple', 'incremental', 'unknown'):
            with self.subTest(value_type=value_type):
                content = (
                    f'<ldmlBCP47><keyword><key extension="t" name="m0" '
                    f'valueType="{value_type}"/></keyword></ldmlBCP47>'
                )
                with self.assertRaisesRegex(
                    ValueError, 'Unsupported CLDR transform key'
                ):
                    t.read_snapshot(content.encode())

    def test_canonicalizes_combined_extension(self) -> None:
        tag = LanguageTag('EN-u-ca-gregory-T-de-Latn-DE-X0-FOO-FOO-M0-names-x-local')
        self.assertTrue(tag.is_valid)
        self.assertEqual(
            str(tag), 'en-t-de-de-m0-prprname-x0-foo-foo-u-ca-gregory-x-local'
        )
        self.assertEqual(str(LanguageTag(str(tag))), str(tag))
        self.assertEqual(str(tag.extensions.t.source), 'de-DE')

    def test_tag_rendering_preserves_independent_preferences_and_caches(self) -> None:
        """
        Render both ways without inheriting or resetting child preferences.
        """
        conventional = 'en-u-kn-true-t-de-latn-de-x-kn-true'
        canonical = 'en-t-de-de-u-kn-x-kn-true'
        tag = LanguageTag(conventional, canonicalize=False)
        extensions = tag.extensions
        transformed = extensions.t
        locale = extensions.u
        source = transformed.source
        private_use = tag.private_use

        self.assertEqual(str(tag), conventional)
        self.assertEqual(str(transformed), 't-de-de')
        self.assertEqual(str(locale), 'u-kn')
        self.assertEqual(str(source), 'de-DE')
        self.assertFalse(tag.canonicalize)

        source.canonicalize = False
        self.assertEqual(str(transformed), 't-de-de')
        self.assertEqual(str(source), 'de-Latn-DE')
        transformed.canonicalize = False
        locale.canonicalize = False
        for enabled, expected in (
            (True, canonical),
            (False, conventional),
            (True, canonical),
        ):
            with self.subTest(enabled=enabled):
                tag.canonicalize = enabled
                self.assertEqual(str(tag), expected)
                self.assertIs(tag.extensions, extensions)
                self.assertIs(tag.extensions.t, transformed)
                self.assertIs(tag.extensions.u, locale)
                self.assertIs(transformed.source, source)
                self.assertIs(tag.private_use, private_use)
                self.assertEqual(str(transformed), 't-de-latn-de')
                self.assertEqual(str(locale), 'u-kn-true')
                self.assertEqual(str(source), 'de-Latn-DE')
                self.assertEqual(tag.canonicalize, enabled)

    def test_standalone_extension_does_not_set_source_preference(self) -> None:
        """
        Keep the source default independent even when first parsed in literal order.
        """
        extension = t.TransformedExtension('t-de-latn-de', canonicalize=False)
        source = extension.source
        self.assertEqual(str(source), 'de-DE')
        self.assertEqual(str(extension), 't-de-latn-de')
        source.canonicalize = False
        extension.canonicalize = True
        self.assertEqual(str(extension), 't-de-de')
        self.assertEqual(str(source), 'de-Latn-DE')

    def test_invalid_rendering_rejects_both_modes(self) -> None:
        """
        Reject invalid tags, extensions and transformed sources in either mode.
        """
        for item in (
            LanguageTag('en-x'),
            t.TransformedExtension('t-!'),
            TransformedLanguageTag('en-x-private'),
        ):
            with self.subTest(kind=type(item).__name__):
                with self.assertRaises(ValueError):
                    str(item)
                item.canonicalize = False
                with self.assertRaises(ValueError):
                    str(item)

    def test_component_input_preserves_order_without_canonicalization(self) -> None:
        tag = LanguageTag(
            language='en',
            extensions=[
                ('t', 'x0-foo-m0-names'),
            ],
            canonicalize=False,
        )
        self.assertEqual(str(tag), 'en-t-x0-foo-m0-names')
        self.assertEqual(str(LanguageTag('en-t-de')), 'en-t-de')

    def test_bundled_values_and_wire_compatible_aliases(self) -> None:
        for key in t.allowed_keys().values():
            for value in key._allowed.values():
                if value.code.isupper():
                    continue
                for code in (value.code, *value._alias):
                    with self.subTest(key=key.code, code=code):
                        extension = t.TransformedExtension(f't-{key.code}-{code}')
                        self.assertEqual(
                            extension.is_valid, bool(t._VALUE.fullmatch(code))
                        )
                        if extension.is_valid:
                            self.assertEqual(
                                str(extension),
                                f't-{key.code}-{value._preferred or value.code}',
                            )

    def test_syntax_and_registration_failures(self) -> None:
        cases = (
            ('t', False),
            ('t-m0', False),
            ('t-m0-ab', False),
            ('t-m0-names-M0-ungegn', False),
            ('t-de-1901-1901', False),
            ('t-de_DE', False),
            ('t-dé', False),
            ('t-i-klingon', False),
            ('t-de-x-private', False),
            ('t-z0-abc', True),
            ('t-m0-abc', True),
            ('t-de-m0-names-ungegn', True),
        )
        for value, well_formed in cases:
            with self.subTest(value=value):
                extension = t.TransformedExtension(value)
                self.assertEqual(extension.is_well_formed, well_formed)
                self.assertFalse(extension.is_valid)
        self.assertFalse(LanguageTag('en-t-de-t-fr').is_valid)
        self.assertFalse(LanguageTag('en-t-z0-abc').is_valid)

    def test_mapping_access(self) -> None:
        extension = t.TransformedExtension('t-de-m0-names-x0-foo-bar')
        self.assertEqual(extension['m0'].code, 'names')
        self.assertEqual(extension['m0'].code_canonical, 'prprname')
        self.assertEqual(tuple(value.code for value in extension['x0']), ('foo-bar',))
        self.assertIsNone(extension['x0'][0].reference)
        self.assertIsNone(extension['s0'])
        self.assertNotIn('s0', extension)
        self.assertEqual(len(extension), 2)
        self.assertFalse(t.TransformedExtension('').is_well_formed)
        with self.assertRaises(ValueError):
            t.TransformedExtension('t-m0-abc')['m0']

    def test_unexpected_files_and_bad_snapshots_fail(self) -> None:
        dataset = next(item for item in data.DATASETS if item.name == 'cldr-transform')

        def fetch(url: str) -> bytes:
            return json.dumps([dict(name='test_new.xml')]).encode()

        with self.assertRaisesRegex(ValueError, 'test_new.xml'):
            dataset.load(fetch)
        with self.assertRaises(ValueError):
            t.read_snapshot(b'<ldmlBCP47/>')
