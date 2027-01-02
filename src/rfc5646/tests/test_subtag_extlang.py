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

    def test_extended_language_inspection_preserves_component_boundaries(self) -> None:
        """
        Inspect a misplaced single code without merging reserved extlang slots.
        """
        misplaced = iana.LanguageTag('abcd-cmn')
        self.assertFalse(misplaced.is_valid)
        self.assertEqual(misplaced.language.code, 'abcd')
        reserved = iana.LanguageTag('zh-cmn-yue')
        self.assertFalse(reserved.is_valid)
        self.assertIsNone(reserved.language)
