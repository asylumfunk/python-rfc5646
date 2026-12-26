"""
Test script syntax, registry records and language tag behavior.
"""

from datetime import date
from itertools import product
from pathlib import Path
from string import ascii_lowercase
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from rfc5646.script import iso15924
from rfc5646.script.common import ScriptCollection
from rfc5646.subtag import iana
from rfc5646.subtag import script


class ScriptSubtagTests(TestCase):
    """
    Check script registry expansion and ISO 15924 links.
    """

    def setUp(self) -> None:
        """
        Supply an isolated ISO snapshot with registered and private-use codes.
        """
        self.root = Path(self.enterContext(TemporaryDirectory()))
        iso_path = self.root / 'iso.txt'
        iso_path.write_text(
            'Latn;215;Latin;;;;2004-05-01\nKana;411;Katakana;;;;2004-05-01\n',
            encoding='utf-8',
        )
        self.iso_scripts = ScriptCollection(lambda: iso15924.load_scripts(iso_path))
        self.enterContext(patch.object(iso15924, 'SCRIPTS', self.iso_scripts))

    def script_registry(self, script_codes: tuple[str, ...]) -> iana.IanaSubtagRegistry:
        """
        Build a registry containing the requested script records.
        """
        path = self.root / 'scripts.txt'
        path.write_text(
            'File-Date: 2026-11-18\n%%\n'
            'Type: language\nSubtag: en\nDescription: English\n'
            + ''.join(
                f'%%\nType: script\nSubtag: {code}\n'
                'Description: Test script\nAdded: 2005-10-16\n'
                for code in script_codes
            ),
            encoding='utf-8',
        )

        def load() -> iana.Registry:
            """
            Read the fixture on first access, retaining script ranges.
            """
            return iana.read_registry(path, include_ranges=True)

        self.enterContext(patch.object(script, 'BUNDLED_REGISTRY_PATH', path))
        self.enterContext(patch.object(script, '_load_bundled_registry', load))
        self.enterContext(patch.object(iana, '_load_bundled_registry', load))
        scripts = iana.RegistryCollection(
            script._load_scripts, script.ScriptSubtag, validate=script._validate_script
        )
        with patch.object(script, 'SCRIPTS', scripts):
            return iana.IanaSubtagRegistry()

    def test_shares_script_collection(self) -> None:
        """
        Reuse the same collection across the module and default registries.
        """
        self.assertIs(iana.SCRIPTS, script.SCRIPTS)
        self.assertIs(iana.IanaSubtagRegistry().scripts, script.SCRIPTS)

    def test_reference_rejects_non_ascii_lookalikes(self) -> None:
        """
        Reject a dotless i before ISO lookup can normalize it to ASCII.
        """
        with patch.object(iso15924, 'SCRIPTS') as scripts:
            with self.assertRaises(ValueError):
                script.ScriptSubtag('ıtal', (), None).reference
            scripts.get.assert_not_called()

    def test_preferred_script_code(self) -> None:
        """
        Resolve replacements case-insensitively and keep unchanged spelling.
        """
        entries = {
            'abcd': script.ScriptSubtag('Abcd', (), None, preferred_value='Latn'),
        }
        with patch.object(script, 'SCRIPTS', entries):
            self.assertEqual(script.preferred_script_code('aBCd'), 'Latn')
            self.assertEqual(script.preferred_script_code('lAtN'), 'lAtN')

    def test_links_registered_script(self) -> None:
        """
        Resolve a single script through both registry modules.
        """
        registry = self.script_registry(('Latn',))
        entry = registry.scripts['latn']
        self.assertIsInstance(entry, script.ScriptSubtag)
        self.assertIs(entry.reference, self.iso_scripts['Latn'])

    def test_links_expanded_private_use_scripts(self) -> None:
        """
        Resolve every individual private-use subtag with its IANA metadata.
        """
        registry = self.script_registry(('Qaaa..Qabx',))
        scripts = registry.scripts
        public_codes = {
            'Kana',
            'Latn',
        }
        self.assertEqual(set(scripts), set(self.iso_scripts) - public_codes)
        self.assertNotIn('Qaaa..Qabx', scripts)
        for entry in scripts.values():
            with self.subTest(code=entry.code):
                self.assertIs(entry.reference, self.iso_scripts[entry.code])
                self.assertEqual(entry.added, date(2005, 10, 16))
                self.assertEqual(entry.descriptions, ('Test script',))

    def test_rejects_scripts_without_iso_match(self) -> None:
        """
        Reject unmatched scripts on first use of the script collection.
        """
        registry = self.script_registry(('Abcd',))
        self.assertIn('en', registry.languages)
        with self.assertRaisesRegex(ValueError, r'scripts\.txt.*Abcd.*ISO 15924'):
            len(registry.scripts)

    def test_rejects_non_ascii_script_range(self) -> None:
        """
        Reject Kelvin signs before case conversion turns them into ASCII k.
        """
        codes = ('Kana..Kana',)
        registry = self.script_registry(codes)
        with self.assertRaisesRegex(ValueError, r'scripts\.txt.*Kana'):
            len(registry.scripts)

    def test_rejects_duplicate_expanded_script(self) -> None:
        """
        Detect overlap with an explicit code regardless of case.
        """
        registry = self.script_registry(('Qaaa..Qabx', 'qaba'))
        with self.assertRaisesRegex(
            ValueError, 'duplicate script registry record qaba'
        ):
            len(registry.scripts)


class ScriptRegistrationTests(TestCase):
    """
    Check script syntax separately from IANA registration.
    """

    def test_all_four_letter_codes_against_snapshot(self) -> None:
        """
        Check all ASCII letter combinations against independently expanded records.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH, include_ranges=True)
        expected = set(records['script'])
        expected.remove('Qaaa..Qabx')
        expected.update('Qaa' + letter for letter in ascii_lowercase)
        expected.update('Qab' + letter for letter in ascii_lowercase if letter <= 'x')
        self.assertEqual(set(script.SCRIPTS), expected)

        for letters in product(ascii_lowercase, repeat=4):
            code = ''.join(letters)
            candidate = script.ScriptSubtag(code, (), None)
            self.assertTrue(candidate.is_well_formed, code)
            self.assertEqual(candidate.is_valid, code.title() in expected, code)

    def test_registered_codes_ignore_ascii_case(self) -> None:
        """
        Accept every casing of registered scripts, including private-use endpoints.
        """
        for code in script.SCRIPTS:
            for letters in product(*zip(code.lower(), code.upper())):
                spelling = ''.join(letters)
                candidate = script.ScriptSubtag(spelling, (), None)
                self.assertTrue(candidate.is_valid, spelling)
                self.assertEqual(candidate.code, spelling)

    def test_malformed_codes_skip_registry_lookup(self) -> None:
        """
        Reject malformed inputs before any lookup or normalization.
        """
        with patch.object(script, 'SCRIPTS') as scripts:
            for code in (
                '',
                'Lat',
                'Latnn',
                'Lat1',
                'Lat-',
                'Lat ',
                'Latn\n',
                'Latn-US',
                'Qaaa..Qabx',
                'Kana',
                'ıtal',
                'İtal',
                'ſyrc',
                'Ｌａｔｎ',
            ):
                with self.subTest(code=code):
                    candidate = script.ScriptSubtag._from_code(code)
                    self.assertEqual(candidate.code, code)
                    self.assertFalse(candidate.is_well_formed)
                    self.assertFalse(candidate.is_valid)
                    self.assertNotIn(code, iana.SCRIPTS)
            self.assertEqual(scripts.mock_calls, [])

    def test_iso_assignment_does_not_imply_registration(self) -> None:
        """
        Require IANA registration even when the original ISO record exists.
        """
        candidate = script.ScriptSubtag('lAtN', (), None)
        with patch.object(script, 'SCRIPTS', {}):
            self.assertTrue(candidate.is_well_formed)
            self.assertIs(candidate.reference, iso15924.SCRIPTS['Latn'])
            self.assertFalse(candidate.is_valid)


class LanguageTagScriptTests(TestCase):
    """
    Check script inspection, validation and rendering on language tags.
    """

    def test_explicit_script_survives_suppression(self) -> None:
        """
        Expose the same read-only script in both construction and rendering modes.
        """
        for tag in (
            iana.LanguageTag('EN-laTN-US'),
            iana.LanguageTag(language='en', script='LATN', region='US'),
        ):
            self.assertIs(tag.script, script.SCRIPTS['Latn'])
            self.assertTrue(tag.script.is_well_formed)
            self.assertTrue(tag.script.is_valid)
            self.assertEqual(tag.script.canonical_code, 'Latn')
            self.assertEqual(str(tag.script), 'Latn')
            self.assertEqual(str(tag), 'en-US')
            self.assertEqual(tag.components.language, 'en')
            self.assertFalse(hasattr(tag.components, 'script'))
            tag.canonicalize = False
            self.assertEqual(str(tag), 'en-Latn-US')
            self.assertIs(tag.script, script.SCRIPTS['Latn'])
            with self.assertRaises(AttributeError):
                tag.script = None

    def test_absent_script(self) -> None:
        """
        Ignore scripts outside the tag's script position.
        """
        for tag in (
            iana.LanguageTag('en'),
            iana.LanguageTag('x-latn'),
            iana.LanguageTag('en-t-sr-latn'),
            iana.LanguageTag('i-klingon'),
            iana.LanguageTag(language='en-Latn'),
            iana.LanguageTag(language='en', region='Latn'),
        ):
            self.assertIsNone(tag.script)

    def test_invalid_script_remains_inspectable(self) -> None:
        """
        Distinguish unknown registrations from malformed script arguments.
        """
        for tag, code, well_formed in (
            (iana.LanguageTag('en-aBcD'), 'aBcD', True),
            (iana.LanguageTag(language='en', script='La1n'), 'La1n', False),
            (iana.LanguageTag(language='en', script=''), '', False),
            (iana.LanguageTag(language='en', script='Kana'), 'Kana', False),
        ):
            with self.subTest(code=code):
                record = tag.script
                self.assertIs(record, tag.script)
                self.assertEqual(record.code, code)
                self.assertEqual(record.descriptions, ())
                self.assertEqual(record.is_well_formed, well_formed)
                self.assertFalse(record.is_valid)
                self.assertFalse(tag.is_valid)
                with self.assertRaises(ValueError):
                    str(record)
                with self.assertRaises(ValueError):
                    str(tag)

    def test_preferred_script_does_not_replace_original(self) -> None:
        """
        Follow preferred values independently of the tag's rendering mode.
        """
        records = {
            'script': {
                'Abcd': {
                    'Description': [
                        'Former script',
                    ],
                    'Preferred-Value': [
                        'Cyrl',
                    ],
                },
                'Cyrl': {
                    'Description': [
                        'Cyrillic',
                    ],
                },
            },
        }
        entries = iana.RegistryCollection(lambda: records, script.ScriptSubtag)
        original = entries['Abcd']
        with patch.object(script, 'SCRIPTS', entries):
            tag = iana.LanguageTag('sr-abcd', canonicalize=False)
            self.assertIs(tag.script, original)
            self.assertEqual(str(tag), 'sr-Abcd')
            self.assertEqual(str(tag.script), 'Cyrl')
            tag.canonicalize = True
            self.assertEqual(str(tag), 'sr-Cyrl')
            self.assertIs(tag.script, original)
