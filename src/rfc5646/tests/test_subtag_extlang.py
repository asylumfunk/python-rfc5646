"""
Test extended language registrations and their use in language tags.
"""

from dataclasses import replace
from datetime import date
from itertools import product
from string import ascii_letters
from string import ascii_lowercase
from subprocess import run
from sys import executable
from textwrap import dedent
from unittest import TestCase
from unittest.mock import patch

from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.language.common import LanguageCollection
from rfc5646.subtag import extlang
from rfc5646.subtag import iana
from rfc5646.subtag import language
from rfc5646.subtag import variant
from rfc5646.subtag import whole_tag
from rfc5646.subtag.extension.t import TransformedLanguageTag


class ExtlangSyntaxTests(TestCase):
    """
    Compare extended language syntax and registration with the IANA snapshot.
    """

    def test_all_three_letter_codes_against_bundled_snapshot(self) -> None:
        """
        Check all 17,576 identifiers independently of primary language status.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['extlang']
        for letters in product(ascii_lowercase, repeat=3):
            code = ''.join(letters)
            with self.subTest(code=code):
                for spelling in (
                    code,
                    code.upper(),
                    code.capitalize(),
                ):
                    candidate = extlang.ExtlangSubtag(spelling)
                    self.assertTrue(candidate.is_well_formed, spelling)
                    self.assertEqual(candidate.is_valid, code in records, spelling)

    def test_only_ascii_letters_are_allowed_in_each_position(self) -> None:
        """
        Substitute every ASCII character at each position of a registered code.
        """
        for position in range(3):
            for character in map(chr, range(128)):
                code = 'cmn'[:position] + character + 'cmn'[position + 1 :]
                with self.subTest(code=code):
                    candidate = extlang.ExtlangSubtag(code)
                    self.assertEqual(
                        candidate.is_well_formed, character in ascii_letters
                    )
                    if character not in ascii_letters:
                        self.assertFalse(candidate.is_valid)

    def test_invalid_lengths_and_unicode_lookalikes(self) -> None:
        """
        Reject extra characters and non-ASCII letters before case conversion.
        """
        for code in (
            '',
            'c',
            'cm',
            'cmnn',
            'cmn-yue',
            ' cmn',
            'cmn\n',
            'Kgi',  # Lowercasing would produce the registered code kgi.
            'İse',
            'ıse',
            'aſe',
            'сmn',  # Cyrillic small letter es.
            'ｃｍｎ',
            'cén',
        ):
            with self.subTest(code=code):
                candidate = extlang.ExtlangSubtag(code)
                self.assertFalse(candidate.is_well_formed)
                self.assertFalse(candidate.is_valid)

    def test_all_extended_language_registrations_match_snapshot_metadata(self) -> None:
        """
        Verify each record, including deprecated entries and optional fields.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['extlang']
        self.assertEqual(len(records), 259)
        self.assertEqual(set(extlang.EXTLANGS), set(records))
        for code, fields in records.items():
            with self.subTest(code=code):
                entry = extlang.EXTLANGS[code.upper()]
                self.assertTrue(entry.is_well_formed)
                self.assertTrue(entry.is_valid)
                self.assertEqual(entry.type, 'extlang')
                self.assertEqual(entry.code, code)
                self.assertEqual(entry.subtag, fields['Subtag'][0])
                self.assertEqual(entry.descriptions, tuple(fields['Description']))
                self.assertEqual(entry.added, date.fromisoformat(fields['Added'][0]))
                deprecated = None
                if 'Deprecated' in fields:
                    deprecated = date.fromisoformat(fields['Deprecated'][0])
                self.assertEqual(entry.deprecated, deprecated)
                self.assertEqual(len(entry.prefixes), 1)
                self.assertEqual(entry.prefixes, tuple(fields['Prefix']))
                self.assertEqual(entry.preferred_value, fields['Preferred-Value'][0])
                self.assertEqual(entry.preferred_value, code)
                macrolanguage = None
                if 'Macrolanguage' in fields:
                    macrolanguage = fields['Macrolanguage'][0]
                self.assertEqual(entry.macrolanguage, macrolanguage)


class ExtlangRelationshipTests(TestCase):
    """
    Verify original IANA relationships and exact ISO 639 references.
    """

    def test_every_registration_links_to_its_original_primary_records(self) -> None:
        """
        Resolve the identifier, prefix and optional macrolanguage independently.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        for code, fields in records['extlang'].items():
            with self.subTest(code=code):
                self.assertIn(code, records['language'])
                primary = language.LANGUAGES[code]
                prefix = language.LANGUAGES[fields['Prefix'][0]]
                macrolanguage = None
                if 'Macrolanguage' in fields:
                    macrolanguage = language.LANGUAGES[fields['Macrolanguage'][0]]
                    self.assertTrue(macrolanguage.is_macrolanguage)
                for subtag in (
                    extlang.EXTLANGS[code],
                    extlang.ExtlangSubtag(code.capitalize()),
                ):
                    self.assertIs(subtag.language_subtag, primary)
                    self.assertIs(subtag.prefix, prefix)
                    self.assertIs(subtag.macrolanguage_subtag, macrolanguage)
                    self.assertIs(subtag.reference, primary.reference)

    def test_three_letter_candidates_resolve_exact_primary_registrations(self) -> None:
        """
        Include primary-only registrations, private-use codes and unknown codes.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['language']
        for letters in product(ascii_lowercase, repeat=3):
            code = ''.join(letters)
            with self.subTest(code=code):
                candidate = extlang.ExtlangSubtag(code.upper())
                if code in records:
                    self.assertIs(candidate.language_subtag, language.LANGUAGES[code])
                else:
                    self.assertIsNone(candidate.language_subtag)

    def test_three_letter_references_match_exact_iso_identifiers(self) -> None:
        """
        Index records by their own identifiers to exclude lookup aliases.

        Prefer active assignments to retirements. The supplemental assignment
        for asw fills the only gap among registered extended languages.
        """
        expected = {}
        for source in (
            iso639_2.LANGUAGES,
            iso639_3.LANGUAGES,
            iso639_5.LANGUAGES,
            iso639_2.RETIREMENTS,
            iso639_3.RETIREMENTS,
        ):
            for record in source.values():
                expected.setdefault(record.code, record)

        self.assertEqual(
            extlang.EXTLANGS.keys() - expected.keys(),
            {
                'asw',
            },
        )
        supplemental = language.LANGUAGES['asw'].reference
        self.assertIsInstance(supplemental, language.ISO639SupplementalLanguage)
        expected['asw'] = supplemental
        for letters in product(ascii_lowercase, repeat=3):
            code = ''.join(letters)
            with self.subTest(code=code):
                candidate = extlang.ExtlangSubtag(code.capitalize())
                if code in expected:
                    self.assertIs(candidate.reference, expected[code])
                    self.assertEqual(candidate.reference.code, code)
                else:
                    with self.assertRaises(ValueError):
                        _ = candidate.reference

    def test_iso_membership_does_not_supply_extended_language_links(self) -> None:
        """
        Albanian membership and a primary macrolanguage do not register aae.
        """
        candidate = extlang.ExtlangSubtag('aae')
        self.assertIn(candidate.reference, iso639_3.LANGUAGES['sqi'].members)
        self.assertIs(
            candidate.language_subtag.macrolanguage_subtag, language.LANGUAGES['sq']
        )
        self.assertFalse(candidate.is_valid)
        self.assertIsNone(candidate.prefix)
        self.assertIsNone(candidate.macrolanguage_subtag)

    def test_unresolved_relationships_do_not_fall_back_to_other_fields(self) -> None:
        """
        Resolve only the links on the extended language registration.
        """
        candidate = extlang.ExtlangSubtag('cmn')
        records = {
            'cmn': replace(extlang.EXTLANGS['cmn'], macrolanguage=None),
        }
        with patch.object(extlang, 'EXTLANGS', records):
            self.assertIs(candidate.prefix, language.LANGUAGES['zh'])
            self.assertIsNone(candidate.macrolanguage_subtag)
        with patch.object(language, 'LANGUAGES', {}):
            self.assertIsNone(candidate.language_subtag)
            self.assertIsNone(candidate.prefix)
            self.assertIsNone(candidate.macrolanguage_subtag)


class ExtlangSubtagTests(TestCase):
    """
    Check individual candidates independently of their surrounding tags.
    """

    def test_registered_candidate_resolves_original_relationships(self) -> None:
        """
        Resolve mixed-case input through the shared IANA records.
        """
        candidate = extlang.ExtlangSubtag('CmN')
        self.assertTrue(candidate.is_well_formed)
        self.assertTrue(candidate.is_valid)
        self.assertIs(candidate.prefix, language.LANGUAGES['zh'])
        self.assertTrue(candidate.matches_prefix('Zh'))
        self.assertFalse(candidate.matches_prefix('en'))
        self.assertFalse(candidate.matches_prefix('zh-Hans'))
        self.assertIs(candidate.language_subtag, language.LANGUAGES['cmn'])
        self.assertIs(candidate.macrolanguage_subtag, language.LANGUAGES['zh'])
        self.assertIs(candidate.reference, iso639_3.LANGUAGES['cmn'])
        self.assertEqual(candidate.canonical_code, 'cmn')
        self.assertEqual(str(candidate), 'cmn')

    def test_sign_language_prefix_does_not_imply_macrolanguage(self) -> None:
        """
        Preserve raw registry fields alongside resolved relationships.
        """
        entry = extlang.EXTLANGS['ase']
        (prefix,) = entry.prefixes
        self.assertEqual(prefix, 'sgn')
        self.assertIs(entry.prefix, language.LANGUAGES['sgn'])
        self.assertIsNone(entry.macrolanguage)
        self.assertIsNone(entry.macrolanguage_subtag)

    def test_primary_registration_does_not_imply_extended_registration(self) -> None:
        """
        Retain the primary record and exact reference for an unknown extlang.
        """
        candidate = extlang.ExtlangSubtag('AaA')
        self.assertTrue(candidate.is_well_formed)
        self.assertFalse(candidate.is_valid)
        self.assertIsNone(candidate.prefix)
        self.assertFalse(candidate.matches_prefix('zh'))
        self.assertIsNone(candidate.macrolanguage_subtag)
        self.assertIs(candidate.language_subtag, language.LANGUAGES['aaa'])
        self.assertIs(candidate.reference, iso639_3.LANGUAGES['aaa'])
        self.assertEqual(candidate.canonical_code, 'aaa')
        with self.assertRaises(ValueError):
            str(candidate)

    def test_malformed_codes_have_no_registration_or_reference(self) -> None:
        """
        Reject even a valid two-letter primary code or a Unicode lookalike.
        """
        for code in (
            '',
            'EN',
            'a1b',
            'aBcD',
            'Kok',
        ):
            with self.subTest(code=code):
                candidate = extlang.ExtlangSubtag(code)
                self.assertFalse(candidate.is_well_formed)
                self.assertFalse(candidate.is_valid)
                self.assertIsNone(candidate.language_subtag)
                self.assertEqual(candidate.canonical_code, code.lower())
                with self.assertRaises(ValueError):
                    _ = candidate.reference
                with self.assertRaises(ValueError):
                    str(candidate)

    def test_references_use_exact_original_codes(self) -> None:
        """
        Resolve retirements and supplemental records without following aliases.
        """
        retired = extlang.ExtlangSubtag('AJp')
        self.assertTrue(retired.is_valid)
        self.assertIs(retired.language_subtag, language.LANGUAGES['ajp'])
        self.assertIs(retired.reference, iso639_3.RETIREMENTS['ajp'])
        self.assertEqual(retired.canonical_code, 'apc')
        self.assertEqual(str(retired), 'apc')
        supplemental = extlang.ExtlangSubtag('asw')
        self.assertIsInstance(
            supplemental.reference, language.ISO639SupplementalLanguage
        )
        self.assertIs(supplemental.reference, language.LANGUAGES['asw'].reference)
        unknown = extlang.ExtlangSubtag('eng')
        self.assertIsNone(unknown.language_subtag)
        self.assertEqual(unknown.reference.code, 'eng')
        with self.assertRaises(ValueError):
            _ = extlang.ExtlangSubtag('ger').reference


class ExtlangPromotionTests(TestCase):
    """
    Verify canonical promotion independently of original component validation.
    """

    def _assert_invalid_promotion(self, tag: iana.LanguageTag) -> None:
        """
        Check that replacement failures affect only canonical rendering.

        Args:
            tag: Valid ordinary tag with a broken replacement chain.
        """
        primary = tag.language
        extended = tag.extlang
        self.assertTrue(tag.is_valid)
        self.assertTrue(extended.is_valid)
        with self.assertRaises(ValueError):
            _ = extended.canonical_code
        with self.assertRaises(ValueError):
            str(extended)
        with self.assertRaises(ValueError):
            str(tag)
        tag.canonicalize = False
        self.assertEqual(str(tag), primary.code + '-' + extended.code)
        self.assertIs(tag.language, primary)
        self.assertIs(tag.extlang, extended)

    def test_all_extended_languages_preserve_both_original_records(self) -> None:
        """
        Keep both records in both constructors and rendering modes.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        for code, fields in records['extlang'].items():
            prefix = fields['Prefix'][0]
            source = prefix + '-' + code
            with self.subTest(source=source):
                original = language.LANGUAGES[prefix]
                extended = extlang.EXTLANGS[code]
                # The snapshot has at most one primary replacement after promotion.
                promoted = fields['Preferred-Value'][0]
                primary = records['language'][promoted]
                expected = iana.registry_value(primary, 'Preferred-Value') or promoted
                candidate = extlang.ExtlangSubtag(code.upper())
                for subtag in (
                    extended,
                    candidate,
                ):
                    self.assertEqual(subtag.canonical_code, expected)
                    self.assertEqual(str(subtag), expected)
                    self.assertIs(subtag.language_subtag, language.LANGUAGES[code])
                for tag in (
                    iana.LanguageTag(source.upper(), canonicalize=False),
                    iana.LanguageTag(
                        language=prefix.upper(),
                        extlang=code.capitalize(),
                        canonicalize=False,
                    ),
                ):
                    self.assertTrue(tag.is_valid)
                    self.assertIs(tag.language, original)
                    self.assertIs(tag.extlang, extended)
                    for canonicalize, rendered in (
                        (False, source),
                        (True, expected),
                        (False, source),
                    ):
                        tag.canonicalize = canonicalize
                        self.assertEqual(str(tag), rendered)
                        self.assertIs(tag.language, original)
                        self.assertIs(tag.extlang, extended)
                        self.assertEqual(str(tag.extlang), expected)

    def test_deprecated_extended_language_follows_both_replacements(self) -> None:
        """
        Replace ar-ajp with ajp and then apc without losing the Arabic record.
        """
        tag = iana.LanguageTag('ar-ajp')
        self.assertEqual(iana.EXTLANGS['ajp'].preferred_value, 'ajp')
        self.assertEqual(language.LANGUAGES['ajp'].preferred_value, 'apc')
        self.assertEqual(str(tag), 'apc')
        self.assertIs(tag.language, language.LANGUAGES['ar'])

    def test_promotion_requires_a_matching_primary_registration(self) -> None:
        """
        Reject missing primary records and inconsistent preferred values.
        """
        # Unlike zh-cmn, ar-ajp has no whole-tag replacement to bypass promotion.
        languages = {
            'ar': language.LANGUAGES['ar'],
        }
        with patch.object(language, 'LANGUAGES', languages):
            self._assert_invalid_promotion(iana.LanguageTag('ar-ajp'))
        entry = extlang.EXTLANGS['ajp']
        for preferred in (
            None,
            '',
            'en',
            'apc',
            'ajp-Latn',
        ):
            records = {
                'ajp': replace(entry, preferred_value=preferred),
            }
            with (
                self.subTest(preferred=preferred),
                patch.object(extlang, 'EXTLANGS', records),
            ):
                self._assert_invalid_promotion(iana.LanguageTag('ar-ajp'))

    def test_primary_replacements_must_end_at_a_registered_language(self) -> None:
        """
        Follow a chain after promotion and reject cycles or missing targets.
        """
        records = {
            'ar': language.LANGUAGES['ar'],
            'ajp': language.LanguageSubtag('ajp', preferred_value='BB'),
            'bb': language.LanguageSubtag('bb', preferred_value='cc'),
            'cc': language.LanguageSubtag('cc'),
            'ko': language.LanguageSubtag('ko'),
        }
        with patch.object(language, 'LANGUAGES', records):
            tag = iana.LanguageTag('ar-ajp')
            self.assertEqual(tag.extlang.canonical_code, 'cc')
            self.assertEqual(str(tag.extlang), 'cc')
            self.assertEqual(str(tag), 'cc')
            self.assertIs(tag.extlang.language_subtag, records['ajp'])
            for target in (
                'AJP',
                'bB',
                'Cc',
                'missing',
                'c1',
                'bb-Latn',
                'Ko',
            ):
                with self.subTest(target=target):
                    records['cc'] = language.LanguageSubtag(
                        'cc', preferred_value=target
                    )
                    self._assert_invalid_promotion(iana.LanguageTag('ar-ajp'))

    def test_whole_tag_replacement_precedes_language_promotion(self) -> None:
        """
        Give the redundant tag a different target to make precedence observable.
        """
        replacement = replace(whole_tag.REDUNDANT['zh-cmn'], preferred_value='fr')
        records = {
            'zh-cmn': replacement,
        }
        with patch.object(whole_tag, 'REDUNDANT', records):
            for tag in (
                iana.LanguageTag('ZH-CmN'),
                iana.LanguageTag(language='zh', extlang='cmn'),
            ):
                self.assertIs(tag.whole_tag, replacement)
                self.assertEqual(str(tag), 'fr')
                self.assertEqual(str(tag.extlang), 'cmn')
                tag.canonicalize = False
                self.assertEqual(str(tag), 'zh-cmn')
                self.assertIs(tag.language, language.LANGUAGES['zh'])
                self.assertIs(tag.extlang, extlang.EXTLANGS['cmn'])

    def test_primary_replacement_cannot_repair_an_incompatible_prefix(self) -> None:
        """
        Reject en-cmn even if the primary language would be replaced by zh.
        """
        records = {
            'en': replace(language.LANGUAGES['en'], preferred_value='zh'),
            'zh': language.LANGUAGES['zh'],
            'cmn': language.LANGUAGES['cmn'],
        }
        with patch.object(language, 'LANGUAGES', records):
            tag = iana.LanguageTag('en-cmn')
            self.assertEqual(tag.language.canonical_code, 'zh')
            self.assertEqual(tag.extlang.canonical_code, 'cmn')
            self.assertFalse(tag.is_valid)
            with self.assertRaises(ValueError):
                str(tag)


class ExtlangPrefixTests(TestCase):
    """
    Check strict prefix compatibility and original component boundaries.
    """

    def _assert_invalid_in_both_modes(self, tag: iana.LanguageTag) -> None:
        """
        Require rejection before either rendering mode can alter the input.

        Args:
            tag: Invalid complete tag or explicitly assembled components.
        """
        for canonicalize in (
            False,
            True,
        ):
            with self.subTest(canonicalize=canonicalize):
                tag.canonicalize = canonicalize
                self.assertFalse(tag.is_valid)
                with self.assertRaises(ValueError):
                    str(tag)

    def test_each_registration_matches_only_its_own_prefix(self) -> None:
        """
        Try every registered prefix with each individually valid extended language.
        """
        registry = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        records = registry['extlang']
        prefixes = sorted({fields['Prefix'][0] for fields in records.values()})
        for code, fields in records.items():
            candidate = extlang.ExtlangSubtag(code.capitalize())
            for prefix in prefixes:
                with self.subTest(code=code, prefix=prefix):
                    matches = prefix == fields['Prefix'][0]
                    primary = prefix.capitalize()
                    self.assertEqual(candidate.matches_prefix(primary), matches)
                    self.assertEqual(
                        extlang.EXTLANGS[code].matches_prefix(primary), matches
                    )
                    tags = [
                        iana.LanguageTag(language=primary, extlang=candidate.code),
                    ]
                    source = primary + '-' + candidate.code
                    if source.lower() not in registry['grandfathered']:
                        tags.append(iana.LanguageTag(source))
                    for tag in tags:
                        self.assertTrue(tag.language.is_valid)
                        self.assertTrue(tag.extlang.is_valid)
                        if matches:
                            self.assertTrue(tag.is_valid)
                        else:
                            self._assert_invalid_in_both_modes(tag)

    def test_prefix_requires_one_complete_ascii_primary_code(self) -> None:
        """
        Reject partial, padded, compound and non-ASCII forms of kok.
        """
        entry = extlang.EXTLANGS['gom']
        self.assertTrue(entry.matches_prefix('KoK'))
        for prefix in (
            '',
            'ko',
            'kokk',
            ' kok',
            'kok\n',
            'kok-Deva',
            'Kok',
            'koK',
        ):
            with self.subTest(prefix=prefix):
                self.assertFalse(entry.matches_prefix(prefix))
                self._assert_invalid_in_both_modes(
                    iana.LanguageTag(language=prefix, extlang='gom')
                )

    def test_grandfathered_tags_have_no_extended_language(self) -> None:
        """
        Keep complete grandfathered tags atomic even when they resemble subtags.
        """
        for source in iana.GRANDFATHERED:
            with self.subTest(source=source):
                tag = iana.LanguageTag(source.swapcase())
                self.assertTrue(tag.is_grandfathered)
                self.assertTrue(tag.is_valid)
                self.assertIsNone(tag.extlang)

        explicit = iana.LanguageTag(language='zh', extlang='min')
        self.assertIsNone(explicit.whole_tag)
        self.assertIs(explicit.extlang, extlang.EXTLANGS['min'])
        self.assertTrue(explicit.extlang.matches_prefix('ms'))
        self.assertFalse(explicit.extlang.matches_prefix('zh'))
        self._assert_invalid_in_both_modes(explicit)

    def test_invalid_extended_languages_preserve_the_primary_record(self) -> None:
        """
        Distinguish a mismatched prefix from a primary-only registration.
        """
        for source in (
            'en-cmn',
            'zh-aaa',
        ):
            prefix, code = source.split('-')
            with self.subTest(source=source):
                for tag in (
                    iana.LanguageTag(source),
                    iana.LanguageTag(language=prefix, extlang=code),
                ):
                    self._assert_invalid_in_both_modes(tag)
                    self.assertIs(tag.language, language.LANGUAGES[prefix])
                    self.assertTrue(tag.extlang.is_well_formed)
                    self.assertEqual(tag.extlang.is_valid, code == 'cmn')
                    self.assertFalse(tag.extlang.matches_prefix(prefix))

    def test_reserved_positions_are_not_one_extended_language(self) -> None:
        """
        Reject additional slots while keeping an explicit argument intact.
        """
        for sequence in (
            'CmN-Yue',
            'CmN-Yue-Gan',
        ):
            with self.subTest(sequence=sequence):
                complete = iana.LanguageTag('zh-' + sequence)
                self._assert_invalid_in_both_modes(complete)
                self.assertIsNone(complete.language)
                self.assertIsNone(complete.extlang)
                explicit = iana.LanguageTag(language='zh', extlang=sequence)
                self._assert_invalid_in_both_modes(explicit)
                self.assertIs(explicit.language, language.LANGUAGES['zh'])
                self.assertEqual(explicit.extlang.code, sequence)
                self.assertFalse(explicit.extlang.is_well_formed)

    def test_explicit_components_cannot_borrow_redundant_tag_boundaries(self) -> None:
        """
        Reject inputs spelling zh-cmn-Hans across the wrong component boundaries.
        """
        for tag in (
            iana.LanguageTag(language='zh-cmn', script='Hans'),
            iana.LanguageTag(language='zh', extlang='cmn-Hans'),
            iana.LanguageTag(language='zh', script='cmn-Hans'),
        ):
            self._assert_invalid_in_both_modes(tag)
            self.assertIsNone(tag.whole_tag)

    def test_redundant_tags_retain_their_extended_language(self) -> None:
        """
        Inspect each redundant extended language with or without its script.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        for source in records['redundant']:
            primary, code, *scripts = source.split('-')
            if code not in records['extlang']:
                continue
            with self.subTest(source=source):
                script = None
                if scripts:
                    (script,) = scripts
                for tag in (
                    iana.LanguageTag(source.swapcase()),
                    iana.LanguageTag(language=primary, extlang=code, script=script),
                ):
                    self.assertTrue(tag.is_valid)
                    self.assertIs(tag.whole_tag, iana.REDUNDANT[source])
                    self.assertIs(tag.language, language.LANGUAGES[primary])
                    self.assertIs(tag.extlang, extlang.EXTLANGS[code])


class ExtlangIntegrationTests(TestCase):
    """
    Check promotion alongside scripts, variants, extensions and private use.
    """

    def test_variant_prefixes_must_match_before_and_after_promotion(self) -> None:
        """
        Check which variant prefixes remain valid after promotion.
        """
        compatible = iana.LanguageTag('sgn-ase-blasl')
        self.assertTrue(compatible.variants.is_valid)
        self.assertEqual(str(compatible), 'ase-blasl')

        promoted_only = iana.LanguageTag('zh-yue-jyutping')
        self.assertTrue(iana.LanguageTag('yue-jyutping').is_valid)
        self.assertFalse(promoted_only.variants.is_valid)
        self.assertFalse(promoted_only.is_valid)
        with self.assertRaises(ValueError):
            str(promoted_only)

        original_only = iana.LanguageTag('zh-cmn-Latn-pinyin')
        self.assertTrue(original_only.variants.is_valid)
        self.assertTrue(original_only.is_valid)
        with self.assertRaises(ValueError):
            str(original_only)
        original_only.canonicalize = False
        self.assertEqual(str(original_only), 'zh-cmn-Latn-pinyin')

    def test_only_the_final_primary_language_controls_script_suppression(self) -> None:
        """
        Follow ar-ajp through ajp to apc before deciding whether to omit Arab.
        """
        tag = iana.LanguageTag('ar-ajp-Arab-JO')
        self.assertTrue(tag.language.suppresses_script('Arab'))
        self.assertEqual(str(tag), 'apc-Arab-JO')
        records = {
            'ar': language.LANGUAGES['ar'],
            'ajp': language.LANGUAGES['ajp'],
            'apc': replace(language.LANGUAGES['apc'], suppress_script='Arab'),
        }
        with patch.object(language, 'LANGUAGES', records):
            self.assertEqual(str(tag), 'apc-JO')
            self.assertIs(tag.script, iana.SCRIPTS['Arab'])
            tag.canonicalize = False
            self.assertEqual(str(tag), 'ar-ajp-Arab-JO')

    def test_promoted_language_keeps_a_script_required_by_a_variant(self) -> None:
        """
        Retain the default script when omission would invalidate the new prefix.
        """
        languages = {
            'sgn': language.LANGUAGES['sgn'],
            'ase': replace(language.LANGUAGES['ase'], suppress_script='Latn'),
        }
        prefixes = (
            'sgn-ase',
            'ase-Latn',
        )
        variants = {
            'blasl': replace(variant.VARIANTS['blasl'], prefixes=prefixes),
        }
        with (
            patch.object(language, 'LANGUAGES', languages),
            patch.object(variant, 'VARIANTS', variants),
        ):
            self.assertEqual(str(iana.LanguageTag('sgn-ase-Latn')), 'ase')
            tag = iana.LanguageTag('sgn-ase-Latn-blasl')
            self.assertEqual(str(tag), 'ase-Latn-blasl')

    def test_transformed_sources_preserve_original_records(self) -> None:
        """
        Promote a redundant source in both constructors and inside a t extension.
        """
        tag = iana.LanguageTag('en-t-zh-cmn-hans')
        self.assertEqual(str(tag), 'en-t-cmn-hans')
        self.assertIsNone(tag.extlang)
        for source in (
            TransformedLanguageTag('ZH-CMN-HANS'),
            TransformedLanguageTag(language='zh', extlang='cmn', script='Hans'),
            tag.extensions.t.source,
        ):
            self.assertTrue(source.is_valid)
            self.assertEqual(str(source), 'cmn-Hans')
            source.canonicalize = False
            self.assertEqual(str(source), 'zh-cmn-Hans')
            self.assertIs(source.language, language.LANGUAGES['zh'])
            self.assertIs(source.extlang, extlang.EXTLANGS['cmn'])

    def test_invalid_sources_prevent_rendering_in_both_modes(self) -> None:
        """
        Reject incompatible prefixes, reserved slots and invalid canonical sources.
        """
        for code in (
            'en-cmn',
            'zh-min',
            'zh-cmn-yue',
            'zh-cmn-Latn-pinyin',
        ):
            with self.subTest(code=code):
                tag = iana.LanguageTag('en-t-' + code)
                for item in (
                    TransformedLanguageTag(code),
                    tag.extensions.t,
                    tag,
                ):
                    self.assertFalse(item.is_valid)
                    with self.assertRaises(ValueError):
                        str(item)
                    item.canonicalize = False
                    with self.assertRaises(ValueError):
                        str(item)

    def test_extensions_and_private_use_belong_to_the_outer_tag(self) -> None:
        """
        Allow suffixes on the outer tag while excluding them from source grammar.
        """
        for suffix in (
            'u-kn',
            'x-ajp',
        ):
            with self.subTest(suffix=suffix):
                source = TransformedLanguageTag('zh-cmn-' + suffix)
                self.assertFalse(source.is_well_formed)
                self.assertFalse(source.is_valid)
                tag = iana.LanguageTag('en-t-zh-cmn-' + suffix)
                self.assertEqual(str(tag), 'en-t-cmn-' + suffix)
                self.assertIs(tag.extensions.t.source.extlang, extlang.EXTLANGS['cmn'])

    def test_invalid_locale_extension_prevents_promotion(self) -> None:
        """
        Reject an unknown calendar even when the language pair is valid.
        """
        tag = iana.LanguageTag('zh-cmn-u-ca-unknown')
        self.assertFalse(tag.extensions.u.is_valid)
        self.assertFalse(tag.is_valid)
        self.assertIs(tag.extlang, extlang.EXTLANGS['cmn'])
        with self.assertRaises(ValueError):
            str(tag)

    def test_promotions_preserve_extension_boundaries_and_private_use(self) -> None:
        """
        Promote two languages and sort extensions without rewriting private use.
        """
        conventional = 'sgn-ase-blasl-u-kn-true-t-ar-ajp-arab-jo-m0-names-x-ar-ajp'
        canonical = 'ase-blasl-t-apc-arab-jo-m0-prprname-u-kn-x-ar-ajp'
        variants = [
            'blasl',
        ]
        extensions = [
            ('u', 'kn-true'),
            ('t', 'ar-ajp-arab-jo-m0-names'),
        ]
        private_use = [
            'ar',
            'ajp',
        ]
        for tag in (
            iana.LanguageTag(conventional.upper()),
            iana.LanguageTag(
                language='sgn',
                extlang='ase',
                variants=variants,
                extensions=extensions,
                private_use=private_use,
            ),
        ):
            source = tag.extensions.t.source
            source.canonicalize = False
            self.assertEqual(str(tag), canonical)
            self.assertEqual(str(iana.LanguageTag(canonical)), canonical)
            self.assertEqual(str(source), 'ar-ajp-Arab-JO')
            tag.canonicalize = False
            self.assertEqual(str(tag), conventional)
            self.assertIs(tag.extlang, extlang.EXTLANGS['ase'])
            self.assertIs(tag.extensions.t.source, source)
            self.assertIs(source.extlang, extlang.EXTLANGS['ajp'])


class ExtlangLoadingTests(TestCase):
    """
    Isolate initial registry loading and verify shared extended language records.
    """

    def test_inspection_validation_and_rendering_share_one_lookup(self) -> None:
        """
        Resolve the original extended language once per ordinary or transformed tag.
        """
        for tag in (
            iana.LanguageTag('AR-AjP'),
            iana.LanguageTag(language='ar', extlang='AjP'),
            TransformedLanguageTag('AR-AjP'),
            TransformedLanguageTag(language='ar', extlang='AjP'),
        ):
            with patch.object(
                extlang.EXTLANGS, 'get', wraps=extlang.EXTLANGS.get
            ) as lookup:
                self.assertTrue(tag.is_valid)
                self.assertIs(tag.extlang, extlang.EXTLANGS['ajp'])
                self.assertEqual(str(tag), 'apc')
                tag.canonicalize = False
                self.assertEqual(str(tag), 'ar-ajp')
                lookup.assert_called_once_with('ajp')

    def test_missing_registration_is_cached_without_losing_spelling(self) -> None:
        """
        Reuse a failed lookup when validation follows component inspection.
        """
        tag = iana.LanguageTag('zh-aAa')
        with patch.object(
            extlang.EXTLANGS, 'get', wraps=extlang.EXTLANGS.get
        ) as lookup:
            self.assertEqual(tag.extlang.code, 'aAa')
            self.assertFalse(tag.is_valid)
            with self.assertRaises(ValueError):
                str(tag)
            lookup.assert_called_once_with('aaa')

    def test_first_registration_lookup_defers_iso_loading(self) -> None:
        """
        Start with empty caches and load the extended language index first.
        """
        program = dedent(
            """
            from unittest.mock import PropertyMock
            from unittest.mock import patch
            from rfc5646.language.common import LanguageCollection

            with patch.object(
                LanguageCollection,
                '_languages',
                PropertyMock(side_effect=AssertionError),
            ):
                from rfc5646.subtag import _registry
                from rfc5646.subtag import extlang
                from rfc5646.subtag import language

                candidate = extlang.ExtlangSubtag('CmN')
                assert candidate.is_well_formed
                assert _registry._load_bundled_registry.cache_info().misses == 0
                assert '_entries' not in vars(extlang.EXTLANGS)

                assert candidate.is_valid
                assert not extlang.ExtlangSubtag('aaa').is_valid
                assert candidate.matches_prefix('ZH')
                assert _registry._load_bundled_registry.cache_info().misses == 1
                assert '_entries' in vars(extlang.EXTLANGS)
                assert '_entries' not in vars(language.LANGUAGES)
                original = extlang.EXTLANGS['cmn']

                from rfc5646.subtag import iana

                tag = iana.LanguageTag('zh-CMN')
                assert tag.extlang is original
                assert tag.language is original.prefix
                assert tag.is_valid
                assert str(tag) == 'cmn'
                assert str(iana.LanguageTag('ar-ajp')) == 'apc'
                assert _registry._load_bundled_registry.cache_info().misses == 1

            from rfc5646.language import iso639_2
            from rfc5646.language import iso639_3
            from rfc5646.language import iso639_5

            reference = extlang.EXTLANGS['min'].reference
            assert reference is iso639_2.LANGUAGES['min']
            assert '_languages' not in vars(iso639_3.LANGUAGES)
            reference = original.reference
            assert reference is iso639_3.LANGUAGES['cmn']
            assert '_languages' not in vars(iso639_5.LANGUAGES)
            assert '_languages' not in vars(iso639_2.RETIREMENTS)
            assert '_languages' not in vars(iso639_3.RETIREMENTS)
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

    def test_syntax_and_malformed_candidates_skip_both_registries(self) -> None:
        """
        Fail on lookups even if earlier tests have already populated the caches.
        """
        with (
            patch.object(
                iana.RegistryCollection, '__getitem__', side_effect=AssertionError
            ),
            patch.object(LanguageCollection, '__getitem__', side_effect=AssertionError),
        ):
            self.assertTrue(extlang.ExtlangSubtag('CmN').is_well_formed)
            self.assertTrue(TransformedLanguageTag('zh-cmn').is_well_formed)
            self.assertIsNone(iana.LanguageTag(language='zh').extlang)
            malformed = iana.LanguageTag(language='zh', extlang='Kgi').extlang
            self.assertFalse(malformed.is_well_formed)
            self.assertFalse(malformed.is_valid)
            with self.assertRaises(ValueError):
                _ = malformed.reference

    def test_exact_references_do_not_require_iana_lookups(self) -> None:
        """
        Resolve assignments and retirements even without access to IANA records.
        """
        with patch.object(
            iana.RegistryCollection, '__getitem__', side_effect=AssertionError
        ):
            self.assertIs(
                extlang.ExtlangSubtag('CmN').reference, iso639_3.LANGUAGES['cmn']
            )
            self.assertIs(
                extlang.ExtlangSubtag('AjP').reference, iso639_3.RETIREMENTS['ajp']
            )
            self.assertIs(
                extlang.ExtlangSubtag('ENG').reference, iso639_2.LANGUAGES['eng']
            )
            with self.assertRaises(ValueError):
                _ = extlang.ExtlangSubtag('ger').reference

    def test_registry_shares_extended_language_records(self) -> None:
        """
        Reuse one record across registries, tag constructors and transformed sources.
        """
        registry = iana.IanaSubtagRegistry()
        self.assertIs(iana.ExtlangSubtag, extlang.ExtlangSubtag)
        self.assertIs(iana.EXTLANGS, extlang.EXTLANGS)
        self.assertIs(registry.extlangs, extlang.EXTLANGS)
        original = registry.extlangs['CMN']
        self.assertIs(iana.IanaSubtagRegistry().extlangs['cmn'], original)
        for tag in (
            iana.LanguageTag('zh-CmN'),
            iana.LanguageTag(language='ZH', extlang='cmn'),
            TransformedLanguageTag('zh-CMN'),
            iana.LanguageTag('en-t-zh-cmn').extensions.t.source,
        ):
            self.assertIs(tag.extlang, original)
            with patch.object(
                iana.RegistryCollection, '__getitem__', side_effect=AssertionError
            ):
                self.assertIs(tag.extlang, original)


class ExtendedLanguageTests(TestCase):
    """
    Check extended language prefixes and replacements against the original language.
    """

    def test_independent_candidates_preserve_the_supplied_code(self) -> None:
        """
        Construct candidates without attaching registration metadata.
        """
        for code in (
            'CmN',
            'aAa',
            'cm1',
            '',
        ):
            with self.subTest(code=code):
                candidate = extlang.ExtlangSubtag(code)
                self.assertEqual(candidate.code, code)
                self.assertEqual(candidate.descriptions, ())
                self.assertIsNone(candidate.added)

    def test_unregistered_candidate_is_cached_and_read_only(self) -> None:
        """
        Preserve original spelling and identity for both input forms.
        """
        for tag in (
            iana.LanguageTag('zh-aAa'),
            iana.LanguageTag(language='zh', extlang='aAa'),
        ):
            candidate = tag.extlang
            self.assertEqual(candidate, extlang.ExtlangSubtag('aAa'))
            self.assertIs(tag.extlang, candidate)
            with self.assertRaises(AttributeError):
                tag.extlang = None
            with self.assertRaises(AttributeError):
                del tag.extlang

    def test_absent_extended_languages_are_not_inferred(self) -> None:
        """
        Respect whole tags, private use, other components and reserved slots.
        """
        for tag in (
            iana.LanguageTag('cmn'),
            iana.LanguageTag('zh-Hans-CN'),
            iana.LanguageTag('zh-min'),
            iana.LanguageTag('x-cmn'),
            iana.LanguageTag('zh-x-cmn'),
            iana.LanguageTag('en-t-zh-cmn'),
            iana.LanguageTag('zh-cmn-'),
            iana.LanguageTag(language='zh-cmn'),
            iana.LanguageTag(language='zh', region='cmn'),
        ):
            self.assertIsNone(tag.extlang)

    def test_explicit_extended_language_stays_one_candidate(self) -> None:
        """
        Preserve malformed input even if reparsing would change its role.
        """
        for code in (
            '',
            'US',
            'Hans',
            'cm1',
            'cmn-Hans',
            'Kmn',
        ):
            with self.subTest(code=code):
                tag = iana.LanguageTag(language='zh', extlang=code)
                self.assertFalse(tag.is_valid)
                self.assertEqual(tag.extlang, extlang.ExtlangSubtag(code))

    def test_invalid_tags_retain_identifiable_registrations(self) -> None:
        """
        Keep registered extended languages despite missing or invalid neighbors.
        """
        for tag in (
            iana.LanguageTag('en-CmN'),
            iana.LanguageTag('zh-cmn-rozaj'),
            iana.LanguageTag(extlang='CmN'),
            iana.LanguageTag(language='zh', extlang='CmN', script='bad'),
        ):
            self.assertFalse(tag.is_valid)
            self.assertIs(tag.extlang, extlang.EXTLANGS['cmn'])

    def test_long_primary_preserves_a_misplaced_extended_language(self) -> None:
        """
        Inspect a single extended language even after a four-letter primary.
        """
        misplaced = iana.LanguageTag('abcd-cmn')
        self.assertFalse(misplaced.is_valid)
        self.assertEqual(misplaced.language.code, 'abcd')
        self.assertIs(misplaced.extlang, extlang.EXTLANGS['cmn'])
