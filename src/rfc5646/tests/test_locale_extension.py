"""
Exercise locale extension grammar, registration and canonicalization.
"""

from dataclasses import FrozenInstanceError
from unittest import TestCase
from unittest.mock import patch

from rfc5646.subtag.extension import u
from rfc5646.subtag.iana import LanguageTag


class LocaleExtensionTests(TestCase):
    """
    Verify standalone extensions and integrated language tags.
    """

    def test_every_literal_and_eligible_alias(self) -> None:
        for key in u.allowed_keys().values():
            for value in key._allowed.values():
                if value.code.isupper():
                    continue
                for code in (value.code, *value._alias):
                    with self.subTest(key=key.code, code=code):
                        if not u._VALUE.fullmatch(code):
                            continue
                        extension = u.LocaleExtension(f'u-{key.code}-{code}')
                        self.assertTrue(extension.is_valid)
                        preferred = value.preferred or value.code
                        expected = f'u-{key.code}'
                        if preferred != 'true':
                            expected += f'-{preferred}'
                        self.assertEqual(str(extension), expected)

    def test_variable_values(self) -> None:
        cases = (
            'u-rg-uszzzz',
            'u-rg-419zzzz',
            'u-rg-usca',
            'u-sd-usca',
            'u-kr-latn-digit-others',
            'u-dx-thai-laoo',
            'u-vt-0061-0061-10ffff',
        )
        for value in cases:
            with self.subTest(value=value):
                extension = u.LocaleExtension(value)
                self.assertTrue(extension.is_valid)
                self.assertEqual(str(extension), value)
        values = u.LocaleExtension(cases[-1]).fields['vt'].selected_values
        self.assertEqual(
            tuple(item.code for item in values), ('0061', '0061', '10ffff')
        )

    def test_invalid_values(self) -> None:
        cases = (
            'u-zz-abc',
            'u-ca',
            'u-ca-gregory-japanese',
            'u-kn-false-true',
            'u-rg-000zzzz',
            'u-rg-us123',
            'u-sd-uszzzz',
            'u-sd-us123',
            'u-kr-abcd',
            'u-kr-latn-latn',
            'u-kr-others-zzzz',
            'u-kr-zyyy',
            'u-kr-zinh',
            'u-dx-thai-thai',
            'u-dx-digit',
            'u-vt-110000',
            'u-vt-abc',
            'u-vt-00gg',
        )
        for value in cases:
            with self.subTest(value=value):
                extension = u.LocaleExtension(value)
                self.assertTrue(extension.is_well_formed)
                self.assertFalse(extension.is_valid)
                with self.assertRaises(ValueError):
                    str(extension)

    def test_invalid_grammar(self) -> None:
        for value in (
            'u',
            'u-',
            't-kn',
            'u-aa-aa',
            'u-abc-ABC',
            'u-a1-abc',
            'u-12-abc',
            'u-kn-ééé',
            'u-kn--true',
            'u-abcdefghi',
        ):
            with self.subTest(value=value):
                self.assertFalse(u.LocaleExtension(value).is_well_formed)

    def test_canonicalization_and_tag_integration(self) -> None:
        extension = u.LocaleExtension('U-ZZZ-ABC-KN-YES-CA-islamicc')
        self.assertEqual(extension.attributes, ('zzz', 'abc'))
        self.assertEqual(str(extension), 'u-abc-zzz-ca-islamic-civil-kn')
        tag = LanguageTag('EN-U-KN-TRUE-CA-islamicc-T-DE-x-foo')
        self.assertTrue(tag.is_valid)
        self.assertEqual(str(tag), 'en-t-de-u-ca-islamic-civil-kn-x-foo')
        self.assertEqual(str(tag.locale_extension), 'u-ca-islamic-civil-kn')
        self.assertEqual(str(LanguageTag(str(tag))), str(tag))
        self.assertIsNone(LanguageTag('en-x-u-kn').locale_extension)
        self.assertFalse(LanguageTag('en-u-ca-gregory-u-kn').is_valid)
        self.assertFalse(LanguageTag('en-u-ca-unknown').is_valid)
        self.assertEqual(
            str(LanguageTag('EN-U-KN-TRUE-CA-islamicc', canonicalize=False)),
            'en-u-kn-true-ca-islamicc',
        )

    def test_lazy_loading_and_immutable_collections(self) -> None:
        u.allowed_keys.cache_clear()
        with patch.object(u, 'read_snapshot', wraps=u.read_snapshot) as read:
            extension = u.LocaleExtension('u-kn')
            self.assertTrue(extension.is_well_formed)
            read.assert_not_called()
            self.assertTrue(extension.is_valid)
            self.assertEqual(read.call_count, len(u.SNAPSHOT_NAMES))
            self.assertTrue(u.LocaleExtension('u-ca-gregory').is_valid)
            self.assertEqual(read.call_count, len(u.SNAPSHOT_NAMES))
        with self.assertRaises(TypeError):
            extension.fields.records['kn'] = None
        with self.assertRaises(FrozenInstanceError):
            extension.fields.extra = None
        with self.assertRaises(FrozenInstanceError):
            extension.fields['kn'].code = 'other'
        with self.assertRaises(TypeError):
            extension.fields['kn']._values.records['true'] = None

    def test_bad_snapshots(self) -> None:
        for content in (
            b'<broken',
            b'<ldmlBCP47/>',
            b'<ldmlBCP47><keyword><key name="z0"/></keyword></ldmlBCP47>',
        ):
            with self.subTest(content=content), self.assertRaises(ValueError):
                u.read_snapshot(content)
