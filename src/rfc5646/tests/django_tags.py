"""
Exercise optional Django persistence on a fresh test database.
"""

from django.core.exceptions import ValidationError
from django.test import TestCase

from rfc5646.django.models import LanguageTag


class LanguageTagModelTests(TestCase):
    """
    Check that database queries use the explicit stored components.
    """

    def test_stores_and_filters_explicit_components(self) -> None:
        """
        Keep conventional spelling and the explicitly supplied script.
        """
        tag = LanguageTag.objects.create(tag='EN-latn-us')
        self.assertEqual(str(tag), 'en-Latn-US')
        self.assertEqual(LanguageTag.objects.get(tag='en-Latn-US'), tag)
        self.assertEqual(
            LanguageTag.objects.get(language='en', script='Latn', region='US'), tag
        )
        self.assertIsNone(LanguageTag.objects.create(tag='x-test').language)
        self.assertIsNone(LanguageTag.objects.create(tag='i-klingon').language)
        self.assertEqual(LanguageTag.objects.create(tag='en').tag, 'en')

    def test_updates_projections_with_partial_save(self) -> None:
        """
        Clear projections that are absent from the replacement tag.
        """
        tag = LanguageTag.objects.create(tag='en-Latn-US')
        tag.tag = 'fr-CA'
        tag.save(update_fields=('tag',))
        tag.refresh_from_db()
        self.assertEqual((tag.language, tag.script, tag.region), ('fr', None, 'CA'))

    def test_rejects_invalid_and_bypassing_writes(self) -> None:
        """
        Reject invalid tags and ORM paths that skip per-row validation.
        """
        with self.assertRaises(ValidationError):
            LanguageTag.objects.create(tag='es-199')
        with self.assertRaises(ValueError):
            LanguageTag.objects.bulk_create([LanguageTag(tag='fr')])
        tag = LanguageTag.objects.create(tag='en')
        with self.assertRaises(ValueError):
            LanguageTag.objects.bulk_update([tag], ['tag'])
        with self.assertRaises(ValueError):
            LanguageTag.objects.update(tag='fr')
        with self.assertRaises(ValueError):
            tag.save(update_fields=('region',))

    def test_fixture_save_recomputes_components(self) -> None:
        """
        Validate raw fixture writes and replace stale projections.
        """
        tag = LanguageTag(tag='fr-ca', language='en', script='Latn')
        tag.save_base(raw=True)
        tag.refresh_from_db()
        self.assertEqual(
            (tag.tag, tag.language, tag.script, tag.region), ('fr-CA', 'fr', None, 'CA')
        )
        with self.assertRaises(ValidationError):
            LanguageTag(tag='es-199').save_base(raw=True)
