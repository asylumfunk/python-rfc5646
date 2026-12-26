"""
Test IANA script records against an isolated ISO 15924 snapshot.
"""

from datetime import date
from pathlib import Path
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
        Supply an isolated ISO snapshot with a registered script and private-use codes.
        """
        self.root = Path(self.enterContext(TemporaryDirectory()))
        iso_path = self.root / 'iso.txt'
        iso_path.write_text('Latn;215;Latin;;;;2004-05-01\n', encoding='utf-8')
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
        self.assertEqual(set(scripts), set(self.iso_scripts) - {'Latn'})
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

    def test_rejects_duplicate_expanded_script(self) -> None:
        """
        Detect overlap with an explicit code regardless of case.
        """
        registry = self.script_registry(('Qaaa..Qabx', 'qaba'))
        with self.assertRaisesRegex(
            ValueError, 'duplicate script registry record qaba'
        ):
            len(registry.scripts)
