"""
Test private-use sequences in complete and component-built language tags.
"""

from dataclasses import FrozenInstanceError
from operator import delitem
from operator import setitem
from string import ascii_letters
from string import digits
from unittest import TestCase
from unittest.mock import patch

from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.iana import RegistryCollection
from rfc5646.subtag.private_use import PrivateUseCollection
from rfc5646.subtag.private_use import PrivateUseSubtag


class PrivateUseSubtagTests(TestCase):
    """
    Check private-use syntax and rendering independently of language tags.
    """

    def test_checks_every_ascii_character_at_each_permitted_position(self) -> None:
        """
        Vary one character at a time across all eight permitted lengths.
        """
        alphabet = ascii_letters + digits
        for length in range(1, 9):
            template = 'AbCd1234'[:length]
            for position in range(length):
                for character in map(chr, range(128)):
                    code = template[:position] + character + template[position + 1 :]
                    with self.subTest(code=code, position=position):
                        subtag = PrivateUseSubtag(code)
                        expected = character in alphabet
                        self.assertEqual(subtag.is_well_formed, expected)
                        self.assertEqual(subtag.is_valid, expected)
                        if expected:
                            self.assertEqual(str(subtag), code.lower())
                        self.assertEqual(subtag.code, code)

    def test_rejects_malformed_codes_in_isolation_and_in_sequences(self) -> None:
        """
        Reject invalid lengths, separators and non-ASCII lookalikes.
        """
        invalid_codes = (
            '',
            '123456789',
            'A' * 64,
            'a-b',
            'a b',
            'a\n',
            'K',
            'İ',
            'ı',
            'ſ',
            'café',
            'a٠b',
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
                self.assertEqual(collection[1].code, code)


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
        self.assertEqual(collection[::-1], expected[::-1])
        self.assertEqual(collection[::2], expected[::2])
        self.assertEqual(collection[2:2], ())
        self.assertEqual(collection.count(expected[0]), 2)
        self.assertEqual(collection.index(expected[0]), 0)
        with self.assertRaises(IndexError):
            collection[len(collection)]
        with self.assertRaises(IndexError):
            collection[-len(collection) - 1]
        self.assertTrue(collection.is_well_formed)
        self.assertTrue(collection.is_valid)
        self.assertEqual(str(collection), 'x-ab-x-ab-ab')

    def test_rejects_mutation_of_entries_and_sequence(self) -> None:
        """
        Prevent replacement, deletion and modification of individual codes.
        """
        codes = (
            'Ab',
            'Cd',
        )
        collection = PrivateUseCollection(codes)
        with self.assertRaises(TypeError):
            setitem(collection, 0, PrivateUseSubtag('new'))
        with self.assertRaises(TypeError):
            delitem(collection, 0)
        with self.assertRaises(FrozenInstanceError):
            setattr(collection[0], 'code', 'new')
        with self.assertRaises(FrozenInstanceError):
            setattr(collection, '_entries', ())
        self.assertEqual(tuple(entry.code for entry in collection), codes)

    def test_rejects_a_malformed_code_at_any_position(self) -> None:
        """
        Retain all entries for inspection even when one prevents rendering.
        """
        for position in range(3):
            codes = [
                'x',
                'Ab',
                '12345678',
            ]
            codes[position] = 'bad-code'
            with self.subTest(position=position):
                collection = PrivateUseCollection(codes)
                self.assertFalse(collection.is_well_formed)
                self.assertFalse(collection.is_valid)
                with self.assertRaises(ValueError):
                    str(collection)
                self.assertEqual([entry.code for entry in collection], codes)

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

    def test_exposes_original_codes_after_the_first_singleton(self) -> None:
        """
        Keep region and extension lookalikes in the cached private-use sequence.
        """
        tag = LanguageTag('en-Latn-X-US-u-ca-gregory-x-US')
        codes = (
            'US',
            'u',
            'ca',
            'gregory',
            'x',
            'US',
        )
        original = tag.private_use
        self.assertIsInstance(original, PrivateUseCollection)
        self.assertIsNone(tag.region)
        self.assertFalse(tag.extensions)
        self.assertEqual(str(tag), 'en-x-us-u-ca-gregory-x-us')
        tag.canonicalize = False
        self.assertEqual(str(tag), 'en-Latn-x-us-u-ca-gregory-x-us')
        self.assertIs(tag.private_use, original)
        self.assertEqual(tuple(entry.code for entry in original), codes)
        with self.assertRaises(AttributeError):
            setattr(tag, 'private_use', PrivateUseCollection(()))

    def test_absent_private_use_returns_an_empty_collection(self) -> None:
        """
        Keep registered private-use ranges and extensions separate.
        """
        tags = (
            LanguageTag('qaa-Qaba-QM'),
            LanguageTag('en-u-ca-gregory'),
            LanguageTag('i-klingon'),
            LanguageTag(language='en'),
        )
        for tag in tags:
            self.assertEqual(tag.private_use, PrivateUseCollection(()))

    def test_snapshots_explicit_codes_before_first_access(self) -> None:
        """
        Keep supplied codes independent of later changes to the input list.
        """
        codes = [
            'Ab',
            'Ab',
        ]
        tag = LanguageTag(language='en', region='BU', private_use=codes)
        codes.clear()
        self.assertEqual(tag.private_use[0].code, 'Ab')
        self.assertEqual(str(tag), 'en-MM-x-ab-ab')

    def test_private_use_only_skips_registry_lookups(self) -> None:
        """
        Inspect, validate and render either constructor form without IANA.
        """
        codes = (
            'x',
            'Example',
        )
        with patch.object(
            RegistryCollection, '__getitem__', side_effect=AssertionError
        ):
            tags = (
                LanguageTag('X-x-Example'),
                LanguageTag(private_use=codes),
            )
            for tag in tags:
                self.assertTrue(tag.is_valid)
                self.assertEqual(tuple(entry.code for entry in tag.private_use), codes)
                self.assertIsNone(tag.components.language)
                self.assertIsNone(tag.script)
                self.assertIsNone(tag.region)
                self.assertFalse(tag.variants)
                self.assertEqual(str(tag), 'x-x-example')
            self.assertFalse(LanguageTag('x').is_valid)
            self.assertFalse(LanguageTag('x-123456789').is_valid)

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
        tags = (
            LanguageTag(language='en', private_use=codes),
            LanguageTag(private_use=codes),
        )
        for tag in tags:
            self.assertEqual(len(tag.private_use), 1)
            self.assertEqual(tag.private_use[0].code, 'one-two')
            self.assertFalse(tag.private_use.is_valid)
            self.assertFalse(tag.is_valid)
            with self.assertRaises(ValueError):
                str(tag)
        embedded = LanguageTag(language='en-x-one')
        self.assertFalse(embedded.is_valid)
        self.assertFalse(embedded.private_use)
