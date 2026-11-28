"""
Test file-backed script collections and their combined view.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock

from django_media_tracker.apps.locales.data.scripts import ScriptCollection
from django_media_tracker.apps.locales.data.scripts import iso15924
from django_media_tracker.apps.locales.data.scripts import meta
from django_media_tracker.apps.locales.data.scripts import unicode_cldr


class ScriptDataTests(TestCase):
    """
    Exercise the script collections without a database or downloaded files.
    """

    def setUp(self) -> None:
        """
        Write representative ISO and CLDR snapshots with overlapping codes.
        """
        root = Path(self.enterContext(TemporaryDirectory()))
        self.iso_path = root / 'scripts.json'
        self.iso_path.write_text(
            '{"scripts": ['
            '{"code":"Arab","numeric":"160","name_en":"Arabic","name_fr":"arabe",'
            '"property_value_alias":"Arabic","unicode_version":"1.1","date":"2004-05-01"},'
            '{"code":"Afak","numeric":"439","name_en":"Afaka","name_fr":"afaka",'
            '"property_value_alias":"","unicode_version":"","date":"2010-12-21"}'
            ']}',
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

        self.assertEqual(scripts['arab'].numeric, '160')
        self.assertEqual(
            set(scripts),
            {
                'Arab',
                'Afak',
            },
        )
        self.assertEqual(len(scripts.values()), 2)
        self.assertIsNone(scripts.get('Latn'))
        load.assert_called_once_with()

    def test_cldr_preserves_metadata_and_direction(self) -> None:
        """
        Preserve quoted cells and distinguish unknown direction from non-RTL.
        """
        scripts = unicode_cldr.load_scripts(self.cldr_path)

        self.assertEqual(scripts['Arab'].size, '1,245')
        self.assertEqual(scripts['Arab'].sample, 'ب')
        self.assertIs(scripts['Arab'].rtl, True)
        self.assertIs(scripts['Arab'].line_break_letters, False)
        self.assertIs(scripts['Arab'].shaping_required, True)
        self.assertIs(scripts['Arab'].input_method_editor, False)
        self.assertIs(scripts['Latn'].rtl, False)
        self.assertIs(scripts['Latn'].has_case, True)
        self.assertEqual(scripts['Latn'].shaping_required, 'min')
        self.assertIsNone(scripts['Zyyy'].rtl)
        self.assertIsNone(scripts['Zyyy'].line_break_letters)
        self.assertIsNone(scripts['Zyyy'].shaping_required)
        self.assertIsNone(scripts['Zyyy'].input_method_editor)
        self.assertIsNone(scripts['Zyyy'].has_case)

    def test_composite_proxies_attributes_and_keeps_unmatched_codes(self) -> None:
        """
        Match records without dropping codes from either source.
        """
        iso_scripts = iso15924.load_scripts(self.iso_path)
        cldr_scripts = unicode_cldr.load_scripts(self.cldr_path)
        scripts = meta.combine_scripts(iso_scripts, cldr_scripts)
        arabic = scripts['Arab']

        self.assertEqual(set(scripts), set(iso_scripts) | set(cldr_scripts))
        self.assertIs(arabic.iso15924, iso_scripts['Arab'])
        self.assertIs(arabic.unicode_cldr, cldr_scripts['Arab'])
        self.assertEqual(arabic.name, 'Arabic')
        self.assertEqual(arabic.name_fr, 'arabe')
        self.assertIs(arabic.rtl, True)
        self.assertIs(arabic.shaping_required, True)
        self.assertIsNone(scripts['Afak'].rtl)
        self.assertEqual(scripts['Latn'].name, 'Latin')
        self.assertEqual(scripts['Latn'].shaping_required, 'min')
        self.assertIsNone(scripts['Latn'].numeric)
        with self.assertRaises(AttributeError):
            getattr(arabic, 'unrecognized_field')
