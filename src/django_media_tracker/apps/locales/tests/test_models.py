"""
Test locale reference models and BCP 47 tag composition.
"""

from datetime import date
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db import transaction
from django.test import TestCase

from django_media_tracker.apps.locales.models import Country
from django_media_tracker.apps.locales.models import ExtendedLanguageSubtag
from django_media_tracker.apps.locales.models import Language
from django_media_tracker.apps.locales.models import LanguageExtension
from django_media_tracker.apps.locales.models import LanguageVariant
from django_media_tracker.apps.locales.models import PrimaryLanguageSubtag
from django_media_tracker.apps.locales.models import RegionSubtag
from django_media_tracker.apps.locales.models import ScriptSubtag
from django_media_tracker.apps.locales.models import VariantSubtag


class LocaleModelTests(TestCase):
    """
    Verify country codes, subtag relationships, and tag constraints.
    """

    def test_country_codes_and_region_association(self) -> None:
        """
        Retain leading zeros and associate a region with its matching country.
        """
        country = Country(
            name='Australia',
            alpha2='AU',
            alpha3='AUS',
            numeric_code='036',
        )
        country.full_clean()
        country.save()
        country.refresh_from_db()
        self.assertEqual(country.numeric_code, '036')
        self.assertEqual(str(country), 'Australia')

        region = RegionSubtag(name='Australia', code='AU', country=country)
        region.full_clean()
        region.code = '419'
        with self.assertRaisesMessage(ValidationError, 'does not match'):
            region.full_clean()

    def test_numeric_region_without_country(self) -> None:
        """
        Render a tag with a UN M49 region that spans multiple countries.
        """
        spanish = PrimaryLanguageSubtag.objects.create(
            name='Spanish',
            code='es',
            language_type=PrimaryLanguageSubtag.LanguageType.LIVING,
        )
        region = RegionSubtag.objects.create(
            name='Latin America and the Caribbean', code='419'
        )
        self.assertEqual(
            str(Language(primary_language=spanish, region=region)), 'es-419'
        )
        parsed = Language.from_string('ES-419')
        self.assertEqual(parsed.primary_language, spanish)
        self.assertEqual(parsed.region, region)

    def test_extlang_requires_its_registered_prefix(self) -> None:
        """
        Accept Cantonese with its registered prefix and reject a different one.
        """
        chinese = PrimaryLanguageSubtag.objects.create(name='Chinese', code='zh')
        cantonese = PrimaryLanguageSubtag.objects.create(name='Cantonese', code='yue')
        english = PrimaryLanguageSubtag.objects.create(name='English', code='en')
        extlang = ExtendedLanguageSubtag(language=cantonese, prefix=chinese)
        extlang.full_clean()
        extlang.save()

        tag = Language(primary_language=chinese, extlang=extlang)
        tag.full_clean()
        self.assertEqual(tag.tag, 'zh-yue')
        self.assertEqual(Language.from_string('ZH-YUE').extlang, extlang)
        with self.assertRaises(ValidationError):
            Language.from_string('en-yue')
        tag.primary_language = english
        with self.assertRaisesMessage(ValidationError, 'requires a different prefix'):
            tag.full_clean()

        extlang.language = english
        with self.assertRaisesMessage(ValidationError, 'three-letter code'):
            extlang.full_clean()

    def test_tag_uses_ordered_variants_and_extensions(self) -> None:
        """
        Render variant positions, sorted extensions, and the final private-use suffix.
        """
        slovenian = PrimaryLanguageSubtag.objects.create(name='Slovenian', code='sl')
        script = ScriptSubtag.objects.create(name='Latin', code='Latn')
        language = Language.objects.create(
            primary_language=slovenian, script=script, private_use='catalog'
        )
        resian = VariantSubtag.objects.create(name='Resian', code='rozaj')
        biske = VariantSubtag.objects.create(name='San Giorgio dialect', code='biske')
        LanguageVariant.objects.create(language=language, variant=biske, position=1)
        LanguageVariant.objects.create(language=language, variant=resian, position=0)
        LanguageExtension.objects.create(
            language=language, singleton='u', value='ca-gregory'
        )
        LanguageExtension.objects.create(language=language, singleton='t', value='en')

        self.assertEqual(
            language.tag, 'sl-Latn-rozaj-biske-t-en-u-ca-gregory-x-catalog'
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            LanguageVariant.objects.create(
                language=language, variant=resian, position=2
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            LanguageExtension.objects.create(
                language=language, singleton='u', value='nu-latn'
            )

    def test_from_string_round_trips_a_complete_tag(self) -> None:
        """
        Retain all components before and after saving a parsed tag.
        """
        PrimaryLanguageSubtag.objects.create(name='Slovenian', code='sl')
        ScriptSubtag.objects.create(name='Latin', code='Latn')
        RegionSubtag.objects.create(name='Slovenia', code='SI')
        VariantSubtag.objects.create(name='Resian', code='rozaj')
        VariantSubtag.objects.create(name='San Giorgio dialect', code='biske')
        expected = 'sl-Latn-SI-rozaj-biske-t-en-u-ca-gregory-x-catalog-1'

        language = Language.from_string(
            'SL-latn-si-ROZAJ-biske-u-CA-GREGORY-t-EN-X-catalog-1'
        )

        self.assertIsNone(language.pk)
        self.assertFalse(Language.objects.exists())
        self.assertEqual(language.tag, expected)
        language.save()
        language.refresh_from_db()
        language.save()

        self.assertEqual(language.tag, expected)
        self.assertEqual(language.variants.count(), 2)
        self.assertEqual(language.extensions.count(), 2)

    def test_from_string_rejects_invalid_tags(self) -> None:
        """
        Reject malformed syntax, unknown registry entries, and repeated parts.
        """
        PrimaryLanguageSubtag.objects.create(name='English', code='en')
        RegionSubtag.objects.create(name='United States', code='US')
        VariantSubtag.objects.create(name='Boontling', code='boont')
        for tag in (
            '',
            'en_US',
            ' en-US',
            'en--US',
            'zz-US',
            'en-Qaaa',
            'en-QQ',
            'en-US-CA',
            'en-abcde',
            'en-boont-BOONT',
            'en-a',
            'en-3',
            'en-a-one-A-two',
            'en-3-one-3-two',
            'en-u',
            'en-u-ca-gregory-U-nu-latn',
            'en-x',
        ):
            with self.subTest(tag=tag), self.assertRaises(ValidationError):
                Language.from_string(tag)

        self.assertFalse(Language.objects.exists())

    def test_extensions_accept_all_singletons_and_keep_private_use_separate(
        self,
    ) -> None:
        """
        Round-trip letters and digits, reserving x for a private-use suffix.
        """
        PrimaryLanguageSubtag.objects.create(name='English', code='en')
        singletons = '0123456789abcdefghijklmnopqrstuvwyz'
        source = 'en' + ''.join(f'-{key.upper()}-Sub' for key in reversed(singletons))
        suffix = '-x-z-catalog-0-extra'
        expected = 'en' + ''.join(f'-{key}-sub' for key in singletons) + suffix
        language = Language.from_string(source + suffix.upper())

        self.assertEqual(language.tag, expected)
        language.save()
        language.refresh_from_db()
        self.assertEqual(language.tag, expected)
        self.assertEqual(
            list(
                language.extensions.order_by('singleton').values_list(
                    'singleton', flat=True
                )
            ),
            list(singletons),
        )
        self.assertEqual(language.private_use, 'z-catalog-0-extra')

    def test_grandfathered_and_private_use_only_tags_round_trip(self) -> None:
        """
        Store complete grandfathered tags and private-use-only tags.
        """
        for source, expected in (
            ('I-KLINGON', 'i-klingon'),
            ('EN-gb-OED', 'en-GB-oed'),
            ('i-default', 'i-default'),
            ('X-Catalog-1', 'x-catalog-1'),
        ):
            with self.subTest(tag=source):
                language = Language.from_string(source)
                self.assertIsNone(language.primary_language_id)
                language.full_clean()
                language.save()
                language.refresh_from_db()
                self.assertEqual(language.tag, expected)

        for source in ('i-unknown', 'x-', 'x-too-long-partnumber', 'x-ü'):
            with self.subTest(tag=source), self.assertRaises(ValidationError):
                Language.from_string(source)

    def test_from_string_preserves_registered_whole_tag_deprecation(self) -> None:
        """
        Assign the original whole-tag date only when its code is retained.
        """
        PrimaryLanguageSubtag.objects.create(code='sgn', name='Sign languages')
        PrimaryLanguageSubtag.objects.create(code='bzs', name='Brazilian Sign Language')
        RegionSubtag.objects.create(code='BR', name='Brazil')
        self.assertEqual(
            Language.from_string('i-klingon').deprecated_on, date(2004, 2, 24)
        )
        self.assertEqual(
            Language.from_string('sgn-BR').deprecated_on, date(2009, 7, 29)
        )
        self.assertIsNone(
            Language.from_string('sgn-BR', canonicalize=True).deprecated_on
        )

    def test_canonicalization_applies_iana_preferred_values(self) -> None:
        """
        Rewrite whole tags and structured subtags when requested.
        """
        for code in ('en', 'tlh', 'he', 'yue'):
            PrimaryLanguageSubtag.objects.create(code=code, name=code)
        RegionSubtag.objects.create(code='MM', name='Myanmar')
        for source, expected in (
            ('I-KLINGON', 'tlh'),
            ('iw-BU-u-ca-gregory-x-catalog', 'he-MM-u-ca-gregory-x-catalog'),
            ('ZH-yue', 'yue'),
            ('i-default', 'i-default'),
            ('X-Example', 'x-example'),
        ):
            with self.subTest(tag=source):
                self.assertEqual(
                    Language.from_string(source, canonicalize=True).tag, expected
                )
        with self.assertRaises(ValidationError):
            Language.from_string('en-yue', canonicalize=True)

    def test_special_tags_cannot_contain_structured_components(self) -> None:
        """
        Reject mixed tag forms and related extensions on special tags.
        """
        primary = PrimaryLanguageSubtag.objects.create(code='en', name='English')
        language = Language.from_string('i-default')
        language.save()
        with self.assertRaises(ValidationError):
            LanguageExtension(language=language, singleton='u', value='ca').full_clean()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Language.objects.filter(pk=language.pk).update(primary_language=primary)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Language.objects.create()

    def test_failed_save_rolls_back_parsed_components(self) -> None:
        """
        Preserve the unsaved tag for retry when a component insert fails.
        """
        PrimaryLanguageSubtag.objects.create(name='English', code='en')
        VariantSubtag.objects.create(name='Boontling', code='boont')
        language = Language.from_string('en-boont-u-ca-gregory')
        with (
            patch.object(
                LanguageExtension.objects, 'using', side_effect=IntegrityError
            ),
            self.assertRaises(IntegrityError),
        ):
            language.save()

        self.assertIsNone(language.pk)
        self.assertFalse(Language.objects.exists())
        self.assertFalse(LanguageVariant.objects.exists())
        self.assertEqual(language.tag, 'en-boont-u-ca-gregory')
        language.save()
        self.assertEqual(language.tag, 'en-boont-u-ca-gregory')
