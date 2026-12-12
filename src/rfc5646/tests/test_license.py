"""
Verify the conditions for incorporating the bundled SIL tables.
"""

import json
from hashlib import sha256
from pathlib import Path
from unittest import TestCase

from rfc5646.language import iso639_3
from rfc5646.refresh import data

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = PACKAGE_ROOT.parents[1]


class SILLicenseTests(TestCase):
    """
    Check source attribution and preserve the published SIL identifiers.
    """

    def test_sil_is_attributed_as_the_code_source(self) -> None:
        """
        Verify the source notice installed with the package.
        """
        audit = (PROJECT_ROOT / 'LICENSES/README.markdown').read_text(encoding='utf-8')
        self.assertIn(
            'SIL International is the source of the ISO 639-3 code set', audit
        )
        self.assertIn('https://iso639-3.sil.org/code_tables/download_tables', audit)

    def test_bundled_tables_match_download_checksums(self) -> None:
        """
        Compare the snapshots to the checksums recorded by the data refresh.
        """
        checksum_path = PACKAGE_ROOT / 'data' / data.SIL_CHECKSUMS_FILENAME
        expected_digests = json.loads(checksum_path.read_text(encoding='utf-8'))
        self.assertCountEqual(expected_digests, data.SIL_SNAPSHOT_FILENAMES)
        for filename, expected in expected_digests.items():
            with self.subTest(filename=filename):
                snapshot = PACKAGE_ROOT / 'data' / filename
                self.assertEqual(sha256(snapshot.read_bytes()).hexdigest(), expected)

    def test_sil_collection_has_no_private_assignments(self) -> None:
        """
        Keep project-defined private codes out of the SIL collection.
        """
        self.assertFalse(
            any('qaa' <= code <= 'qtz' for code in iso639_3.LANGUAGES),
        )
