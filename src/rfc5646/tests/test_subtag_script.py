"""
Test script syntax, registry records and language tag behavior.
"""

from dataclasses import replace
from datetime import date
from itertools import product
from pathlib import Path
from string import ascii_lowercase
from subprocess import run
from sys import executable
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest import TestCase
from unittest.mock import patch

from rfc5646.script import iso15924
from rfc5646.script.common import ScriptCollection
from rfc5646.subtag import iana
from rfc5646.subtag import language as language_subtags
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


class ScriptIntegrationTests(TestCase):
    """
    Check lazy loading and record identity across the bundled script registries.
    """

    def _run_in_fresh_interpreter(self, program: str) -> None:
        """
        Isolate lazy-loading checks from registries cached by earlier tests.

        Args:
            program: Indented Python source containing the import checks.
        """
        run(
            [
                executable,
                '-B',
                '-c',
                dedent(program),
            ],
            check=True,
        )

    def test_script_lookup_before_iana_import(self) -> None:
        """
        Load a script independently and reuse it after importing the tag parser.
        """
        self._run_in_fresh_interpreter(
            """
            import sys
            from rfc5646.subtag import script
            from rfc5646.script import iso15924

            assert script.ScriptSubtag('latn', (), None).is_well_formed
            assert '_entries' not in vars(script.SCRIPTS)
            assert '_scripts' not in vars(iso15924.SCRIPTS)
            entry = script.SCRIPTS['latn']
            assert entry.reference is iso15924.SCRIPTS['Latn']
            assert 'rfc5646.subtag.iana' not in sys.modules

            from rfc5646.subtag import iana
            assert iana.LanguageTag('en-Latn').script is entry
            """
        )

    def test_absent_and_malformed_scripts_skip_loading(self) -> None:
        """
        Defer both script indexes until a well-formed script needs a lookup.
        """
        self._run_in_fresh_interpreter(
            """
            from rfc5646.subtag import iana
            from rfc5646.script import iso15924

            registry = iana.IanaSubtagRegistry()
            assert iana.LanguageTag('en-US').script is None
            malformed = iana.LanguageTag(language='en', script='La1n')
            assert not malformed.script.is_valid
            assert '_entries' not in vars(registry.scripts)
            assert '_scripts' not in vars(iso15924.SCRIPTS)

            tag = iana.LanguageTag('sr-Cyrl')
            assert tag.script is registry.scripts['cyrl']
            assert tag.script.reference is iso15924.SCRIPTS['Cyrl']
            """
        )

    def test_locale_script_values_use_iso_records(self) -> None:
        """
        Resolve Unicode script values independently of core IANA registration.
        """
        with patch.object(script, 'SCRIPTS', {}):
            tag = iana.LanguageTag('en-u-dx-thai-kr-latn')
            self.assertTrue(tag.is_valid)
            self.assertIsNone(tag.script)
            self.assertIs(tag.extensions.u['dx'][0].reference, iso15924.SCRIPTS['Thai'])
            self.assertIs(tag.extensions.u['kr'][0].reference, iso15924.SCRIPTS['Latn'])

    def test_bundled_script_records_and_references(self) -> None:
        """
        Share each IANA record and its exact ISO reference in both tag forms.
        """
        registry = iana.IanaSubtagRegistry()
        self.assertIs(iana.SCRIPTS, script.SCRIPTS)
        self.assertIs(registry.scripts, script.SCRIPTS)
        for code, entry in script.SCRIPTS.items():
            with self.subTest(code=code):
                self.assertIsInstance(entry, script.ScriptSubtag)
                self.assertEqual(entry.code, code)
                self.assertIs(registry.scripts[code.upper()], entry)
                self.assertIs(entry.reference, iso15924.SCRIPTS[code])
                self.assertEqual(entry.reference.code, code)
                for tag in (
                    iana.LanguageTag('und-' + code.lower()),
                    iana.LanguageTag(language='und', script=code.upper()),
                ):
                    self.assertTrue(tag.is_valid)
                    self.assertIs(tag.script, entry)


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
            self.assertIs(tag.language, iana.LANGUAGES['en'])
            tag.canonicalize = False
            self.assertEqual(str(tag), 'en-Latn-US')
            self.assertIs(tag.script, script.SCRIPTS['Latn'])
            with self.assertRaises(AttributeError):
                tag.script = None

    def test_absent_script(self) -> None:
        """
        Leave the script absent even for languages with a default script.
        """
        private_use = [
            'Latn',
        ]
        for tag in (
            iana.LanguageTag('en'),
            iana.LanguageTag(language='en', region='US'),
            iana.LanguageTag('de-1901'),
            iana.LanguageTag('en-t-sr-latn'),
            iana.LanguageTag('en-u-kr-cyrl'),
            iana.LanguageTag('x-latn'),
            iana.LanguageTag(private_use=private_use),
            iana.LanguageTag('en-x-latn'),
            iana.LanguageTag(language='en', private_use=private_use),
        ):
            self.assertTrue(tag.is_valid)
            self.assertIsNone(tag.script)

    def test_grandfathered_tags_have_no_script(self) -> None:
        """
        Treat every grandfathered registration as a whole tag in either form.
        """
        for code in iana.GRANDFATHERED:
            with self.subTest(code=code):
                for tag in (
                    iana.LanguageTag(code.upper()),
                    iana.LanguageTag(grandfathered=code),
                ):
                    self.assertTrue(tag.is_valid)
                    self.assertIsNone(tag.script)

    def test_script_respects_component_boundaries(self) -> None:
        """
        Reject misplaced scripts without recovering them from other fields.
        """
        variants = [
            'Latn',
        ]
        for field, tag in (
            ('language', iana.LanguageTag(language='en-Latn')),
            ('extlang', iana.LanguageTag(language='en', extlang='Latn')),
            ('region', iana.LanguageTag(language='en', region='Latn')),
            ('variants', iana.LanguageTag(language='en', variants=variants)),
            ('grandfathered', iana.LanguageTag(grandfathered='en-Latn')),
            ('after region', iana.LanguageTag('en-US-Latn')),
            ('duplicate', iana.LanguageTag('en-Latn-Latn')),
        ):
            with self.subTest(field=field):
                self.assertFalse(tag.is_valid)
                self.assertIsNone(tag.script)
        with self.assertRaises(TypeError):
            iana.LanguageTag('en', script='Latn')

    def test_explicit_script_survives_invalid_components(self) -> None:
        """
        Preserve the script argument even when another field contains a script.
        """
        for tag in (
            iana.LanguageTag(script='Cyrl'),
            iana.LanguageTag(language='en-Latn', script='Cyrl'),
            iana.LanguageTag(language='sr', script='Cyrl', region='Latn'),
        ):
            self.assertFalse(tag.is_valid)
            self.assertIs(tag.script, script.SCRIPTS['Cyrl'])

    def test_script_is_independent_of_extensions_and_private_use(self) -> None:
        """
        Keep the core script distinct from transformed and Unicode scripts.
        """
        extensions = (
            ('t', 'sr-Latn'),
            ('u', 'kr-Cyrl'),
        )
        private_use = [
            'Arab',
        ]
        for tag in (
            iana.LanguageTag('zh-yue-hANT-HK-t-sr-latn-u-kr-cyrl-x-arab'),
            iana.LanguageTag(
                language='zh',
                extlang='yue',
                script='hANT',
                region='HK',
                extensions=extensions,
                private_use=private_use,
            ),
        ):
            self.assertTrue(tag.is_valid)
            self.assertIs(tag.script, script.SCRIPTS['Hant'])
            self.assertIs(tag.extensions.t.source.script, script.SCRIPTS['Latn'])
            self.assertIs(tag.extensions.u['kr'][0].reference, iso15924.SCRIPTS['Cyrl'])

        for tag in (
            iana.LanguageTag('en-t-sr-latn-u-kr-cyrl-x-arab'),
            iana.LanguageTag(
                language='en', extensions=extensions, private_use=private_use
            ),
        ):
            self.assertTrue(tag.is_valid)
            self.assertIsNone(tag.script)

    def test_invalid_extension_does_not_replace_script(self) -> None:
        """
        Keep the original script when an extension contains an unknown script.
        """
        for source in (
            'en-Latn-t-sr-abcd',
            'en-Latn-u-kr-abcd',
        ):
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                self.assertFalse(tag.is_valid)
                self.assertIs(tag.script, script.SCRIPTS['Latn'])

    def test_invalid_script_remains_inspectable(self) -> None:
        """
        Distinguish unknown registrations from malformed script arguments.
        """
        for tag, code, well_formed in (
            (iana.LanguageTag('en-aBcD'), 'aBcD', True),
            (iana.LanguageTag(language='en', script='aBcD'), 'aBcD', True),
            (iana.LanguageTag('en-Kana'), 'Kana', False),
            (iana.LanguageTag(language='en', script='Latn-US'), 'Latn-US', False),
            (iana.LanguageTag(language='en', script='US'), 'US', False),
            (iana.LanguageTag(language='de', script='1901'), '1901', False),
            (iana.LanguageTag(language='en', script='La1n'), 'La1n', False),
            (iana.LanguageTag(language='en', script=''), '', False),
            (iana.LanguageTag(language='en', script='Kana'), 'Kana', False),
        ):
            with self.subTest(code=code, tag=tag):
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


class ScriptCanonicalizationTests(TestCase):
    """
    Check script replacements and language-dependent suppression.
    """

    def _script_registry(
        self, replacements: dict[str, str]
    ) -> iana.RegistryCollection[script.ScriptSubtag]:
        """
        Build a case-insensitive registry with synthetic preferred values.

        Args:
            replacements: Original codes mapped to their immediate replacements.

        Returns:
            Script records for the supplied chain, including its final target.
        """
        records: iana.Registry = {
            'script': {},
        }
        targets = {value.title() for value in replacements.values()}
        for code in sorted(replacements.keys() | targets):
            fields: iana.RegistryRecord = {
                'Description': [
                    code,
                ],
            }
            if code in replacements:
                fields['Preferred-Value'] = [
                    replacements[code],
                ]
            records['script'][code] = fields
        return iana.RegistryCollection(lambda: records, script.ScriptSubtag)

    def test_preferred_script_chain_preserves_original(self) -> None:
        """
        Follow successive replacements before testing the language default.
        """
        replacements = {
            'Cyrl': 'Grek',
            'Grek': 'lAtN',
        }
        entries = self._script_registry(replacements)
        with patch.object(script, 'SCRIPTS', entries):
            original = entries['Cyrl']
            self.assertEqual(original.preferred_value, 'Grek')
            self.assertEqual(original.canonical_code, 'Latn')
            self.assertEqual(str(original), 'Latn')
            self.assertIs(original.reference, iso15924.SCRIPTS['Cyrl'])
            for language, expected in (
                ('sr', 'sr-Latn'),
                ('en', 'en'),
            ):
                with self.subTest(language=language):
                    tag = iana.LanguageTag(language=language, script='cYrL')
                    self.assertEqual(str(tag), expected)
                    self.assertIs(tag.script, original)
                    tag.canonicalize = False
                    self.assertEqual(str(tag), f'{language}-Cyrl')
                    self.assertEqual(str(tag.script), 'Latn')

    def test_preferred_script_cycle(self) -> None:
        """
        Reject cycles during canonicalization while retaining conventional case.
        """
        replacements = {
            'Cyrl': 'Grek',
            'Grek': 'cYrL',
        }
        with patch.object(script, 'SCRIPTS', self._script_registry(replacements)):
            tag = iana.LanguageTag('sr-CYRL')
            self.assertTrue(tag.is_valid)
            with self.assertRaisesRegex(ValueError, 'Preferred-Value cycle'):
                _ = tag.script.canonical_code
            with self.assertRaisesRegex(ValueError, 'Preferred-Value cycle'):
                str(tag.script)
            with self.assertRaisesRegex(ValueError, 'Preferred-Value cycle'):
                str(tag)
            tag.canonicalize = False
            self.assertEqual(str(tag), 'sr-Cyrl')

    def test_bundled_suppress_scripts(self) -> None:
        """
        Omit every registered default script only in canonical tag rendering.
        """
        for language in iana.LANGUAGES.values():
            code = language.suppress_script
            if code is None:
                continue
            with self.subTest(language=language.code, script=code):
                source = f'{language.code}-{code}'
                tag = iana.LanguageTag(source.upper())
                self.assertEqual(str(tag), str(iana.LanguageTag(language.code)))
                self.assertIs(tag.script, script.SCRIPTS[code])
                tag.canonicalize = False
                self.assertEqual(str(tag), source)

    def test_suppression_uses_resolved_language_and_preserves_suffixes(self) -> None:
        """
        Suppress only the core default script, including after language replacement.
        """
        for source, expected in (
            ('ji-Hebr', 'yi'),
            ('en-Cyrl', 'en-Cyrl'),
            ('de-Latn-1901', 'de-1901'),
            (
                'en-Latn-US-t-sr-latn-u-kr-latn-x-latn',
                'en-US-t-sr-latn-u-kr-latn-x-latn',
            ),
        ):
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                self.assertEqual(str(tag), expected)
                self.assertEqual(str(iana.LanguageTag(expected)), expected)
                tag.canonicalize = False
                self.assertEqual(str(tag), source)

    def test_whole_tag_replacements(self) -> None:
        """
        Use the replacement's script for rendering without altering the input.
        """
        for source, target in (
            ('zh-cmn-Hans', 'cmn-Hans'),
            ('zh-cmn-Hant', 'cmn-Hant'),
        ):
            self.assertEqual(str(iana.LanguageTag(source)), target)

        for source, target, original in (
            ('sr-RS', 'sr-Cyrl-RS', None),
            ('sr-Latn', 'sr', script.SCRIPTS['Latn']),
            ('sr-Cyrl', 'sr-Latn', script.SCRIPTS['Cyrl']),
        ):
            replacements = {
                source.lower(): iana.RedundantTag(
                    source, (), None, preferred_value=target
                ),
            }
            with (
                self.subTest(source=source),
                patch.object(iana, 'REDUNDANT', replacements),
            ):
                tag = iana.LanguageTag(source)
                self.assertEqual(str(tag), target)
                self.assertIs(tag.script, original)
                tag.canonicalize = False
                self.assertEqual(str(tag), source)

    def test_suppression_preserves_required_variant_prefix(self) -> None:
        """
        Keep Latn when removing it would invalidate the ja-Latn-hepburn prefix.
        """
        languages = {
            'ja': replace(iana.LANGUAGES['ja'], suppress_script='Latn'),
        }
        with patch.object(language_subtags, 'LANGUAGES', languages):
            self.assertEqual(str(iana.LanguageTag('ja-Latn')), 'ja')
            tag = iana.LanguageTag('ja-Latn-hepburn-x-latn')
            self.assertTrue(tag.variants.is_valid)
            self.assertEqual(str(tag), 'ja-Latn-hepburn-x-latn')

    def test_preferred_script_must_preserve_variant_prefix(self) -> None:
        """
        Reject a canonical result that would break a valid original prefix.
        """
        replacements = {
            'Latn': 'Cyrl',
        }
        with patch.object(script, 'SCRIPTS', self._script_registry(replacements)):
            tag = iana.LanguageTag('ja-Latn-hepburn')
            self.assertTrue(tag.is_valid)
            self.assertEqual(str(tag.script), 'Cyrl')
            with self.assertRaisesRegex(ValueError, 'ja-Cyrl-hepburn'):
                str(tag)
            tag.canonicalize = False
            self.assertEqual(str(tag), 'ja-Latn-hepburn')

    def test_extension_scripts_cannot_satisfy_variant_prefix(self) -> None:
        """
        Require the Latin script in the core tag for Hepburn romanization.
        """
        for source in (
            'ja-Jpan-hepburn-t-ja-latn',
            'ja-hepburn-u-kr-latn',
        ):
            with self.subTest(source=source):
                tag = iana.LanguageTag(source)
                self.assertFalse(tag.variants.is_valid)
                with self.assertRaises(ValueError):
                    str(tag)
