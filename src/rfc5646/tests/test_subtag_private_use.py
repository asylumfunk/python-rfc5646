"""
Test private-use sequences in complete and component-built language tags.
"""

from unittest import TestCase

from rfc5646.subtag.iana import LanguageTag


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
