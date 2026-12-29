"""
Check whole-tag rendering and original components against the bundled IANA data.
"""

from unittest import TestCase

from rfc5646.subtag import iana


class WholeTagBaselineTests(TestCase):
    """
    Exercise every whole registration before and after canonicalization.
    """

    def test_grandfathered_registrations(self) -> None:
        """
        Preserve current primary language access except for the i- registrations.
        """
        records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)['grandfathered']
        self.assertEqual(len(records), 26)
        self.assertEqual(set(iana.GRANDFATHERED), set(records))
        for source, fields in records.items():
            primary = source.partition('-')[0]
            language = iana.LANGUAGES.get(primary)
            canonical = iana.registry_value(fields, 'Preferred-Value') or source
            tag = iana.LanguageTag(source.swapcase())
            for canonicalize, expected in (
                (False, source),
                (True, canonical),
            ):
                with self.subTest(source=source, canonicalize=canonicalize):
                    tag.canonicalize = canonicalize
                    self.assertTrue(tag.is_valid)
                    self.assertEqual(str(tag), expected)
                    self.assertIs(tag.language, language)
                    self.assertIsNone(tag.script)
                    self.assertIsNone(tag.region)
                    self.assertFalse(tag.variants)
                    self.assertFalse(tag.extensions)
                    self.assertFalse(tag.private_use)

    def test_redundant_registrations(self) -> None:
        """
        Retain original components after replacement or script suppression.
        """
        registry = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        records = registry['redundant']
        self.assertEqual(len(records), 67)
        self.assertEqual(set(iana.REDUNDANT), set(records))
        for source, fields in records.items():
            primary, *parts = source.split('-')
            script = next((part for part in parts if part in registry['script']), '')
            region = next((part for part in parts if part in registry['region']), '')
            variants = [part for part in parts if part in registry['variant']]
            canonical = iana.registry_value(fields, 'Preferred-Value') or source
            # bs-Latn is the only registration shortened by script suppression.
            if source == 'bs-Latn':
                canonical = 'bs'
            tag = iana.LanguageTag(source.swapcase())
            for canonicalize, expected in (
                (False, source),
                (True, canonical),
            ):
                with self.subTest(source=source, canonicalize=canonicalize):
                    tag.canonicalize = canonicalize
                    self.assertTrue(tag.is_valid)
                    self.assertEqual(str(tag), expected)
                    self.assertIs(tag.language, iana.LANGUAGES[primary])
                    self.assertIs(tag.script, iana.SCRIPTS.get(script))
                    self.assertIs(tag.region, iana.REGIONS.get(region))
                    self.assertEqual(list(tag.variants), variants)
                    self.assertFalse(tag.extensions)
                    self.assertFalse(tag.private_use)
