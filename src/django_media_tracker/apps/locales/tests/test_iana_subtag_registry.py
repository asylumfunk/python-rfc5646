"""
Test typed collections loaded from a local IANA registry snapshot.
"""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import dedent
from unittest import TestCase

from django_media_tracker.apps.locales.common import iana_subtag_registry as iana


class IanaSubtagRegistryTests(TestCase):
    """
    Exercise local parsing without a database or network access.
    """

    def test_iterates_and_indexes_all_registry_record_types(self) -> None:
        """
        Preserve canonical keys, repeated fields, and private-use ranges.
        """
        snapshot = dedent(
            """\
            File-Date: 2026-11-18
            %%
            Type: language
            Subtag: en
            Description: English
            Added: 2005-10-16
            Suppress-Script: Latn
            %%
            Type: language
            Subtag: qaa..qab
            Description: Private use
            Added: 2005-10-16
            Scope: private-use
            %%
            Type: extlang
            Subtag: yue
            Description: Yue Chinese
            Description: Cantonese
            Added: 2009-07-29
            Preferred-Value: yue
            Prefix: zh
            Macrolanguage: zh
            %%
            Type: script
            Subtag: Latn
            Description: Latin
            Added: 2005-10-16
            %%
            Type: region
            Subtag: AN
            Description: Netherlands Antilles
            Added: 2005-10-16
            Deprecated: 2011-01-07
            Comments: See BQ, CW,
              and SX
            Comments: Example second comment
            %%
            Type: region
            Subtag: QM..QZ
            Description: Private use
            Added: 2005-10-16
            %%
            Type: region
            Subtag: XY-YA
            Description: Private use
            Added: 2005-10-16
            %%
            Type: variant
            Subtag: rozaj
            Description: Resian
            Added: 2005-10-16
            Prefix: sl
            Prefix: sl-IT
            %%
            Type: grandfathered
            Tag: i-klingon
            Description: Klingon
            Added: 1999-05-26
            Deprecated: 2004-02-24
            Preferred-Value: tlh
            %%
            Type: redundant
            Tag: zh-Hant
            Description: Chinese in traditional script
            Added: 2003-05-30
            """
        )
        path = Path(self.enterContext(TemporaryDirectory())) / 'registry.txt'
        registry = iana.IanaSubtagRegistry(path)
        path.write_text(snapshot, encoding='utf-8')

        self.assertIsInstance(registry.languages['EN'], iana.LanguageSubtag)
        self.assertEqual(registry.languages['en'].suppress_script, 'Latn')
        self.assertEqual(registry.languages['QAB'].scope, 'private-use')
        self.assertEqual(registry.languages['qaa'].subtag, 'qaa')
        self.assertNotIn('qaa..qab', registry.languages)
        self.assertIsInstance(registry.extlangs['YUE'], iana.ExtlangSubtag)
        self.assertEqual(
            registry.extlangs['yue'].descriptions,
            (
                'Yue Chinese',
                'Cantonese',
            ),
        )
        self.assertEqual(registry.extlangs['yue'].macrolanguage, 'zh')
        self.assertEqual(registry.extlangs['yue'].added, date(2009, 7, 29))
        self.assertIsInstance(registry.scripts['latn'], iana.ScriptSubtag)
        self.assertEqual(registry.scripts['latn'].subtag, 'Latn')
        self.assertIsInstance(registry.regions['an'], iana.RegionSubtag)
        self.assertEqual(registry.regions['an'].deprecated, date(2011, 1, 7))
        self.assertEqual(
            registry.regions['an'].comments,
            (
                'See BQ, CW, and SX',
                'Example second comment',
            ),
        )
        private_codes = ['Q' + chr(letter) for letter in range(ord('M'), ord('Z') + 1)]
        private_codes.extend(('XY', 'XZ', 'YA'))
        self.assertEqual(list(registry.regions), ['AN', *private_codes])
        self.assertEqual(list(registry.regions.values())[0], registry.regions['an'])
        for code in private_codes:
            entry = registry.regions[code.lower()]
            self.assertEqual(entry.subtag, code)
            self.assertEqual(entry.added, date(2005, 10, 16))
        self.assertNotIn('QM..QZ', registry.regions)
        self.assertNotIn('XY-YA', registry.regions)
        self.assertIsInstance(registry.variants['ROZAJ'], iana.VariantSubtag)
        self.assertEqual(
            registry.variants['rozaj'].prefixes,
            (
                'sl',
                'sl-IT',
            ),
        )
        self.assertIsInstance(
            registry.grandfathered['I-KLINGON'], iana.GrandfatheredTag
        )
        self.assertEqual(registry.grandfathered['i-klingon'].preferred_value, 'tlh')
        self.assertIsInstance(registry.redundant['zh-hant'], iana.RedundantTag)
        self.assertEqual(registry.redundant['zh-hant'].tag, 'zh-Hant')
        self.assertNotIn('QM..QZ', iana.read_registry(path)['region'])
        self.assertEqual(
            iana.registry_value(iana.read_registry(path)['region']['QM'], 'Subtag'),
            'QM',
        )

    def test_rejects_an_invalid_snapshot_header(self) -> None:
        """
        Report an invalid registry header when the collection is first used.
        """
        path = Path(self.enterContext(TemporaryDirectory())) / 'registry.txt'
        path.write_text('Invalid header\n', encoding='utf-8')
        registry = iana.IanaSubtagRegistry(path)

        with self.assertRaisesRegex(ValueError, 'invalid IANA registry header'):
            len(registry.languages)
