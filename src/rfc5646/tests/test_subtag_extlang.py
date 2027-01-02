"""
Test extended language registrations and their use in language tags.
"""

from unittest import TestCase

from rfc5646.subtag import extlang
from rfc5646.subtag import iana
from rfc5646.subtag import language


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
        self.assertEqual(set(iana.EXTLANGS), set(records['extlang']))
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
