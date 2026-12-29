"""
Check whole-tag rendering and original components against the bundled IANA data.
"""

from subprocess import run
from sys import executable
from textwrap import dedent
from unittest import TestCase
from unittest.mock import patch

from rfc5646.subtag import iana
from rfc5646.subtag import whole_tag


class WholeTagRegistryTests(TestCase):
    """
    Verify lazy indexes and shared records across registry entry points.
    """

    def test_collections_load_independently(self) -> None:
        """
        Check cold imports and first access in a fresh interpreter.
        """
        program = dedent(
            """
            import sys
            from rfc5646.subtag import _registry
            from rfc5646.subtag import whole_tag

            whole_tag.GrandfatheredTag('I-Klingon')
            whole_tag.RedundantTag('ZH-hant')
            assert whole_tag.get_whole_tag('i-Klingon') is None
            assert 'rfc5646.subtag.iana' not in sys.modules
            from rfc5646.subtag import iana

            registry = iana.IanaSubtagRegistry()
            assert _registry._load_bundled_registry.cache_info().currsize == 0
            assert '_entries' not in vars(registry.grandfathered)
            assert '_entries' not in vars(registry.redundant)
            assert whole_tag.get_whole_tag('I-KLINGON').tag == 'i-klingon'
            assert '_entries' not in vars(registry.redundant)
            assert registry.redundant['zh-hant'].tag == 'zh-Hant'
            """
        )
        run(
            [
                executable,
                '-B',
                '-c',
                program,
            ],
            check=True,
        )

    def test_registries_share_whole_tag_records(self) -> None:
        """
        Resolve every registration to the same typed record across lookups.
        """
        first = iana.IanaSubtagRegistry()
        second = iana.IanaSubtagRegistry()
        self.assertIs(iana.GRANDFATHERED, whole_tag.GRANDFATHERED)
        self.assertIs(iana.REDUNDANT, whole_tag.REDUNDANT)
        for records, entry_type in (
            (whole_tag.GRANDFATHERED, whole_tag.GrandfatheredTag),
            (whole_tag.REDUNDANT, whole_tag.RedundantTag),
        ):
            self.assertIs(getattr(first, entry_type.type), records)
            self.assertIs(getattr(second, entry_type.type), records)
            for code, record in records.items():
                with self.subTest(code=code):
                    self.assertIsInstance(record, whole_tag.WholeTag)
                    self.assertIsInstance(record, entry_type)
                    self.assertEqual(record.tag, code)
                    self.assertIs(records[code.swapcase()], record)
                    self.assertIs(whole_tag.get_whole_tag(code.swapcase()), record)

    def test_candidates_preserve_spelling_without_copying_metadata(self) -> None:
        """
        Keep each candidate separate from its authoritative registration.
        """
        for records, entry_type in (
            (whole_tag.GRANDFATHERED, whole_tag.GrandfatheredTag),
            (whole_tag.REDUNDANT, whole_tag.RedundantTag),
        ):
            for code, record in records.items():
                with self.subTest(code=code):
                    spelling = code.swapcase()
                    candidate = entry_type(spelling)
                    self.assertEqual(candidate.code, spelling)
                    self.assertEqual(candidate.tag, spelling)
                    self.assertEqual(candidate.descriptions, ())
                    self.assertIsNone(candidate.added)
                    self.assertIsNone(candidate.preferred_value)
                    self.assertIsNot(candidate, record)
                    self.assertIs(whole_tag.get_whole_tag(candidate.code), record)
                    self.assertTrue(record.descriptions)

    def test_candidates_without_exact_registrations(self) -> None:
        """
        Accept arbitrary spellings without normalizing them into matches.
        """
        for code in (
            '',
            'i--klingon',
            'i-Klingon',
            'i-klingon ',
            'en-US',
            'x-private',
            'art-lojban-x-extra',
            'zh-Hant-x-extra',
        ):
            with self.subTest(code=code):
                self.assertEqual(whole_tag.GrandfatheredTag(code).tag, code)
                self.assertEqual(whole_tag.RedundantTag(code).tag, code)
                self.assertIsNone(whole_tag.get_whole_tag(code))


class WholeTagBaselineTests(TestCase):
    """
    Exercise every whole registration before and after canonicalization.
    """

    def test_grandfathered_registrations(self) -> None:
        """
        Preserve current primary language access except for the i- registrations.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['grandfathered']
        self.assertEqual(len(records), 26)
        self.assertEqual(set(whole_tag.GRANDFATHERED), set(records))
        for source, fields in records.items():
            primary = source.partition('-')[0]
            language = None
            if primary != 'i':
                language = iana.LANGUAGES[primary]
            canonical = iana.registry_value(fields, 'Preferred-Value') or source
            for form, tag in (
                ('uppercase', iana.LanguageTag(source.upper())),
                ('mixed case', iana.LanguageTag(source.swapcase())),
                ('keyword', iana.LanguageTag(grandfathered=source.swapcase())),
            ):
                for canonicalize, expected in (
                    (False, source),
                    (True, canonical),
                ):
                    with self.subTest(
                        source=source, form=form, canonicalize=canonicalize
                    ):
                        tag.canonicalize = canonicalize
                        self.assertTrue(tag.is_valid)
                        self.assertEqual(str(tag), expected)
                        self.assertIs(tag.language, language)
                        self.assertIsNone(tag.script)
                        self.assertIsNone(tag.region)
                        self.assertFalse(tag.variants)
                        self.assertFalse(tag.extensions)
                        self.assertFalse(tag.private_use)

    def test_redundant_registrations(self) -> None:
        """
        Retain original components after replacement or script suppression.
        """
        registry = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        records = registry['redundant']
        self.assertEqual(len(records), 67)
        self.assertEqual(set(whole_tag.REDUNDANT), set(records))
        for source, fields in records.items():
            primary, *parts = source.split('-')
            script = next((part for part in parts if part in registry['script']), '')
            region = next((part for part in parts if part in registry['region']), '')
            variants = [part for part in parts if part in registry['variant']]
            canonical = iana.registry_value(fields, 'Preferred-Value') or source
            # bs-Latn is the only registration shortened by script suppression.
            if source == 'bs-Latn':
                canonical = 'bs'
            tag = iana.LanguageTag(source.swapcase())
            for canonicalize, expected in (
                (False, source),
                (True, canonical),
            ):
                with self.subTest(source=source, canonicalize=canonicalize):
                    tag.canonicalize = canonicalize
                    self.assertTrue(tag.is_valid)
                    self.assertEqual(str(tag), expected)
                    self.assertIs(tag.language, iana.LANGUAGES[primary])
                    self.assertIs(tag.script, iana.SCRIPTS.get(script))
                    self.assertIs(tag.region, iana.REGIONS.get(region))
                    if canonicalize and not fields.get('Preferred-Value'):
                        self.assertIs(iana.LanguageTag(str(tag)).language, tag.language)
                    self.assertEqual(list(tag.variants), variants)
                    self.assertFalse(tag.extensions)
                    self.assertFalse(tag.private_use)

    def test_grandfathered_tag_assembled_from_separate_components(self) -> None:
        """
        Preserve an explicit language when the assembled tag is grandfathered.
        """
        variants = [
            'lojban',
        ]
        tag = iana.LanguageTag(language='ART', variants=variants)
        self.assertTrue(tag.is_valid)
        self.assertEqual(str(tag), 'jbo')
        self.assertIs(tag.language, iana.LANGUAGES['art'])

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


class WholeTagReplacementTests(TestCase):
    """
    Check component changes introduced by whole-tag preferred values.
    """

    def test_whole_tag_replacements_change_region(self) -> None:
        """
        Use the replacement's region for rendering only.
        """
        tag = iana.LanguageTag('en-GB-oed')
        self.assertEqual(str(tag), 'en-GB-oxendict')
        self.assertIsNone(tag.region)
        self.assertIs(iana.LanguageTag(str(tag)).region, iana.REGIONS['GB'])

        tag = iana.LanguageTag(language='sgn', region='us')
        self.assertEqual(str(tag), 'ase')
        self.assertIsNone(iana.LanguageTag(str(tag)).region)
        self.assertIs(tag.region, iana.REGIONS['US'])
        tag.canonicalize = False
        self.assertEqual(str(tag), 'sgn-US')

        replacements = {
            'en-us': whole_tag.RedundantTag('en-US', (), None, preferred_value='en-BU'),
        }
        with patch.object(whole_tag, 'REDUNDANT', replacements):
            tag = iana.LanguageTag('en-US')
            self.assertEqual(str(tag), 'en-MM')
            self.assertIs(tag.region, iana.REGIONS['US'])
            self.assertIs(iana.LanguageTag(str(tag)).region, iana.REGIONS['MM'])

    def test_whole_tag_replacements_change_script(self) -> None:
        """
        Use the replacement's script for rendering without altering the input.
        """
        for source, target in (
            ('zh-cmn-Hans', 'cmn-Hans'),
            ('zh-cmn-Hant', 'cmn-Hant'),
        ):
            self.assertEqual(str(iana.LanguageTag(source)), target)

        for source, target, original in (
            ('sr-RS', 'sr-Cyrl-RS', None),
            ('sr-Latn', 'sr', iana.SCRIPTS['Latn']),
            ('sr-Cyrl', 'sr-Latn', iana.SCRIPTS['Cyrl']),
        ):
            replacements = {
                source.lower(): whole_tag.RedundantTag(
                    source, (), None, preferred_value=target
                ),
            }
            with (
                self.subTest(source=source),
                patch.object(whole_tag, 'REDUNDANT', replacements),
            ):
                tag = iana.LanguageTag(source)
                self.assertEqual(str(tag), target)
                self.assertIs(tag.script, original)
                tag.canonicalize = False
                self.assertEqual(str(tag), source)

    def test_whole_tag_replacement_uses_the_replacement_private_use(self) -> None:
        """
        Render a replacement suffix or private-use-only target without caching it
        on the original tag.
        """
        for target in (
            'en-X-New-X-New',
            'X-New-X-New',
        ):
            replacements = {
                'sr-rs': whole_tag.RedundantTag(
                    'sr-RS', (), None, preferred_value=target
                ),
            }
            with (
                self.subTest(target=target),
                patch.object(whole_tag, 'REDUNDANT', replacements),
            ):
                tag = iana.LanguageTag('sr-RS')
                original = tag.private_use
                self.assertEqual(str(tag), target.lower())
                self.assertIs(tag.private_use, original)
                self.assertFalse(original)
                tag.canonicalize = False
                self.assertEqual(str(tag), 'sr-RS')

    def test_rejects_invalid_private_use_only_replacements(self) -> None:
        """
        Validate a preferred private-use tag before rendering its collection.
        """
        for target in (
            'x',
            'X-one--two',
            'x-123456789',
        ):
            replacements = {
                'sr-rs': whole_tag.RedundantTag(
                    'sr-RS', (), None, preferred_value=target
                ),
            }
            with (
                self.subTest(target=target),
                patch.object(whole_tag, 'REDUNDANT', replacements),
            ):
                tag = iana.LanguageTag('sr-RS')
                with self.assertRaises(ValueError):
                    str(tag)
                tag.canonicalize = False
                self.assertEqual(str(tag), 'sr-RS')
