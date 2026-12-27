"""
Test primary language references against the bundled ISO 639 tables.
"""

from unittest import TestCase
from unittest.mock import patch

from rfc5646.language import iso639_1
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.language.common import LanguageCollection
from rfc5646.subtag import iana
from rfc5646.subtag import language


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
