"""
Exercise locale extension grammar, registration and canonicalization.
"""

from dataclasses import FrozenInstanceError
from unittest import TestCase
from unittest.mock import patch

from rfc5646.subtag.extension import u
from rfc5646.subtag.extension.common import ExtensionKey
from rfc5646.subtag.extension.common import ExtensionValueCollection
from rfc5646.subtag.extension.common import ExtensionValueType
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.language import LANGUAGES


class LocaleLanguageTests(TestCase):
    """
    Keep Unicode locale attributes and keywords separate from primary languages.
    """

    def test_language_codes_keep_their_locale_roles(self) -> None:
        """
        Interpret und as an attribute, ca as a key and roc as a calendar value.
        """
        tag = LanguageTag('de-U-UND-12345678-CA-ROC')
        locale = tag.extensions.u
        self.assertTrue(tag.is_valid)
        self.assertEqual(
            locale.attributes,
            (
                'und',
                '12345678',
            ),
        )
        self.assertEqual(locale['ca'].code, 'roc')
        self.assertEqual(str(tag), 'de-u-12345678-und-ca-roc')
        self.assertIs(tag.language, LANGUAGES['de'])

    def test_locale_grammar_and_registration_are_independent_of_language(self) -> None:
        """
        Check key syntax and value registration without changing the primary record.
        """
        cases = {
            'de-u-a1-roc': False,
            'de-u-1a-roc': True,
            'de-u-und-UND': False,
            'de-u-en': True,
            'de-u-ca-und': True,
        }
        for value, well_formed in cases.items():
            with self.subTest(value=value):
                tag = LanguageTag(value)
                self.assertEqual(tag.extensions.u.is_well_formed, well_formed)
                self.assertFalse(tag.extensions.u.is_valid)
                self.assertFalse(tag.is_valid)
                self.assertIs(tag.language, LANGUAGES['de'])

    def test_locale_subtags_cannot_supply_a_missing_or_unknown_language(self) -> None:
        """
        Preserve absent and unregistered candidates even with a valid locale.
        """
        extensions = [
            (
                'u',
                'und-ca-roc',
            ),
        ]
        for tag in (
            LanguageTag('u-und-ca-roc'),
            LanguageTag(extensions=extensions),
        ):
            self.assertFalse(tag.is_valid)
            self.assertIsNone(tag.language)

        for tag in (
            LanguageTag('EnG-u-und-ca-roc'),
            LanguageTag(language='EnG', extensions=extensions),
        ):
            self.assertTrue(tag.extensions.u.is_valid)
            self.assertFalse(tag.is_valid)
            self.assertEqual(tag.language.code, 'EnG')
            self.assertFalse(tag.language.is_valid)

    def test_locale_script_and_region_values_leave_core_records_unchanged(self) -> None:
        """
        Preserve the supplied language, script and region through canonicalization.
        """
        value = 'iw-Hebr-IL-u-rg-uszzzz-kr-cyrl-dx-thai'
        tag = LanguageTag(value, canonicalize=False)
        locale = tag.extensions.u
        self.assertEqual(locale['rg'].code, 'uszzzz')
        self.assertEqual(locale['kr'][0].code, 'cyrl')
        self.assertEqual(locale['dx'][0].code, 'thai')
        self.assertEqual(str(tag), value)
        tag.canonicalize = True
        self.assertEqual(str(tag), 'he-IL-u-dx-thai-kr-cyrl-rg-uszzzz')
        self.assertIs(tag.language, LANGUAGES['iw'])
        self.assertEqual(tag.script.code, 'Hebr')
        self.assertEqual(tag.region.code, 'IL')

    def test_locale_sorting_preserves_transformed_source_and_private_use(self) -> None:
        """
        Keep both original languages and leave extension-like private codes intact.
        """
        tag = LanguageTag('iw-u-und-ca-roc-t-in-latn-x-fr-u-ca')
        self.assertEqual(str(tag), 'he-t-id-u-und-ca-roc-x-fr-u-ca')
        self.assertIs(tag.language, LANGUAGES['iw'])
        self.assertIs(tag.extensions.t.source.language, LANGUAGES['in'])
        self.assertEqual(tag.extensions.u['ca'].code, 'roc')
        self.assertEqual(str(tag.private_use), 'x-fr-u-ca')


class LocaleExtensionTests(TestCase):
    """
    Verify standalone extensions and integrated language tags.
    """

    def test_singleton(self) -> None:
        self.assertEqual(u.LocaleExtension.SINGLETON, 'u')
        tag = LanguageTag('en')
        self.assertIsInstance(
            tag.extensions[u.LocaleExtension.SINGLETON], u.LocaleExtension
        )

    def test_value_types(self) -> None:
        keys = u.allowed_keys()
        self.assertIs(keys['kn'].value_type, ExtensionValueType.SINGLE)
        self.assertIs(keys['ca'].value_type, ExtensionValueType.INCREMENTAL)
        self.assertIs(keys['kr'].value_type, ExtensionValueType.MULTIPLE)
        self.assertEqual(keys['kn'].value_type, 'single')
        key = ExtensionKey('aa', '', None, ExtensionValueCollection({}))
        self.assertIs(key.value_type, ExtensionValueType.SINGLE)
        with self.assertRaisesRegex(ValueError, 'Invalid CLDR locale key'):
            u.read_snapshot(
                b'<ldmlBCP47><keyword><key name="aa" valueType="unknown"/>'
                b'</keyword></ldmlBCP47>'
            )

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
                        preferred = value._preferred or value.code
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
        values = u.LocaleExtension(cases[-1])['vt']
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
        self.assertEqual(str(tag.extensions.u), 'u-ca-islamic-civil-kn')
        self.assertEqual(str(LanguageTag(str(tag))), str(tag))
        self.assertNotIn('u', LanguageTag('en-x-u-kn').extensions)
        self.assertFalse(LanguageTag('en-u-ca-gregory-u-kn').is_valid)
        self.assertFalse(LanguageTag('en-u-ca-unknown').is_valid)
        self.assertEqual(
            str(LanguageTag('EN-U-KN-TRUE-CA-islamicc', canonicalize=False)),
            'en-u-kn-true-ca-islamicc',
        )

    def test_enabling_canonicalization_after_conventional_rendering(self) -> None:
        """
        Omit the explicit true value only in the cached Unicode extension.
        """
        for source, expected in (
            ('en-u-kn-true', 'en-u-kn'),
            ('en-u-kn-true-x-kn-true', 'en-u-kn-x-kn-true'),
        ):
            with self.subTest(source=source):
                tag = LanguageTag(source, canonicalize=False)
                self.assertEqual(str(tag), source)

                tag.canonicalize = True
                self.assertEqual(str(LanguageTag(source)), expected)
                self.assertEqual(str(tag), expected)

    def test_locale_rendering_uses_current_preference(self) -> None:
        """
        Apply the standalone preference and reject invalid input in both modes.
        """
        extension = u.LocaleExtension('u-kn-true', canonicalize=False)
        self.assertEqual(str(extension), 'u-kn-true')
        extension.canonicalize = True
        self.assertEqual(str(extension), 'u-kn')
        invalid = u.LocaleExtension('u-ca-unknown')
        with self.assertRaises(ValueError):
            str(invalid)
        invalid.canonicalize = False
        with self.assertRaises(ValueError):
            str(invalid)

    def test_lazy_loading_and_immutable_collections(self) -> None:
        u.allowed_keys.cache_clear()
        with patch.object(u, 'read_snapshot', wraps=u.read_snapshot) as read:
            extension = u.LocaleExtension('u-kn')
            self.assertTrue(extension.is_well_formed)
            read.assert_not_called()
            self.assertTrue(extension.is_valid)
            self.assertEqual(read.call_count, len(u.SNAPSHOT_NAMES))
            other = u.LocaleExtension('u-ca-gregory')
            self.assertTrue(other.is_valid)
            self.assertIs(extension._allowed_keys, other._allowed_keys)
            self.assertIs(extension._allowed_keys, u.allowed_keys())
            self.assertEqual(read.call_count, len(u.SNAPSHOT_NAMES))
        with self.assertRaises(AttributeError):
            extension._allowed_keys = u.allowed_keys()
        with self.assertRaises(TypeError):
            extension['kn'] = None
        with self.assertRaises(FrozenInstanceError):
            extension['kn'].code = 'other'
        with self.assertRaises(TypeError):
            u.allowed_keys()['kn']._allowed.records['true'] = None

    def test_mapping_access(self) -> None:
        extension = u.LocaleExtension('u-ca-islamicc-sd-usca')
        self.assertEqual(extension['ca'].code_canonical, 'islamic-civil')
        self.assertEqual(extension['sd'].reference.name, 'California')
        self.assertEqual(
            extension['sd'].name,
            u.allowed_keys()['sd']._allowed['SUBDIVISION_CODE'].name,
        )
        self.assertIsNone(extension['sd']._preferred)
        self.assertEqual(u.LocaleExtension('u-rg-uszzzz')['rg'].reference.code, 'US')
        self.assertEqual(
            u.LocaleExtension('u-kr-latn')['kr'][0].reference.name, 'Latin'
        )
        self.assertEqual(u.LocaleExtension('u-dx-thai')['dx'][0].reference.name, 'Thai')
        self.assertIsNone(u.LocaleExtension('u-vt-0061')['vt'][0].reference)
        self.assertFalse(u.LocaleExtension('').is_well_formed)
        self.assertIsNone(extension['nu'])
        self.assertNotIn('nu', extension)
        self.assertEqual(list(extension), ['ca', 'sd'])
        with self.assertRaises(KeyError):
            extension['foo']
        with self.assertRaises(ValueError):
            u.LocaleExtension('u-ca-unknown')['ca']
        tag = LanguageTag('en-u-ca-gregory')
        self.assertIs(tag.extensions.u, tag.extensions['u'])
        self.assertIs(tag.extensions, tag.extensions)
        self.assertTrue(tag.extensions.t.is_valid)
        self.assertEqual(str(tag.extensions.t), '')
        self.assertNotIn('t', tag.extensions)
        with self.assertRaises(AttributeError):
            tag.extensions.u = None
        with self.assertRaises(AttributeError):
            tag.extensions.z
        with self.assertRaises(KeyError):
            tag.extensions['z']

    def test_bad_snapshots(self) -> None:
        for content in (
            b'<broken',
            b'<ldmlBCP47/>',
            b'<ldmlBCP47><keyword><key name="z0"/></keyword></ldmlBCP47>',
        ):
            with self.subTest(content=content), self.assertRaises(ValueError):
                u.read_snapshot(content)
