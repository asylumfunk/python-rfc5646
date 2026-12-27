"""
Test primary language references against the bundled ISO 639 tables.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from rfc5646.language import iso639_1
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.subtag import iana
from rfc5646.subtag import language


class LanguageSubtagTests(TestCase):
    """
    Verify exact ISO lookups and validation during registry indexing.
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
        self.assertIs(languages['EN'].language, iso639_1.LANGUAGES['en'])
        self.assertIs(languages['haw'].language, iso639_2.LANGUAGES['haw'])
        self.assertIs(languages['yue'].language, iso639_3.LANGUAGES['yue'])
        self.assertIs(languages['aav'].language, iso639_5.LANGUAGES['aav'])
        self.assertIs(languages['iw'].language, iso639_1.RETIREMENTS['iw'])
        self.assertEqual(languages['iw'].preferred_value, 'he')
        self.assertEqual(
            languages['asw'].language.name, 'Australian Indigenous Sign Languages'
        )
        private_codes = {code for code in languages if 'qaa' <= code <= 'qtz'}
        self.assertEqual(len(private_codes), 520)
        for code in private_codes:
            with self.subTest(code=code):
                self.assertIs(languages[code].language, iso639_2.LANGUAGES[code])

    def test_rejects_invalid_primary_language_links(self) -> None:
        """
        Report aliases and unresolved codes with the snapshot path.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'languages.txt'
        self.enterContext(patch.object(language, 'BUNDLED_REGISTRY_PATH', path))
        self.enterContext(
            patch.object(
                iana, '_load_bundled_registry', lambda: iana.read_registry(path)
            )
        )
        for code in (
            'ger',
            'qzz',
            'zzzz',
        ):
            with self.subTest(code=code):
                path.write_text(
                    'File-Date: 2026-11-18\n%%\nType: language\n'
                    f'Subtag: {code}\nDescription: Invalid test subtag\n',
                    encoding='utf-8',
                )
                with self.assertRaisesRegex(ValueError, rf'languages\.txt.*{code}'):
                    len(iana.IanaSubtagRegistry().languages)
