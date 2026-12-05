"""
Test file-backed script collections and their combined view.
"""

from pathlib import Path
from string import ascii_lowercase
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from django_media_tracker.apps.locales import script
from django_media_tracker.apps.locales.script import iso15924
from django_media_tracker.apps.locales.script import unicode_cldr
from django_media_tracker.apps.locales.script.common import ScriptCollection


class ScriptDataTests(TestCase):
    """
    Exercise the script collections without a database or downloaded files.
    """

    def setUp(self) -> None:
        """
        Write representative ISO and CLDR snapshots with overlapping codes.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        self.iso_path = root / 'scripts.txt'
        self.iso_path.write_text(
            '# ISO 15924\n\n'
            'Arab;160;Arabic;arabe;Arabic;1.1;2004-05-01\n'
            'Afak;439;Afaka;afaka;;;2010-12-21\n',
            encoding='utf-8',
        )
        self.cldr_path = root / 'scripts.csv'
        self.cldr_path.write_text(
            ',,,,,,,(BCP47 Desc.),,(BCP47 Desc.),,,,,,,\n'
            'WR,Name,Script_Code,Age,Size,Sample,Sample_Code,Origin Country,~Density,'
            'Likely Language,Lang_Code,ID Usage (UAX31),RTL?,LB letters?,Shaping Req?,'
            'IME?,Has Case?\n'
            '8,Arabic (CLDR),Arab,1.1,"1,245",ب,628,Saudi Arabia,1,Arabic,ar,'
            'Recommended,Yes,no,Yes,no,no\n'
            '2,Latin,Latn,1.1,"1,340",L,4C,Italy,1,English,en,Recommended,no,no,min,no,Yes\n'
            '1,Common,Zyyy,1.1,6968,@,40,n/a,n/a,n/a,n/a,Recommended,n/a,min,n/a,n/a,n/a\n',
            encoding='utf-8',
        )

    def test_code_index_loads_once_on_access(self) -> None:
        """
        Load on first use and support case-insensitive indexing and iteration.
        """
        load = Mock(side_effect=lambda: iso15924.load_scripts(self.iso_path))
        scripts = ScriptCollection(load)
        load.assert_not_called()

        self.assertEqual(scripts['arab']._numeric, '160')
        self.assertEqual(scripts['arab'].name, 'Arabic')
        self.assertFalse(hasattr(scripts['arab'], 'name_fr'))
        self.assertIn('Arab', scripts)
        self.assertIn('Afak', scripts)
        self.assertEqual(len(scripts.values()), 52)
        self.assertIsNone(scripts.get('Latn'))
        load.assert_called_once_with()

    def test_iso_fills_private_use_range(self) -> None:
        """
        Fill all 50 code slots even when the snapshot omits both endpoints.
        """
        scripts = ScriptCollection(lambda: iso15924.load_scripts(self.iso_path))
        expected_codes = [
            *(f'Qaa{letter}' for letter in ascii_lowercase),
            *(f'Qab{letter}' for letter in ascii_lowercase[:24]),
        ]
        self.assertEqual(
            {code for code in scripts if code.startswith('Qa')}, set(expected_codes)
        )
        for numeric, code in enumerate(expected_codes, start=900):
            with self.subTest(code=code):
                self.assertEqual(
                    scripts[code.lower()],
                    iso15924.ISO15924Script(
                        code,
                        str(numeric),
                        'Reserved for private use',
                        '',
                        '',
                        '2004-05-29',
                    ),
                )
        self.assertNotIn('Qaby', scripts)

    def test_iso_preserves_explicit_private_use_records(self) -> None:
        """
        Retain both endpoint records and any explicit interior record.
        """
        snapshot = (
            'Qaaa;900;Reserved for private use (start);;;;2004-05-29\n'
            'Qaba;926;Explicit interior record;;Example;1.0;2020-01-01\n'
            'Qabx;949;Reserved for private use (end);;;;2004-05-29\n'
        )
        self.iso_path.write_text(snapshot, encoding='utf-8')
        scripts = iso15924.load_scripts(self.iso_path)

        self.assertEqual(len(scripts), 50)
        for code, record in iso15924.parse_scripts(snapshot).items():
            with self.subTest(code=code):
                self.assertEqual(scripts[code], record)

    def test_cldr_preserves_metadata_and_direction(self) -> None:
        """
        Preserve quoted cells and distinguish unknown direction from non-RTL.
        """
        scripts = unicode_cldr._load_scripts(self.cldr_path)

        self.assertEqual(scripts['Arab']._size, '1,245')
        self.assertEqual(scripts['Arab']._sample, 'ب')
        self.assertIs(scripts['Arab']._rtl, True)
        self.assertIs(scripts['Arab']._line_break_letters, False)
        self.assertIs(scripts['Arab']._shaping_required, True)
        self.assertIs(scripts['Arab']._input_method_editor, False)
        self.assertIs(scripts['Latn']._rtl, False)
        self.assertIs(scripts['Latn']._has_case, True)
        self.assertEqual(scripts['Latn']._shaping_required, 'min')
        self.assertIsNone(scripts['Zyyy']._rtl)
        self.assertIsNone(scripts['Zyyy']._line_break_letters)
        self.assertIsNone(scripts['Zyyy']._shaping_required)
        self.assertIsNone(scripts['Zyyy']._input_method_editor)
        self.assertIsNone(scripts['Zyyy']._has_case)

    def test_composite_names_and_unmatched_codes(self) -> None:
        """
        Match records without dropping codes from either source.
        """
        iso_scripts = iso15924.load_scripts(self.iso_path)
        cldr_scripts = unicode_cldr._load_scripts(self.cldr_path)
        scripts = script._combine_scripts(iso_scripts, cldr_scripts)
        arabic = scripts['Arab']

        self.assertEqual(set(scripts), set(iso_scripts) | set(cldr_scripts))
        self.assertEqual(arabic.code, 'Arab')
        self.assertEqual(arabic.name, 'Arabic')
        self.assertEqual(scripts['Afak'].name, 'Afaka')
        self.assertEqual(scripts['Latn'].name, 'Latin')
        collection = ScriptCollection(lambda: scripts)
        self.assertEqual(collection['qaba'].name, 'Reserved for private use')
        self.assertFalse(hasattr(arabic, 'name_fr'))
        self.assertFalse(hasattr(arabic, 'numeric'))
        self.assertFalse(hasattr(arabic, 'rtl'))
