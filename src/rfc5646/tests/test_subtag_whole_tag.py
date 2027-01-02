"""
Check whole-tag rendering and original components against the bundled IANA data.
"""

import re
from pathlib import Path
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

            assert whole_tag.GrandfatheredTag('I-Klingon').is_irregular
            assert whole_tag.GrandfatheredTag('ART-lojban').is_regular
            assert whole_tag.GrandfatheredTag('en-GB-oed').is_well_formed
            assert not whole_tag.GrandfatheredTag('i-unknown').is_valid
            assert whole_tag.RedundantTag('ZH-hant').is_well_formed
            assert whole_tag.RedundantTag('de-1901-u-kn-x-test').is_well_formed
            assert not whole_tag.RedundantTag('x-private').is_valid
            assert whole_tag.get_whole_tag('i-Klingon') is None
            assert 'rfc5646.subtag.iana' not in sys.modules
            from rfc5646.subtag import iana

            registry = iana.IanaSubtagRegistry()
            tag = iana.LanguageTag('I-KLINGON')
            assembled = iana.LanguageTag(language='zh', script='Hant')
            assert _registry._load_bundled_registry.cache_info().currsize == 0
            assert '_entries' not in vars(registry.grandfathered)
            assert '_entries' not in vars(registry.redundant)
            original = tag.whole_tag
            assert original.tag == 'i-klingon'
            assert whole_tag.get_whole_tag('i-Klingon') is original
            assert registry.grandfathered['i-klingon'] is original
            assert '_entries' not in vars(registry.redundant)
            redundant = assembled.whole_tag
            assert registry.redundant['zh-hant'] is redundant
            assert iana.LanguageTag('ZH-hant').whole_tag is redundant
            assert tag.whole_tag is original
            assert assembled.whole_tag is redundant
            assert _registry._load_bundled_registry.cache_info().misses == 1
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

    def test_private_use_skips_whole_tag_lookup(self) -> None:
        """
        Reject private-use-only inputs without consulting either collection.
        """
        with patch.object(
            iana.RegistryCollection, '__getitem__', side_effect=AssertionError
        ):
            for code in (
                'x',
                'X-private',
                'x-i-klingon',
                'X-zh-Hant',
            ):
                with self.subTest(code=code):
                    self.assertIsNone(whole_tag.get_whole_tag(code))
                    for candidate in (
                        whole_tag.GrandfatheredTag(code),
                        whole_tag.RedundantTag(code),
                    ):
                        self.assertFalse(candidate.is_valid)
                        with self.assertRaises(ValueError):
                            str(candidate)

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


class GrandfatheredTagTests(TestCase):
    """
    Compare syntax with the RFC grammar independently of registry membership.
    """

    def test_classification_matches_rfc_productions(self) -> None:
        """
        Read the quoted alternatives in section 2.1 across the page break.
        """
        root = Path(__file__).resolve().parents[3]
        rfc = (root / 'docs/reference/rfc5646.txt').read_text(encoding='utf-8')
        _, irregular, regular, _ = re.split(
            r'^ +(?:irregular|regular|alphanum) +=', rfc, flags=re.MULTILINE
        )
        irregular_codes = re.findall(r'"([a-zA-Z-]+)"', irregular)
        regular_codes = re.findall(r'"([a-zA-Z-]+)"', regular)
        self.assertEqual(len(irregular_codes), 17)
        self.assertEqual(len(regular_codes), 9)
        self.assertEqual(
            set(irregular_codes + regular_codes), set(whole_tag.GRANDFATHERED)
        )
        for code in irregular_codes + regular_codes:
            for tag in (
                whole_tag.GrandfatheredTag(code.swapcase()),
                whole_tag.GRANDFATHERED[code],
            ):
                with self.subTest(code=tag.code):
                    self.assertEqual(tag.is_regular, code in regular_codes)
                    self.assertEqual(tag.is_irregular, code in irregular_codes)
                    self.assertTrue(tag.is_well_formed)
                    self.assertTrue(tag.is_valid)

    def test_unknown_identifiers_match_neither_production(self) -> None:
        """
        Reject ordinary tags, partial matches and non-ASCII lookalikes.
        """
        for code in (
            '',
            'en-US',
            'zh-Hant',
            'i-unknown',
            'i-Klingon',
            'art-lojban-x-extra',
            'en-GB-oed ',
            'sgn-BE',
        ):
            with self.subTest(code=code):
                tag = whole_tag.GrandfatheredTag(code)
                self.assertFalse(tag.is_regular)
                self.assertFalse(tag.is_irregular)
                self.assertFalse(tag.is_well_formed)
                self.assertFalse(tag.is_valid)

    def test_validity_requires_grandfathered_membership(self) -> None:
        """
        Keep classification when a deprecated registration is missing.
        """
        tag = whole_tag.GRANDFATHERED['i-klingon']
        self.assertIsNotNone(tag.deprecated)
        self.assertTrue(tag.is_valid)
        with patch.object(whole_tag, 'GRANDFATHERED', {}):
            self.assertTrue(tag.is_irregular)
            self.assertTrue(tag.is_well_formed)
            self.assertFalse(tag.is_valid)


class RedundantTagTests(TestCase):
    """
    Distinguish ordinary tag syntax, component validity and redundant registration.
    """

    def test_redundant_rendering_before_language_tag_import(self) -> None:
        """
        Resolve redundant records first without building the grandfathered index.
        """
        program = dedent(
            """
            import sys
            from rfc5646.subtag import whole_tag

            record = whole_tag.get_whole_tag('BS-latn')
            assert str(record) == 'bs'
            assert '_entries' not in vars(whole_tag.GRANDFATHERED)
            for code, entry in whole_tag.REDUNDANT.items():
                assert entry.is_valid
                assert str(whole_tag.RedundantTag(code.swapcase())) == str(entry)
            assert 'rfc5646.subtag.iana' not in sys.modules
            from rfc5646.subtag.iana import LanguageTag

            assert LanguageTag('bs-Latn').whole_tag is record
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

    def test_all_redundant_registrations_have_valid_components(self) -> None:
        """
        Check original records and mixed-case candidates, including deprecated tags.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['redundant']
        self.assertEqual(len(records), 67)
        for code in records:
            for tag in (
                whole_tag.REDUNDANT[code],
                whole_tag.RedundantTag(code.swapcase()),
            ):
                with self.subTest(code=tag.code):
                    self.assertTrue(tag.is_well_formed)
                    self.assertTrue(tag.is_valid)

    def test_ordinary_validity_does_not_imply_redundant_registration(self) -> None:
        """
        Distinguish ordinary tags and suppressible scripts from redundant tags.
        """
        for code in (
            'en-US',
            'en-Latn',
            'zh-Hant-x-extra',
            'de-Latn-DE-1901-u-kn-x-test',
        ):
            with self.subTest(code=code):
                self.assertTrue(iana.LanguageTag(code).is_valid)
                candidate = whole_tag.RedundantTag(code)
                self.assertTrue(candidate.is_well_formed)
                self.assertFalse(candidate.is_valid)

    def test_redundant_syntax_requires_a_complete_langtag(self) -> None:
        """
        Exclude other grammar branches and out-of-order or malformed fields.
        """
        for code in (
            '',
            'x-private',
            'en-GB-oed',
            'i-klingon',
            'Ko-KR',
            'en--US',
            'en-US-Latn',
            'abcd-abc',
            'zh-aaa-bbb-ccc-ddd',
            'en-u',
            'en-x',
            'en-x-123456789',
        ):
            with self.subTest(code=code):
                tag = whole_tag.RedundantTag(code)
                self.assertFalse(tag.is_well_formed)
                self.assertFalse(tag.is_valid)

    def test_registration_cannot_override_invalid_components(self) -> None:
        """
        Match the ABNF but fail registration, prefix, uniqueness or extension checks.
        """
        for code in (
            'abcdefgh',
            'en-yue',
            'zh-aaa-bbb-ccc',
            'en-Abcd',
            'en-199',
            'en-rozaj',
            'sl-rozaj-ROZAJ',
            'en-a-value',
            'en-u-kn-U-kn',
            'en-u-rg-000zzzz',
        ):
            tag = whole_tag.RedundantTag(code)
            records = {
                code: tag,
            }
            with self.subTest(code=code), patch.object(whole_tag, 'REDUNDANT', records):
                self.assertTrue(tag.is_well_formed)
                self.assertFalse(tag.is_valid)
                self.assertFalse(iana.LanguageTag(code).is_valid)

    def test_regular_grandfathered_syntax_has_no_validation_shortcut(self) -> None:
        """
        Require ordinary variant validity even for a grandfathered spelling.
        """
        tag = whole_tag.RedundantTag('art-lojban')
        self.assertTrue(tag.is_well_formed)
        self.assertTrue(iana.LanguageTag(tag.code).is_valid)
        records = {
            tag.code: tag,
        }
        with patch.object(whole_tag, 'REDUNDANT', records):
            self.assertFalse(tag.is_valid)


class LanguageTagRegistrationTests(TestCase):
    """
    Inspect original whole-tag registrations independently of rendering.
    """

    def test_registration_properties_are_read_only(self) -> None:
        """
        Prevent callers from replacing the record or its classification.
        """
        tag = iana.LanguageTag('i-klingon')
        for name in (
            'whole_tag',
            'is_grandfathered',
            'is_redundant',
        ):
            with self.subTest(name=name):
                with self.assertRaises(AttributeError):
                    setattr(tag, name, None)
                with self.assertRaises(AttributeError):
                    delattr(tag, name)

    def test_unregistered_and_misplaced_inputs_have_no_record(self) -> None:
        """
        Exclude partial matches, script suppression and misplaced components.
        """
        for tag in (
            iana.LanguageTag(''),
            iana.LanguageTag('en-US'),
            iana.LanguageTag('en-Latn'),
            iana.LanguageTag('i-Klingon'),
            iana.LanguageTag('art-lojban-x-extra'),
            iana.LanguageTag('zh-Hant-x-extra'),
            iana.LanguageTag(language='zh', region='Hant'),
            iana.LanguageTag(language='sgn-US'),
            iana.LanguageTag(language='art', variants=('lojban',)),
        ):
            with self.subTest(tag=tag):
                self.assertIsNone(tag.whole_tag)
                self.assertFalse(tag.is_grandfathered)
                self.assertFalse(tag.is_redundant)

    def test_assembled_registration_requires_valid_components(self) -> None:
        """
        Require an extended language to match its declared primary language.
        """
        records = {
            'en-yue': whole_tag.RedundantTag('en-yue'),
        }
        with patch.object(whole_tag, 'REDUNDANT', records):
            tag = iana.LanguageTag(language='en', extlang='yue')
            self.assertFalse(tag.is_valid)
            self.assertIsNone(tag.whole_tag)
            self.assertFalse(tag.is_redundant)

    def test_assembled_redundant_tags_share_the_original_record(self) -> None:
        """
        Resolve all redundant registrations assembled from their individual fields.
        """
        registry = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        for code in registry['redundant']:
            primary, *parts = code.split('-')
            tag = iana.LanguageTag(
                language=primary.upper(),
                extlang=next(
                    (part for part in parts if part in registry['extlang']), None
                ),
                script=next(
                    (part for part in parts if part in registry['script']), None
                ),
                region=next(
                    (part for part in parts if part in registry['region']), None
                ),
                variants=[part for part in parts if part in registry['variant']],
            )
            with self.subTest(code=code):
                self.assertTrue(tag.is_valid)
                self.assertIs(tag.whole_tag, whole_tag.REDUNDANT[code])
                self.assertTrue(tag.is_redundant)
                self.assertFalse(tag.is_grandfathered)
                self.assertEqual(str(tag), str(iana.LanguageTag(code)))
                tag.canonicalize = False
                self.assertEqual(str(tag), code)
                self.assertIs(tag.whole_tag, whole_tag.REDUNDANT[code])


class WholeTagBaselineTests(TestCase):
    """
    Exercise every whole registration before and after canonicalization.
    """

    def test_grandfathered_registrations(self) -> None:
        """
        Render complete grandfathered tags without changing their registrations.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['grandfathered']
        self.assertEqual(len(records), 26)
        self.assertEqual(set(whole_tag.GRANDFATHERED), set(records))
        for source, fields in records.items():
            canonical = iana.registry_value(fields, 'Preferred-Value') or source
            for form, tag in (
                ('uppercase', iana.LanguageTag(source.upper())),
                ('mixed case', iana.LanguageTag(source.swapcase())),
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
                        self.assertIs(tag.whole_tag, whole_tag.GRANDFATHERED[source])
                        self.assertTrue(tag.is_grandfathered)
                        self.assertFalse(tag.is_redundant)
                        self.assertIsNone(tag.script)
                        self.assertIsNone(tag.region)
                        self.assertFalse(tag.variants)
                        self.assertFalse(tag.extensions)
                        self.assertFalse(tag.private_use)

    def test_grandfathered_tags_have_no_primary_language(self) -> None:
        """
        Keep every complete grandfathered tag atomic in both rendering modes.
        """
        for code in whole_tag.GRANDFATHERED:
            tag = iana.LanguageTag(code.swapcase())
            for canonicalize in (
                False,
                True,
            ):
                with self.subTest(code=code, canonicalize=canonicalize):
                    tag.canonicalize = canonicalize
                    self.assertIsNone(tag.language)

    def test_rejects_grandfathered_keyword(self) -> None:
        """
        Require the ordinary complete-tag constructor for grandfathered tags.
        """
        with self.assertRaises(TypeError):
            iana.LanguageTag(grandfathered='i-klingon')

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
                    self.assertIs(tag.whole_tag, whole_tag.REDUNDANT[source])
                    self.assertFalse(tag.is_grandfathered)
                    self.assertTrue(tag.is_redundant)
                    self.assertIs(tag.language, iana.LANGUAGES[primary])
                    self.assertIs(tag.script, iana.SCRIPTS.get(script))
                    self.assertIs(tag.region, iana.REGIONS.get(region))
                    if canonicalize and not fields.get('Preferred-Value'):
                        self.assertIs(iana.LanguageTag(str(tag)).language, tag.language)
                    self.assertEqual(list(tag.variants), variants)
                    self.assertFalse(tag.extensions)
                    self.assertFalse(tag.private_use)

    def test_explicit_components_cannot_claim_grandfathered_validity(self) -> None:
        """
        Validate variant and extended language codes in their declared roles.
        """
        variants = [
            'lojban',
        ]
        for code, tag in (
            ('art-lojban', iana.LanguageTag(language='art', variants=variants)),
            ('no-bok', iana.LanguageTag(language='no', extlang='bok')),
        ):
            with self.subTest(code=code):
                self.assertTrue(iana.LanguageTag(code).is_valid)
                self.assertIsNone(tag.whole_tag)
                self.assertFalse(tag.is_grandfathered)
                self.assertIs(tag.language, iana.LANGUAGES[code.partition('-')[0]])
                self.assertFalse(tag.is_valid)
            for canonicalize in (
                False,
                True,
            ):
                with self.subTest(code=code, canonicalize=canonicalize):
                    tag.canonicalize = canonicalize
                    with self.assertRaises(ValueError):
                        str(tag)

    def test_explicit_variant_remains_inspectable(self) -> None:
        """
        Expose lojban only when explicitly supplied as a variant.
        """
        complete = iana.LanguageTag('art-lojban')
        self.assertTrue(complete.is_valid)
        self.assertFalse(complete.variants)
        self.assertTrue(complete.variants.is_well_formed)
        self.assertTrue(complete.variants.is_valid)
        self.assertEqual(str(complete.variants), '')
        self.assertEqual(str(complete), 'jbo')

        variants = [
            'lojban',
        ]
        assembled = iana.LanguageTag(language='art', variants=variants)
        self.assertEqual(list(assembled.variants), variants)
        self.assertTrue(assembled.variants.is_well_formed)
        self.assertFalse(assembled.variants.is_valid)
        self.assertFalse(assembled.variants['lojban'].is_valid)


class WholeTagRenderingTests(TestCase):
    """
    Require the same canonical spelling from candidates, records and complete tags.
    """

    def test_canonical_rendering_matches_every_complete_tag(self) -> None:
        """
        Compare both concrete types with the independently checked tag baseline.
        """
        for records, entry_type in (
            (whole_tag.GRANDFATHERED, whole_tag.GrandfatheredTag),
            (whole_tag.REDUNDANT, whole_tag.RedundantTag),
        ):
            for code, record in records.items():
                expected = str(iana.LanguageTag(code))
                for tag in (
                    record,
                    entry_type(code.swapcase()),
                ):
                    with self.subTest(code=tag.code):
                        original = tag.code
                        self.assertEqual(str(tag), expected)
                        self.assertEqual(tag.code, original)
                        self.assertIs(whole_tag.get_whole_tag(original), record)

    def test_rendering_uses_registered_metadata(self) -> None:
        """
        Ignore candidate overrides for replacements and unchanged registrations.
        """
        for entry_type, code, expected in (
            (whole_tag.GrandfatheredTag, 'EN-gb-OED', 'en-GB-oxendict'),
            (whole_tag.GrandfatheredTag, 'I-DEFAULT', 'i-default'),
            (whole_tag.RedundantTag, 'SGN-us', 'ase'),
            (whole_tag.RedundantTag, 'BS-lATN', 'bs'),
        ):
            with self.subTest(code=code):
                candidate = entry_type(code, preferred_value='fr')
                self.assertEqual(str(candidate), expected)
                self.assertEqual(candidate.preferred_value, 'fr')

    def test_invalid_candidates_cannot_render(self) -> None:
        """
        Reject malformed, unregistered and wrong-type candidates before replacement.
        """
        for candidate in (
            whole_tag.GrandfatheredTag('i-unknown'),
            whole_tag.GrandfatheredTag('i-Klingon'),
            whole_tag.GrandfatheredTag('sgn-US'),
            whole_tag.RedundantTag('en--US'),
            whole_tag.RedundantTag('en-US'),
            whole_tag.RedundantTag('art-lojban'),
            whole_tag.RedundantTag('x-private'),
        ):
            with self.subTest(code=candidate.code), self.assertRaises(ValueError):
                str(candidate)


class WholeTagReplacementTests(TestCase):
    """
    Check component changes introduced by whole-tag preferred values.
    """

    def _redundant_registry(
        self, replacements: dict[str, str]
    ) -> iana.RegistryCollection[whole_tag.RedundantTag]:
        """
        Keep normal case-insensitive lookup for synthetic replacement chains.

        Args:
            replacements: Registered identifiers and their immediate targets.

        Returns:
            A collection containing only the supplied redundant registrations.
        """
        registry: iana.Registry = {
            'redundant': {},
        }
        for code, target in replacements.items():
            registry['redundant'][code] = {
                'Description': [
                    code,
                ],
                'Preferred-Value': [
                    target,
                ],
            }
        return iana.RegistryCollection(lambda: registry, whole_tag.RedundantTag)

    def test_longer_tags_do_not_inherit_whole_tag_replacements(self) -> None:
        """
        Keep the registered prefix when extra components prevent an exact match.
        """
        for code in (
            'sgn-US-x-extra',
            'sgn-US-u-kn',
        ):
            tag = iana.LanguageTag(code.swapcase())
            for canonicalize in (
                False,
                True,
            ):
                with self.subTest(code=code, canonicalize=canonicalize):
                    tag.canonicalize = canonicalize
                    self.assertEqual(str(tag), code)
                    self.assertIsNone(tag.whole_tag)
                    self.assertIs(tag.region, iana.REGIONS['US'])

    def test_whole_tag_chain_precedes_subtag_replacement(self) -> None:
        """
        Follow the whole-tag chain without first converting BU to MM.
        """
        replacements = {
            'en-BU': 'sgn-US',
            'sgn-US': 'i-klingon',
        }
        records = self._redundant_registry(replacements)
        original = records['en-BU']
        with patch.object(whole_tag, 'REDUNDANT', records):
            tag = iana.LanguageTag('en-bu')
            self.assertEqual(str(tag), 'tlh')
            self.assertIs(tag.whole_tag, original)
            self.assertIs(tag.region, iana.REGIONS['BU'])
            tag.canonicalize = False
            self.assertEqual(str(tag), 'en-BU')
            self.assertIs(tag.whole_tag, original)
            self.assertEqual(str(whole_tag.RedundantTag('en-bu')), 'tlh')

    def test_cycles_affect_only_canonical_rendering(self) -> None:
        """
        Reject self-references and longer cycles regardless of casing.
        """
        for target in (
            'SGN-US',
            'i-klingon',
        ):
            replacements = {
                'sgn-US': target,
            }
            grandfathered = {
                'i-klingon': whole_tag.GrandfatheredTag(
                    'i-klingon', preferred_value='Sgn-Us'
                ),
            }
            with (
                patch.object(
                    whole_tag, 'REDUNDANT', self._redundant_registry(replacements)
                ),
                patch.object(whole_tag, 'GRANDFATHERED', grandfathered),
            ):
                tag = iana.LanguageTag('sgn-us', canonicalize=False)
                self.assertEqual(str(tag), 'sgn-US')
                tag.canonicalize = True
                for candidate in (
                    tag,
                    whole_tag.RedundantTag('sgn-us'),
                    whole_tag.GrandfatheredTag('i-klingon'),
                ):
                    with (
                        self.subTest(target=target, kind=type(candidate).__name__),
                        self.assertRaises(ValueError),
                    ):
                        str(candidate)

    def test_invalid_replacements_cannot_be_normalized_into_valid_tags(self) -> None:
        """
        Validate targets before case folding, extlang promotion or another hop.
        """
        for target in (
            'en--US',
            'i-Klingon',
            'en-yue',
            'en-rozaj',
        ):
            replacements = {
                'sgn-US': target,
                'en-rozaj': 'fr',
            }
            records = self._redundant_registry(replacements)
            with patch.object(whole_tag, 'REDUNDANT', records):
                tag = iana.LanguageTag('sgn-us', canonicalize=False)
                self.assertEqual(str(tag), 'sgn-US')
                tag.canonicalize = True
                for candidate in (
                    tag,
                    whole_tag.RedundantTag('sgn-us'),
                ):
                    with (
                        self.subTest(target=target, kind=type(candidate).__name__),
                        self.assertRaises(ValueError),
                    ):
                        str(candidate)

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
