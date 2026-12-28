"""
Test primary language syntax, IANA registration and ISO 639 references.
"""

from dataclasses import replace
from itertools import product
from string import ascii_letters
from string import ascii_lowercase
from subprocess import run
from sys import executable
from textwrap import dedent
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
                self.assertEqual(iana.LanguageTag(language=code).language, candidate)
                with self.assertRaises(ValueError):
                    _ = candidate.reference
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


class LanguageLoadingTests(TestCase):
    """
    Verify that IANA registration and ISO reference lookup load independently.
    """

    def test_first_language_lookup_loads_iana_without_resolving_iso(self) -> None:
        """
        Start with empty caches so earlier tests cannot hide eager loading.
        """
        program = dedent(
            """
            from unittest.mock import patch
            from rfc5646.language.common import LanguageCollection

            with patch.object(
                LanguageCollection, '__getitem__', side_effect=AssertionError
            ):
                from rfc5646.subtag import _registry
                from rfc5646.subtag import iana
                from rfc5646.subtag import language

                registry = iana.IanaSubtagRegistry()
                tag = iana.LanguageTag(language='IW', script='Hebr')
                assert language.LanguageSubtag('En').is_well_formed
                assert not iana.LanguageTag(language='en-US').language.is_valid
                assert _registry._load_bundled_registry.cache_info().misses == 0
                assert '_entries' not in vars(registry.languages)

                original = tag.language
                assert _registry._load_bundled_registry.cache_info().misses == 1
                assert original is registry.languages['iw']
                assert original.is_individual
                assert tag.is_valid
                assert str(tag) == 'he'
                assert _registry._load_bundled_registry.cache_info().misses == 1

            from rfc5646.language import iso639_1
            assert '_languages' not in vars(iso639_1.RETIREMENTS)
            reference = original.reference
            assert '_languages' in vars(iso639_1.RETIREMENTS)
            assert reference is iso639_1.RETIREMENTS['iw']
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

    def test_direct_iso_resolution_skips_iana_registration(self) -> None:
        """
        Resolve exact assignments and retirements without consulting IANA.
        """
        with patch.object(
            iana.RegistryCollection, '__getitem__', side_effect=AssertionError
        ):
            self.assertIs(
                language.LanguageSubtag('EnG').reference, iso639_2.LANGUAGES['eng']
            )
            self.assertIs(
                language.LanguageSubtag('IW').reference, iso639_1.RETIREMENTS['iw']
            )
            with self.assertRaises(ValueError):
                language.LanguageSubtag('zzzz').reference


class LanguageReferenceTests(TestCase):
    """
    Check exact ISO references independently of alternate-code lookups.
    """

    def test_all_registered_languages_resolve_the_original_identifier(self) -> None:
        """
        Index primary ISO codes in precedence order without resolving aliases.
        """
        expected: dict[str, language.LanguageReference] = {}
        for source in (
            iso639_1.LANGUAGES,
            iso639_2.LANGUAGES,
            iso639_3.LANGUAGES,
            iso639_5.LANGUAGES,
            iso639_1.RETIREMENTS,
            iso639_2.RETIREMENTS,
            iso639_3.RETIREMENTS,
        ):
            for record in source.values():
                expected.setdefault(record.code, record)

        registered = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['language']
        self.assertEqual(
            registered.keys() - expected.keys(),
            {
                'asw',
            },
        )
        for code in registered:
            with self.subTest(code=code):
                reference = language.LANGUAGES[code].reference
                self.assertEqual(reference.code, code)
                if code in expected:
                    self.assertIs(reference, expected[code])
                candidate = language.LanguageSubtag(code.upper())
                self.assertIs(candidate.reference, reference)

    def test_iso639_2_retirements_precede_iso639_3_retirements(self) -> None:
        """
        Resolve withdrawn three-letter codes even when IANA omits them.
        """
        for code, retirement in iso639_2.RETIREMENTS.items():
            with self.subTest(code=code):
                candidate = language.LanguageSubtag(code.upper())
                self.assertIs(candidate.reference, retirement)

    def test_bibliographic_aliases_are_not_exact_references(self) -> None:
        """
        Reject bibliographic codes even when both ISO tables resolve them.
        """
        for code in (
            'ger',
            'fre',
        ):
            with self.subTest(code=code):
                self.assertNotEqual(iso639_2.LANGUAGES[code].code, code)
                self.assertNotEqual(iso639_3.LANGUAGES[code].code, code)
                with self.assertRaisesRegex(ValueError, code):
                    language.LanguageSubtag(code).reference

    def test_current_two_letter_assignment_precedes_retirement(self) -> None:
        """
        Prefer an exact assignment if a retired two-letter code is reused.
        """
        assignment = iso639_1.ISO6391Language('iw', 'Test language')
        assignments = {
            'iw': assignment,
        }
        with patch.object(iso639_1, 'LANGUAGES', assignments):
            self.assertIs(language.LANGUAGES['iw'].reference, assignment)

    def test_three_letter_precedence_after_an_alias(self) -> None:
        """
        Skip aliases and prefer languages, then groups, then retirements.
        """
        aliases = {
            'mol': iso639_2.LANGUAGES['ron'],
        }
        assignment = replace(iso639_3.LANGUAGES['ron'], _alpha3='mol')
        assignments = {
            'mol': assignment,
        }
        group = replace(iso639_5.LANGUAGES['aav'], _alpha3='mol')
        groups = {
            'mol': group,
        }
        candidate = language.LanguageSubtag('MoL')
        with (
            patch.object(iso639_2, 'LANGUAGES', aliases),
            patch.object(iso639_5, 'LANGUAGES', groups),
        ):
            with patch.object(iso639_3, 'LANGUAGES', assignments):
                self.assertIs(candidate.reference, assignment)
            self.assertIs(candidate.reference, group)

    def test_supplemental_assignment_is_a_last_resort(self) -> None:
        """
        Use the supplemental record only while the ISO tables omit asw.
        """
        record = language.LANGUAGES['asw']
        self.assertIsInstance(record.reference, language.ISO639SupplementalLanguage)
        self.assertEqual(record.reference.name, 'Australian Indigenous Sign Languages')
        self.assertEqual(record.reference.scope, 'collective')
        retirement = replace(iso639_3.RETIREMENTS['mol'], _alpha3='asw')
        retirements = {
            'asw': retirement,
        }
        with patch.object(iso639_3, 'RETIREMENTS', retirements):
            self.assertIs(record.reference, retirement)


class LanguageScopeTests(TestCase):
    """
    Compare scope and macrolanguage membership with the original IANA fields.
    """

    def test_every_registration_has_exactly_one_iana_scope(self) -> None:
        """
        Treat an absent Scope field as individual, including on deprecated codes.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['language']
        for code, fields in records.items():
            with self.subTest(code=code):
                entry = language.LANGUAGES[code]
                scope = iana.registry_value(fields, 'Scope') or 'individual'
                predicates = {
                    'individual': entry.is_individual,
                    'macrolanguage': entry.is_macrolanguage,
                    'collection': entry.is_collection,
                    'special': entry.is_special,
                    'private-use': entry.is_private_use,
                }
                self.assertTrue(predicates[scope])
                self.assertEqual(sum(predicates.values()), 1)

    def test_every_macrolanguage_link_resolves_to_the_shared_record(self) -> None:
        """
        Follow only explicit IANA relationships, including on deprecated codes.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['language']
        for code, fields in records.items():
            with self.subTest(code=code):
                entry = language.LANGUAGES[code]
                parent = iana.registry_value(fields, 'Macrolanguage')
                self.assertEqual(entry.macrolanguage, parent or None)
                if not parent:
                    self.assertIsNone(entry.macrolanguage_subtag)
                    continue
                self.assertIs(entry.macrolanguage_subtag, language.LANGUAGES[parent])
                self.assertTrue(entry.macrolanguage_subtag.is_macrolanguage)

    def test_special_purpose_identifiers(self) -> None:
        """
        Restrict special scope to the four designated identifiers.
        """
        expected = {
            'mis',
            'mul',
            'und',
            'zxx',
        }
        special = {
            code for code, entry in language.LANGUAGES.items() if entry.is_special
        }
        self.assertEqual(special, expected)

    def test_private_use_range_contains_exactly_qaa_through_qtz(self) -> None:
        """
        Generate the expected identifiers independently of range expansion.
        """
        expected = {
            f'q{middle}{last}'
            for middle, last in product(ascii_lowercase, repeat=2)
            if middle <= 't'
        }
        private_codes = {
            code for code, entry in language.LANGUAGES.items() if entry.is_private_use
        }
        self.assertEqual(len(private_codes), 520)
        self.assertEqual(private_codes, expected)
        for code in sorted(private_codes):
            with self.subTest(code=code):
                entry = language.LANGUAGES[code.upper()]
                self.assertEqual(entry.code, code)
                self.assertTrue(entry.is_valid)
                self.assertIs(entry.reference, iso639_2.LANGUAGES[code])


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
        Verify exact links across the ISO tables.
        """
        languages = iana.IanaSubtagRegistry().languages
        self.assertIs(languages['EN'].reference, iso639_1.LANGUAGES['en'])
        self.assertIs(languages['haw'].reference, iso639_2.LANGUAGES['haw'])
        self.assertIs(languages['yue'].reference, iso639_3.LANGUAGES['yue'])
        self.assertIs(languages['aav'].reference, iso639_5.LANGUAGES['aav'])
        self.assertIs(languages['iw'].reference, iso639_1.RETIREMENTS['iw'])
        self.assertEqual(languages['iw'].preferred_value, 'he')

    def test_tags_and_registries_share_original_language_records(self) -> None:
        """
        Retain the original record when rendering applies a replacement.
        """
        first = iana.IanaSubtagRegistry()
        second = iana.IanaSubtagRegistry()
        self.assertIs(iana.LANGUAGES, language.LANGUAGES)
        self.assertIs(first.languages, language.LANGUAGES)
        self.assertIs(second.languages, first.languages)
        original = first.languages['iW']
        self.assertEqual(original.code, 'iw')
        self.assertIs(second.languages['IW'], original)
        self.assertIs(language.LANGUAGES['iw'], original)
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
            'zz',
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


class LanguageCanonicalizationTests(TestCase):
    """
    Verify preferred values and script omission against the original records.
    """

    def test_bundled_preferred_values_preserve_original_registrations(self) -> None:
        """
        Follow raw IANA replacements independently, including absent replacements.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['language']
        for code, fields in records.items():
            with self.subTest(code=code):
                entry = language.LANGUAGES[code]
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
                    expected = records[expected]['Preferred-Value'][0].lower()

                self.assertEqual(entry.canonical_code, expected)
                self.assertEqual(str(entry), expected)
                self.assertEqual(str(language.LANGUAGES[expected]), expected)
                if entry.deprecated is None:
                    continue

                tag = iana.LanguageTag(code.upper(), canonicalize=False)
                self.assertTrue(tag.is_valid)
                self.assertEqual(str(tag), code)
                self.assertEqual(str(tag.language), expected)
                tag.canonicalize = True
                self.assertEqual(str(tag), expected)
                self.assertIs(tag.language, entry)
                self.assertEqual(tag.language.code, code)
                self.assertEqual(tag.language.reference.code, code)

    def test_only_final_preferred_language_controls_script_omission(self) -> None:
        """
        Follow mixed-case replacements before comparing the default script.
        """
        records = {
            'aa': language.LanguageSubtag(
                'aa', preferred_value='BB', suppress_script='Cyrl'
            ),
            'bb': language.LanguageSubtag(
                'bb', preferred_value='Cc', suppress_script='Grek'
            ),
            'cc': language.LanguageSubtag('cc', suppress_script='Latn'),
        }
        with patch.object(language, 'LANGUAGES', records):
            original = records['aa']
            self.assertEqual(original.canonical_code, 'cc')
            self.assertEqual(str(original), 'cc')
            self.assertTrue(original.suppresses_script('Cyrl'))
            self.assertFalse(original.suppresses_script('Latn'))
            cases = {
                'aa-Cyrl': 'cc-Cyrl',
                'aa-Grek': 'cc-Grek',
                'aa-Latn': 'cc',
            }
            for source, target in cases.items():
                with self.subTest(source=source):
                    tag = iana.LanguageTag(source)
                    self.assertEqual(str(tag), target)
                    self.assertIs(tag.language, original)
                    tag.canonicalize = False
                    self.assertEqual(str(tag), source)
                    self.assertEqual(str(tag.language), 'cc')

    def test_cycles_affect_only_canonical_rendering(self) -> None:
        """
        Reject self-references and cycles reached after a noncyclic prefix.
        """
        for replacement in (
            'AA',
            'BB',
            'Cc',
        ):
            records = {
                'aa': language.LanguageSubtag('aa', preferred_value='BB'),
                'bb': language.LanguageSubtag('bb', preferred_value='Cc'),
                'cc': language.LanguageSubtag('cc', preferred_value=replacement),
            }
            with (
                self.subTest(replacement=replacement),
                patch.object(language, 'LANGUAGES', records),
            ):
                tag = iana.LanguageTag('aa', canonicalize=False)
                self.assertTrue(tag.is_valid)
                self.assertEqual(str(tag), 'aa')
                with self.assertRaisesRegex(ValueError, 'cycle'):
                    _ = tag.language.canonical_code
                with self.assertRaisesRegex(ValueError, 'cycle'):
                    str(tag.language)
                tag.canonicalize = True
                with self.assertRaisesRegex(ValueError, 'cycle'):
                    str(tag)
                self.assertIs(tag.language, records['aa'])

    def test_script_matching_uses_original_registry_fields(self) -> None:
        """
        Match the original default script independently of preferred values.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['language']
        for code, fields in records.items():
            with self.subTest(code=code):
                entry = language.LANGUAGES[code]
                script = iana.registry_value(fields, 'Suppress-Script')
                self.assertEqual(entry.suppress_script, script or None)
                if script:
                    self.assertTrue(entry.suppresses_script(script.swapcase()))
                if script == 'Latn':
                    other = 'Cyrl'
                else:
                    other = 'Latn'
                self.assertFalse(entry.suppresses_script(other))

    def test_script_omission_respects_alternative_and_required_prefixes(self) -> None:
        """
        Allow a shorter Serbian prefix but preserve Latn for Japanese Hepburn.
        """
        records = {
            'sr': replace(language.LANGUAGES['sr'], suppress_script='Latn'),
            'ja': replace(language.LANGUAGES['ja'], suppress_script='Latn'),
        }
        cases = {
            'sr-Latn-ekavsk': 'sr-ekavsk',
            'ja-Latn-hepburn-heploc': 'ja-Latn-hepburn-alalc97',
        }
        with patch.object(language, 'LANGUAGES', records):
            for source, target in cases.items():
                with self.subTest(source=source):
                    tag = iana.LanguageTag(source)
                    self.assertTrue(tag.language.suppresses_script('Latn'))
                    self.assertEqual(str(tag), target)
                    self.assertEqual(str(iana.LanguageTag(target)), target)
                    self.assertEqual(tag.script.code, 'Latn')
                    tag.canonicalize = False
                    self.assertEqual(str(tag), source)


class ExtendedLanguageTests(TestCase):
    """
    Check extended language prefixes and replacements against the original language.
    """

    def test_all_extended_languages_preserve_the_original_primary_record(self) -> None:
        """
        Keep the primary record in both constructors and rendering modes.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        self.assertEqual(set(iana.EXTLANGS), set(records['extlang']))
        for code, fields in records['extlang'].items():
            prefix = fields['Prefix'][0]
            source = prefix + '-' + code
            with self.subTest(source=source):
                original = language.LANGUAGES[prefix]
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
                    self.assertEqual(str(tag), source)
                    tag.canonicalize = True
                    self.assertEqual(str(tag), expected)
                    self.assertIs(tag.language, original)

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


class VariantLanguageTests(TestCase):
    """
    Check variant compatibility and rendering against the original primary language.
    """

    def test_every_registered_variant_prefix_exposes_its_primary_language(self) -> None:
        """
        Exercise every prefix, including alternatives and preceding variants.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['variant']
        for code, fields in records.items():
            for prefix in fields.get('Prefix', ()):
                source = prefix + '-' + code
                with self.subTest(source=source):
                    tag = iana.LanguageTag(source.swapcase(), canonicalize=False)
                    primary = prefix.partition('-')[0]
                    self.assertIs(tag.language, language.LANGUAGES[primary])
                    self.assertIn(code, tag.variants)
                    self.assertTrue(tag.variants.is_valid)
                    self.assertTrue(tag.is_valid)
                    self.assertEqual(str(tag), source)

    def test_variant_prefix_uses_the_supplied_language_before_replacement(self) -> None:
        """
        Distinguish the original and preferred languages using disjoint prefixes.
        """
        original = replace(language.LANGUAGES['en'], preferred_value='sl')
        records = {
            'en': original,
            'sl': language.LANGUAGES['sl'],
        }
        cases = {
            'scouse': True,
            'rozaj': False,
        }
        with patch.object(language, 'LANGUAGES', records):
            self.assertEqual(original.canonical_code, 'sl')
            for code, compatible in cases.items():
                with self.subTest(variant=code):
                    variants = [
                        code,
                    ]
                    for tag in (
                        iana.LanguageTag('en-' + code),
                        iana.LanguageTag(language='en', variants=variants),
                    ):
                        self.assertEqual(tag.variants.is_valid, compatible)
                        self.assertEqual(tag.is_valid, compatible)
                        self.assertIs(tag.language, original)

    def test_invalid_variant_combinations_preserve_the_primary_record(self) -> None:
        """
        Reject incompatible prefixes, out-of-order variants and duplicate codes.
        """
        for source in (
            'en-rozaj',
            'en-US-newfound',
            'ja-Jpan-hepburn',
            'ja-Latn-heploc',
            'sl-IT-biske-rozaj',
            'sl-rozaj-ROZAJ',
            'ja-Latn-hepburn-heploc-alalc97',
        ):
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                original = language.LANGUAGES[source.partition('-')[0]]
                self.assertFalse(tag.variants.is_valid)
                self.assertFalse(tag.is_valid)
                with self.assertRaises(ValueError):
                    str(tag)
                self.assertIs(tag.language, original)

    def test_canonical_rendering_preserves_original_language_and_variants(self) -> None:
        """
        Apply preferred values and omit default scripts while keeping valid prefixes.
        """
        cases = {
            'iw-Hebr-fonipa': 'he-fonipa',
            'sgn-ase-blasl': 'ase-blasl',
            'en-Latn-CA-newfound': 'en-CA-newfound',
            'sl-Latn-IT-rozaj-biske': 'sl-IT-rozaj-biske',
            'ja-Latn-JP-hepburn-heploc': 'ja-Latn-JP-hepburn-alalc97',
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                original = language.LANGUAGES[source.partition('-')[0]]
                self.assertTrue(tag.variants.is_valid)
                self.assertEqual(str(tag), expected)
                self.assertIs(tag.language, original)
                tag.canonicalize = False
                self.assertEqual(str(tag), source)


class LanguageTagLanguageTests(TestCase):
    """
    Exercise primary language extraction separately from whole-tag validity.
    """

    def test_every_registered_language_as_a_complete_tag_and_component(self) -> None:
        """
        Resolve each original identifier in either constructor, including und.
        """
        for code, entry in language.LANGUAGES.items():
            with self.subTest(code=code):
                for tag in (
                    iana.LanguageTag(code.upper()),
                    iana.LanguageTag(language=code.capitalize()),
                ):
                    self.assertTrue(tag.is_valid)
                    self.assertIs(tag.language, entry)

    def test_complete_tags_expose_only_the_initial_language(self) -> None:
        """
        Keep the primary language separate from later codes in a regular tag.
        """
        for source in (
            'dE-Latn-DE-1901-u-kn-x-en',
            'DE-t-en-US',
            'de-x-fr-de',
        ):
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                self.assertTrue(tag.is_valid)
                self.assertIs(tag.language, language.LANGUAGES['de'])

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
            'x',
            'e1',
            'Abcdefghi',
            'en-US',
            'art-lojban',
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

    def test_parseable_invalid_tags_preserve_unregistered_candidates(self) -> None:
        """
        Keep the original spelling even when lowercasing hides a lookalike.
        """
        for code in (
            'EnG',
            'qZz',
            'aBCDefGh',
            'Ko',
        ):
            with self.subTest(code=code):
                tag = iana.LanguageTag(f'{code}-US')
                self.assertFalse(tag.is_valid)
                self.assertEqual(tag.language.code, code)
                self.assertFalse(tag.language.is_valid)
                self.assertEqual(tag.language.is_well_formed, code.isascii())

    def test_invalid_neighbors_preserve_a_recognizable_language(self) -> None:
        """
        Retain a registered language despite invalid subtags or arguments.
        """
        for tag in (
            iana.LanguageTag('EN-abc'),
            iana.LanguageTag('En-zzzzz'),
            iana.LanguageTag('en-u-kn-u-kn'),
            iana.LanguageTag(language='EN', region='invalid'),
            iana.LanguageTag(language='en', script='Latn-US'),
        ):
            self.assertFalse(tag.is_valid)
            self.assertIs(tag.language, language.LANGUAGES['en'])

    def test_unparseable_complete_tags_have_no_language(self) -> None:
        """
        Avoid recovering a language from a partial match.
        """
        for source in (
            '',
            'e-US',
            'abcdefghi-US',
            'en--US',
            'en-US-Latn',
            'en-x',
            'en-u',
            'i-unknown',
        ):
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                self.assertFalse(tag.is_valid)
                self.assertIsNone(tag.language)

    def test_other_components_cannot_supply_a_missing_language(self) -> None:
        """
        Keep misplaced codes in their supplied fields even if they form a tag.
        """
        variants = [
            'en',
        ]
        extensions = [
            (
                'u',
                'kn',
            ),
        ]
        for tag in (
            iana.LanguageTag(extlang='yue'),
            iana.LanguageTag(script='en'),
            iana.LanguageTag(region='US'),
            iana.LanguageTag(variants=variants),
            iana.LanguageTag(extensions=extensions),
            iana.LanguageTag(grandfathered='en-US'),
        ):
            self.assertFalse(tag.is_valid)
            self.assertIsNone(tag.language)
        with self.assertRaises(TypeError):
            iana.LanguageTag('en-US', language='en')

    def test_absent_and_explicit_undetermined_language(self) -> None:
        """
        Distinguish an explicit undetermined language from missing input.
        """
        for tag in (
            iana.LanguageTag('x-und'),
            iana.LanguageTag('X-en-US'),
            iana.LanguageTag(),
        ):
            self.assertIsNone(tag.language)
        self.assertIs(iana.LanguageTag('UND').language, language.LANGUAGES['und'])

    def test_grandfathered_tags_preserve_whole_tag_rules(self) -> None:
        """
        Expose the initial language while rendering the whole registration.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['grandfathered']
        for source, fields in records.items():
            code = source.partition('-')[0]
            if code == 'i':
                expected = None
            else:
                expected = language.LANGUAGES[code]
            target = iana.registry_value(fields, 'Preferred-Value') or source
            for tag in (
                iana.LanguageTag(source.upper()),
                iana.LanguageTag(grandfathered=source.swapcase()),
            ):
                with self.subTest(source=source):
                    self.assertTrue(tag.is_valid)
                    self.assertEqual(str(tag), target)
                    tag.canonicalize = False
                    self.assertEqual(str(tag), source)
                    self.assertIs(tag.language, expected)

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
        self.assertIs(tag.language, language.LANGUAGES['art'])

    def test_redundant_tags_retain_the_original_primary_language(self) -> None:
        """
        Keep the registered prefix even when rendering replaces the whole tag.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['redundant']
        for source, fields in records.items():
            with self.subTest(source=source):
                tag = iana.LanguageTag(source.swapcase(), canonicalize=False)
                self.assertTrue(tag.is_valid)
                self.assertEqual(str(tag), source)
                expected = language.LANGUAGES[source.partition('-')[0]]
                self.assertIs(tag.language, expected)
                tag.canonicalize = True
                rendered = str(tag)
                preferred = iana.registry_value(fields, 'Preferred-Value')
                if preferred:
                    self.assertEqual(rendered, preferred)
                else:
                    self.assertIs(iana.LanguageTag(rendered).language, expected)
                self.assertIs(tag.language, expected)
