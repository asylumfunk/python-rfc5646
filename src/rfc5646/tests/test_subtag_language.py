"""
Test primary language syntax, IANA registration and ISO 639 references.
"""

from itertools import product
from string import ascii_letters
from string import ascii_lowercase
from unittest import TestCase
from unittest.mock import patch

from rfc5646.language import iso639_1
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.language.common import LanguageCollection
from rfc5646.subtag import iana
from rfc5646.subtag import language


class LanguageSyntaxTests(TestCase):
    """
    Compare candidate syntax and validity with the expanded IANA snapshot.
    """

    def test_all_two_and_three_letter_codes_against_bundled_snapshot(self) -> None:
        """
        Check every short identifier, including unregistered combinations.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['language']
        self.assertEqual(set(language.LANGUAGES), set(records))
        for width in range(2, 4):
            for letters in product(ascii_lowercase, repeat=width):
                code = ''.join(letters)
                with self.subTest(code=code):
                    candidate = language.LanguageSubtag(code.upper())
                    self.assertTrue(candidate.is_well_formed)
                    self.assertEqual(candidate.is_valid, code in records)
                    if code not in records:
                        with self.assertRaises(ValueError):
                            str(candidate)
                        continue

                    entry = language.LANGUAGES[code]
                    self.assertEqual(entry.code, code)
                    self.assertTrue(entry.is_valid)
                    self.assertEqual(str(candidate), str(entry))

    def test_longer_identifiers_are_well_formed_through_eight_letters(self) -> None:
        """
        Distinguish syntactically permitted lengths from registration.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['language']
        for width in range(4, 9):
            code = 'AbCdEfGh'[:width]
            with self.subTest(code=code):
                candidate = language.LanguageSubtag(code)
                self.assertTrue(candidate.is_well_formed)
                self.assertEqual(candidate.is_valid, code.lower() in records)

    def test_invalid_lengths_and_unicode_lookalikes(self) -> None:
        """
        Reject non-ASCII letters before case conversion can disguise them.
        """
        for code in (
            '',
            'a',
            'abcdefghi',
            'Ko',
            'İt',
            'ıd',
            'eſ',
            'еn',  # Cyrillic small letter ie.
            'ｅｎ',
            'éu',
        ):
            with self.subTest(code=code):
                candidate = language.LanguageSubtag(code)
                self.assertFalse(candidate.is_well_formed)
                self.assertFalse(candidate.is_valid)
                with self.assertRaises(ValueError):
                    str(candidate)

    def test_only_ascii_letters_are_allowed_in_each_position(self) -> None:
        """
        Check each position at every permitted length against the ASCII alphabet.
        """
        for width in range(2, 9):
            for position in range(width):
                for character in map(chr, range(128)):
                    code = 'a' * position + character + 'z' * (width - position - 1)
                    with self.subTest(code=code):
                        candidate = language.LanguageSubtag(code)
                        self.assertEqual(
                            candidate.is_well_formed, character in ascii_letters
                        )


class LanguageSubtagTests(TestCase):
    """
    Verify shared IANA records and independent ISO lookups.
    """

    def test_iana_reexports_language_types(self) -> None:
        """
        Preserve both original import paths for primary language records.
        """
        self.assertIs(iana.LanguageSubtag, language.LanguageSubtag)
        self.assertIs(
            iana.ISO639SupplementalLanguage, language.ISO639SupplementalLanguage
        )

    def test_bundled_primary_language_links(self) -> None:
        """
        Verify exact links across the ISO tables and the supplemental assignment.
        """
        languages = iana.IanaSubtagRegistry().languages
        self.assertIs(languages['EN'].reference, iso639_1.LANGUAGES['en'])
        self.assertIs(languages['haw'].reference, iso639_2.LANGUAGES['haw'])
        self.assertIs(languages['yue'].reference, iso639_3.LANGUAGES['yue'])
        self.assertIs(languages['aav'].reference, iso639_5.LANGUAGES['aav'])
        self.assertIs(languages['iw'].reference, iso639_1.RETIREMENTS['iw'])
        self.assertEqual(languages['iw'].preferred_value, 'he')
        self.assertEqual(
            languages['asw'].reference.name, 'Australian Indigenous Sign Languages'
        )
        private_codes = {code for code in languages if 'qaa' <= code <= 'qtz'}
        self.assertEqual(len(private_codes), 520)
        for code in private_codes:
            with self.subTest(code=code):
                self.assertIs(languages[code].reference, iso639_2.LANGUAGES[code])

    def test_tags_and_registries_share_original_language_records(self) -> None:
        """
        Retain the original record when rendering applies a replacement.
        """
        self.assertIs(iana.LANGUAGES, language.LANGUAGES)
        self.assertIs(iana.IanaSubtagRegistry().languages, language.LANGUAGES)
        original = language.LANGUAGES['iw']
        for tag in (
            iana.LanguageTag('IW-IL'),
            iana.LanguageTag(language='Iw', region='IL'),
        ):
            self.assertEqual(str(tag), 'he-IL')
            self.assertIs(tag.language, original)
            with self.assertRaises(AttributeError):
                tag.language = None

    def test_registry_defers_missing_iso_references_until_access(self) -> None:
        """
        Index unresolved identifiers and reject aliases only on ISO lookup.
        """
        codes = (
            'ger',
            'qzz',
            'zzzz',
        )
        records = {
            'language': {
                code: {
                    'Description': [
                        'Test language',
                    ],
                }
                for code in codes
            },
        }
        languages = iana.RegistryCollection(lambda: records, language.LanguageSubtag)
        with (
            patch.object(language, 'LANGUAGES', languages),
            patch.object(LanguageCollection, '__getitem__', side_effect=AssertionError),
        ):
            registry = iana.IanaSubtagRegistry()
            self.assertEqual(tuple(registry.languages), codes)
        for code in codes:
            with self.subTest(code=code):
                with self.assertRaisesRegex(ValueError, code):
                    registry.languages[code].reference

    def test_syntax_registration_and_iso_lookup_are_independent(self) -> None:
        """
        Accept ISO codes as candidates without treating aliases as assignments.
        """
        candidate = language.LanguageSubtag('EnG')
        self.assertTrue(candidate.is_well_formed)
        self.assertFalse(candidate.is_valid)
        self.assertEqual(candidate.canonical_code, 'eng')
        self.assertIs(candidate.reference, iso639_2.LANGUAGES['eng'])
        with self.assertRaises(ValueError):
            str(candidate)
        for code in (
            'a',
            'abcdefghi',
            'Ko',
            'en-US',
        ):
            with self.subTest(code=code):
                invalid = language.LanguageSubtag(code)
                self.assertEqual(invalid.canonical_code, code.lower())
                with self.assertRaises(ValueError):
                    invalid.reference

    def test_scope_uses_original_registration(self) -> None:
        """
        Apply exactly one scope to registered codes, including direct candidates.
        """
        expected = {
            'EN': 'individual',
            'zh': 'macrolanguage',
            'art': 'collection',
            'und': 'special',
            'qaa': 'private_use',
            'eng': None,
            '': None,
        }
        for code, scope in expected.items():
            with self.subTest(code=code):
                record = language.LanguageSubtag(code)
                self.assertEqual(record.is_individual, scope == 'individual')
                self.assertEqual(record.is_macrolanguage, scope == 'macrolanguage')
                self.assertEqual(record.is_collection, scope == 'collection')
                self.assertEqual(record.is_special, scope == 'special')
                self.assertEqual(record.is_private_use, scope == 'private_use')

    def test_macrolanguage_uses_shared_iana_record(self) -> None:
        """
        Follow a registered membership without inferring one from ISO data.
        """
        chinese = language.LANGUAGES['zh']
        self.assertIs(language.LanguageSubtag('YUE').macrolanguage_subtag, chinese)
        self.assertIsNone(chinese.macrolanguage_subtag)
        self.assertIsNone(language.LanguageSubtag('eng').macrolanguage_subtag)

    def test_default_script_matches_ascii_case_insensitively(self) -> None:
        """
        Match only the default script of the original registered language.
        """
        english = language.LanguageSubtag('EN')
        self.assertTrue(english.suppresses_script('lAtN'))
        self.assertFalse(english.suppresses_script('Cyrl'))
        self.assertFalse(language.LANGUAGES['zh'].suppresses_script('Hans'))
        self.assertFalse(language.LanguageSubtag('eng').suppresses_script('Latn'))

    def test_preferred_values_chain_and_reject_cycles(self) -> None:
        """
        Resolve each replacement in order and reject case-insensitive cycles.
        """
        records = {
            'aa': language.LanguageSubtag('aa', preferred_value='BB'),
            'bb': language.LanguageSubtag('bb', preferred_value='Cc'),
            'cc': language.LanguageSubtag('cc'),
        }
        with patch.object(language, 'LANGUAGES', records):
            original = records['aa']
            tag = iana.LanguageTag('aa')
            self.assertEqual(str(original), 'cc')
            self.assertEqual(str(tag), 'cc')
            records['cc'] = language.LanguageSubtag('cc', preferred_value='AA')
            with self.assertRaisesRegex(ValueError, 'cycle'):
                str(original)
            with self.assertRaisesRegex(ValueError, 'cycle'):
                str(tag)
            tag.canonicalize = False
            self.assertEqual(str(tag), 'aa')

    def test_deprecated_registration_without_replacement_remains_valid(self) -> None:
        """
        Retain an original code when IANA gives no preferred value.
        """
        record = language.LANGUAGES['agp']
        self.assertIsNotNone(record.deprecated)
        self.assertIsNone(record.preferred_value)
        self.assertTrue(record.is_valid)
        self.assertEqual(str(record), 'agp')


class LanguageTagLanguageTests(TestCase):
    """
    Exercise primary language extraction separately from whole-tag validity.
    """

    def test_original_language_survives_canonicalization(self) -> None:
        """
        Preserve the retired identifier even when the tag omits its script.
        """
        tag = iana.LanguageTag('IW-hEBR-il', canonicalize=False)
        self.assertEqual(str(tag), 'iw-Hebr-IL')
        self.assertEqual(str(tag.language), 'he')
        tag.canonicalize = True
        self.assertEqual(str(tag), 'he-IL')
        self.assertIs(tag.language, language.LANGUAGES['iw'])
        self.assertIs(tag.language.reference, iso639_1.RETIREMENTS['iw'])

    def test_candidates_preserve_input_and_explicit_boundaries(self) -> None:
        """
        Keep explicit malformed codes intact and parsed unknown codes in case.
        """
        for code in (
            '',
            'en-US',
            'x-local',
            'i-klingon',
            'Ko',
            'EnG',
        ):
            with self.subTest(code=code):
                tag = iana.LanguageTag(language=code)
                self.assertFalse(tag.is_valid)
                self.assertEqual(tag.language.code, code)
                self.assertFalse(tag.language.is_valid)
                self.assertIs(tag.language, tag.language)
        self.assertEqual(iana.LanguageTag('EnG-US').language.code, 'EnG')
        tag = iana.LanguageTag(language='EN', region='invalid')
        self.assertFalse(tag.is_valid)
        self.assertIs(tag.language, language.LANGUAGES['en'])

    def test_absent_and_explicit_undetermined_language(self) -> None:
        """
        Distinguish an explicit undetermined language from missing input.
        """
        for tag in (
            iana.LanguageTag('x-und'),
            iana.LanguageTag('en--US'),
            iana.LanguageTag(region='US'),
            iana.LanguageTag(grandfathered='en-US'),
            iana.LanguageTag(),
        ):
            self.assertIsNone(tag.language)
        self.assertIs(iana.LanguageTag('UND').language, language.LANGUAGES['und'])

    def test_grandfathered_tags_preserve_whole_tag_rules(self) -> None:
        """
        Expose the initial language while rendering the whole registration.
        """
        for source, code, target in (
            ('I-KLINGON', None, 'tlh'),
            ('en-GB-oed', 'en', 'en-GB-oxendict'),
            ('SGN-BE-FR', 'sgn', 'sfb'),
            ('art-lojban', 'art', 'jbo'),
        ):
            for tag in (
                iana.LanguageTag(source),
                iana.LanguageTag(grandfathered=source),
            ):
                with self.subTest(source=source):
                    self.assertTrue(tag.is_valid)
                    self.assertEqual(str(tag), target)
                    expected = language.LANGUAGES[code] if code else None
                    self.assertIs(tag.language, expected)
