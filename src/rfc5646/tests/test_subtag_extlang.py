"""
Test extended language registrations and their use in language tags.
"""

from dataclasses import replace
from datetime import date
from itertools import product
from string import ascii_letters
from string import ascii_lowercase
from unittest import TestCase
from unittest.mock import patch

from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.subtag import extlang
from rfc5646.subtag import iana
from rfc5646.subtag import language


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

    def test_promotion_requires_a_matching_primary_registration(self) -> None:
        """
        Reject missing primary records and inconsistent preferred values.
        """
        entry = extlang.EXTLANGS['cmn']
        with patch.object(language, 'LANGUAGES', {}):
            with self.assertRaises(ValueError):
                _ = entry.canonical_code
        invalid = {
            'cmn': replace(entry, preferred_value='en'),
        }
        with patch.object(extlang, 'EXTLANGS', invalid):
            with self.assertRaises(ValueError):
                str(entry)

    def test_primary_replacements_must_end_at_a_registered_language(self) -> None:
        """
        Follow a chain after promotion and reject cycles or missing targets.
        """
        candidate = extlang.ExtlangSubtag('cmn')
        records = {
            'cmn': language.LanguageSubtag('cmn', preferred_value='BB'),
            'bb': language.LanguageSubtag('bb', preferred_value='cc'),
            'cc': language.LanguageSubtag('cc'),
            'ko': language.LanguageSubtag('ko'),
        }
        with patch.object(language, 'LANGUAGES', records):
            self.assertEqual(str(candidate), 'cc')
            for target in (
                'CMN',
                'missing',
                'c1',
                'Ko',
            ):
                with self.subTest(target=target):
                    records['cc'] = language.LanguageSubtag(
                        'cc', preferred_value=target
                    )
                    with self.assertRaises(ValueError):
                        str(candidate)
                    with self.assertRaises(ValueError):
                        _ = candidate.canonical_code


class ExtendedLanguageTests(TestCase):
    """
    Check extended language prefixes and replacements against the original language.
    """

    def test_registry_shares_extended_language_records(self) -> None:
        """
        Share the module's collection and record type through the IANA interface.
        """
        registry = iana.IanaSubtagRegistry()
        self.assertIs(iana.ExtlangSubtag, extlang.ExtlangSubtag)
        self.assertIs(iana.EXTLANGS, extlang.EXTLANGS)
        self.assertIs(registry.extlangs, extlang.EXTLANGS)
        self.assertIs(registry.extlangs['CMN'], extlang.EXTLANGS['cmn'])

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
            iana.LanguageTag('zh-cmn-yue-gan'),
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
            'cmn-yue',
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
                preferred = fields['Preferred-Value'][0]
                expected = language.LANGUAGES[preferred].canonical_code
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
                    self.assertEqual(str(tag), source)
                    tag.canonicalize = True
                    self.assertEqual(str(tag), expected)
                    self.assertIs(tag.language, original)
                    self.assertIs(tag.extlang, extended)

    def test_deprecated_extended_language_follows_both_replacements(self) -> None:
        """
        Replace ar-ajp with ajp and then apc without losing the Arabic record.
        """
        tag = iana.LanguageTag('ar-ajp')
        self.assertEqual(iana.EXTLANGS['ajp'].preferred_value, 'ajp')
        self.assertEqual(language.LANGUAGES['ajp'].preferred_value, 'apc')
        self.assertEqual(str(tag), 'apc')
        self.assertIs(tag.language, language.LANGUAGES['ar'])

    def test_invalid_extended_languages_preserve_the_primary_record(self) -> None:
        """
        Reject a mismatched prefix and a code registered only as a language.
        """
        for source in (
            'en-cmn',
            'zh-aaa',
        ):
            prefix, code = source.split('-')
            for canonicalize in (
                False,
                True,
            ):
                with self.subTest(source=source, canonicalize=canonicalize):
                    for tag in (
                        iana.LanguageTag(source, canonicalize=canonicalize),
                        iana.LanguageTag(
                            language=prefix,
                            extlang=code,
                            canonicalize=canonicalize,
                        ),
                    ):
                        self.assertFalse(tag.is_valid)
                        with self.assertRaises(ValueError):
                            str(tag)
                        self.assertIs(tag.language, language.LANGUAGES[prefix])

    def test_extended_language_inspection_preserves_component_boundaries(self) -> None:
        """
        Inspect a misplaced single code without merging reserved extlang slots.
        """
        misplaced = iana.LanguageTag('abcd-cmn')
        self.assertFalse(misplaced.is_valid)
        self.assertEqual(misplaced.language.code, 'abcd')
        self.assertIs(misplaced.extlang, extlang.EXTLANGS['cmn'])
        reserved = iana.LanguageTag('zh-cmn-yue')
        self.assertFalse(reserved.is_valid)
        self.assertIsNone(reserved.language)
        self.assertIsNone(reserved.extlang)
