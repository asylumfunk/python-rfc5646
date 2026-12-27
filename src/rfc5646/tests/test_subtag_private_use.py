"""
Test private-use sequences in complete and component-built language tags.
"""

from dataclasses import FrozenInstanceError
from unittest import TestCase

from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.private_use import PrivateUseCollection
from rfc5646.subtag.private_use import PrivateUseSubtag


class PrivateUseSubtagTests(TestCase):
    """
    Check private-use syntax and rendering independently of language tags.
    """

    def test_accepts_ascii_codes_at_length_limits(self) -> None:
        """
        Preserve original spelling while rendering lowercase codes.
        """
        codes = (
            'X',
            '0',
            'AbCd1234',
        )
        for code in codes:
            with self.subTest(code=code):
                subtag = PrivateUseSubtag(code)
                self.assertTrue(subtag.is_well_formed)
                self.assertTrue(subtag.is_valid)
                self.assertEqual(str(subtag), code.lower())
                self.assertEqual(subtag.code, code)

    def test_rejects_malformed_codes_in_isolation_and_in_sequences(self) -> None:
        """
        Reject invalid lengths, separators and non-ASCII lookalikes.
        """
        invalid_codes = (
            '',
            '123456789',
            'a-b',
            'a b',
            'K',
            '１',
        )
        for code in invalid_codes:
            codes = (
                'ok',
                code,
            )
            with self.subTest(code=code):
                subtag = PrivateUseSubtag(code)
                collection = PrivateUseCollection(codes)
                self.assertFalse(subtag.is_well_formed)
                self.assertFalse(subtag.is_valid)
                self.assertFalse(collection.is_well_formed)
                self.assertFalse(collection.is_valid)
                with self.assertRaises(ValueError):
                    str(subtag)
                with self.assertRaises(ValueError):
                    str(collection)


class PrivateUseCollectionTests(TestCase):
    """
    Verify the read-only sequence and its canonical rendering.
    """

    def test_preserves_order_spelling_and_duplicates(self) -> None:
        """
        Snapshot the codes and lowercase only the rendered sequence.
        """
        codes = [
            'Ab',
            'x',
            'Ab',
            'aB',
        ]
        collection = PrivateUseCollection(codes)
        expected = tuple(PrivateUseSubtag(code) for code in codes)
        codes.clear()
        self.assertEqual(len(collection), 4)
        self.assertEqual(tuple(collection), expected)
        self.assertEqual(collection[-1], expected[-1])
        self.assertEqual(collection[1:3], expected[1:3])
        self.assertTrue(collection.is_well_formed)
        self.assertTrue(collection.is_valid)
        self.assertEqual(str(collection), 'x-ab-x-ab-ab')
        with self.assertRaises(FrozenInstanceError):
            setattr(collection[0], 'code', 'new')
        with self.assertRaises(FrozenInstanceError):
            setattr(collection, '_entries', ())

    def test_empty_collection_omits_singleton(self) -> None:
        """
        Allow absent private use without rendering a bare singleton.
        """
        collection = PrivateUseCollection(())
        self.assertFalse(collection)
        self.assertTrue(collection.is_well_formed)
        self.assertTrue(collection.is_valid)
        self.assertEqual(str(collection), '')
        with self.assertRaises(IndexError):
            collection[0]


class PrivateUseTests(TestCase):
    """
    Exercise private-use construction, validation and rendering.
    """

    def test_renders_private_use_only_in_lowercase(self) -> None:
        """
        Lowercase a private-use-only tag in both rendering modes.
        """
        tag = LanguageTag('x-EXAMPLE')
        self.assertTrue(tag.is_valid)
        self.assertEqual(str(tag), 'x-example')
        tag.canonicalize = False
        self.assertEqual(str(tag), 'x-example')

    def test_constructs_private_use_only_from_codes(self) -> None:
        """
        Supply the introducing singleton when constructing a tag from codes.
        """
        codes = [
            'EXAMPLE',
        ]
        self.assertEqual(str(LanguageTag(private_use=codes)), 'x-example')

    def test_rejects_missing_private_use_code(self) -> None:
        """
        Reject an introducing singleton without a following code.
        """
        tag = LanguageTag('en-x')
        self.assertFalse(tag.is_valid)
        modes = (
            True,
            False,
        )
        for canonicalize in modes:
            tag.canonicalize = canonicalize
            with self.assertRaises(ValueError):
                str(tag)

    def test_rejects_multiple_codes_in_one_argument(self) -> None:
        """
        Preserve the boundary of each explicit private-use argument.
        """
        codes = [
            'one-two',
        ]
        self.assertFalse(LanguageTag(language='en', private_use=codes).is_valid)
