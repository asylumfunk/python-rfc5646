"""
Test region subtag lookup and validation against geographic records.
"""

from datetime import date
from pathlib import Path
from string import ascii_uppercase
from subprocess import run
from sys import executable
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest import TestCase
from unittest.mock import patch

from rfc5646.subtag import iana
from rfc5646.subtag import region


class RegionSubtagTests(TestCase):
    """
    Exercise region imports, private-use ranges and geographic resolution.
    """

    def test_region_imports_without_iana_or_geography(self) -> None:
        """
        Import the region module first in a fresh interpreter.
        """
        run(
            [
                executable,
                '-B',
                '-c',
                'import sys\n'
                'from rfc5646.subtag import region\n'
                'assert "rfc5646.subtag.iana" not in sys.modules\n'
                'assert "rfc5646.geography" not in sys.modules\n'
                'from rfc5646.subtag import iana\n'
                'assert isinstance(iana.REGIONS["us"], region.RegionSubtag)\n',
            ],
            check=True,
        )

    def test_expands_private_region_ranges_in_order(self) -> None:
        """
        Index each code from both range spellings under its original spelling.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'regions.txt'
        snapshot = dedent(
            """\
            File-Date: 2026-11-18
            %%
            Type: language
            Subtag: en
            Description: English
            %%
            Type: region
            Subtag: QM..QZ
            Description: Private use
            Added: 2005-10-16
            %%
            Type: region
            Subtag: XY-XZ
            Description: Private use
            Added: 2005-10-16
            """
        )
        path.write_text(snapshot, encoding='utf-8')
        regions = iana.RegistryCollection(
            lambda: iana.read_registry(path, include_ranges=True),
            region.RegionSubtag,
        )
        private_codes = ['Q' + chr(letter) for letter in range(ord('M'), ord('Z') + 1)]
        private_codes.append('XY')
        private_codes.append('XZ')
        self.assertEqual(list(regions), private_codes)
        self.assertEqual(list(regions.values())[0], regions['qm'])
        for code in private_codes:
            entry = regions[code.lower()]
            self.assertEqual(entry.subtag, code)
            self.assertEqual(entry.added, date(2005, 10, 16))
        self.assertNotIn('QM..QZ', regions)
        self.assertNotIn('XY-XZ', regions)
        self.assertNotIn('QM..QZ', iana.read_registry(path)['region'])
        self.assertEqual(
            iana.registry_value(iana.read_registry(path)['region']['QM'], 'Subtag'),
            'QM',
        )

    def test_bundled_region_links_preserve_exact_codes(self) -> None:
        """
        Resolve the bundled registry including private and former alpha-2 codes.
        """
        regions = iana.IanaSubtagRegistry().regions
        private_codes = [
            'AA',
            'ZZ',
        ]
        private_codes.extend(f'Q{letter}' for letter in ascii_uppercase[12:])
        private_codes.extend(f'X{letter}' for letter in ascii_uppercase)
        for code in private_codes:
            with self.subTest(code=code):
                self.assertEqual(regions[code.lower()].region.code, code)
        self.assertEqual(regions['EU'].region.code, 'EU')
        self.assertEqual(regions['DD'].region.code, 'DDDE')
        self.assertEqual(regions['YD'].region.code, 'YDYE')

    def test_rejects_an_unresolved_region(self) -> None:
        """
        Identify a missing region and its source when the collection loads.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'regions.txt'
        path.write_text(
            'File-Date: 2026-11-18\n%%\n'
            'Type: language\nSubtag: en\nDescription: English\n%%\n'
            'Type: region\nSubtag: 000\nDescription: Missing region\n',
            encoding='utf-8',
        )
        self.enterContext(patch.object(region, 'BUNDLED_REGISTRY_PATH', path))
        with patch.object(
            iana, '_load_bundled_registry', lambda: iana.read_registry(path)
        ):
            registry = iana.IanaSubtagRegistry()
        with self.assertRaisesRegex(ValueError, r'regions\.txt.*000'):
            len(registry.regions)
