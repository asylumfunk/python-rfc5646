"""
Persist validated language tags and their searchable components.
"""

from __future__ import annotations

from collections.abc import Iterable

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import pre_save
from django.dispatch import receiver

from rfc5646.subtag import iana

_COMPONENT_FIELDS = frozenset(('language', 'script', 'region'))


class LanguageTagQuerySet(models.QuerySet):
    """
    Require tag changes to go through the model save path.
    """

    def update(self, **kwargs: object) -> int:
        """
        Reject direct updates to tag data.
        """
        raise ValueError('Save each language tag to update its components.')

    def bulk_create(self, *args: object, **kwargs: object) -> list[LanguageTag]:
        """
        Reject inserts that skip tag validation.
        """
        raise ValueError('Save each language tag to validate it.')

    def bulk_update(self, *args: object, **kwargs: object) -> int:
        """
        Reject updates that skip tag validation.
        """
        raise ValueError('Save each language tag to update its components.')


class LanguageTag(models.Model):
    """
    Store a complete tag in conventional case and index its explicit components.
    """

    tag = models.CharField(max_length=255, unique=True)
    language = models.CharField(max_length=8, null=True, editable=False, db_index=True)
    script = models.CharField(max_length=4, null=True, editable=False, db_index=True)
    region = models.CharField(max_length=3, null=True, editable=False, db_index=True)

    objects = LanguageTagQuerySet.as_manager()

    class Meta:
        """
        Use the same write restrictions for Django's base manager.
        """

        base_manager_name = 'objects'

    def clean(self) -> None:
        """
        Normalize and validate the tag before uniqueness checks or saving.
        """
        super().clean()
        parsed = iana.LanguageTag(self.tag, canonicalize=False)
        try:
            self.tag = str(parsed)
            parts = parsed.components
        except ValueError as error:
            raise ValidationError({'tag': str(error)}) from error
        self.language = parts.language
        self.script = parts.script
        self.region = parts.region

    def save(
        self,
        *,
        force_insert: bool | tuple[type[models.Model], ...] = False,
        force_update: bool = False,
        using: str | None = None,
        update_fields: Iterable[str] | None = None,
    ) -> None:
        """
        Save a tag and its projections together, including partial writes.
        """
        if update_fields is not None:
            update_fields = set(update_fields)
            if not update_fields:
                return
            if 'tag' not in update_fields:
                raise ValueError('Component updates must include the full tag.')
            update_fields |= _COMPONENT_FIELDS
        self.clean()
        self._meta.get_field('tag').run_validators(self.tag)
        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

    def __str__(self) -> str:
        """
        Return the stored full tag.
        """
        return self.tag


@receiver(pre_save, sender=LanguageTag)
def validate_fixture_tag(
    sender: type[LanguageTag], instance: LanguageTag, raw: bool, **kwargs: object
) -> None:
    """
    Recompute projections when Django loads a fixture through its raw save path.
    """
    if raw:
        instance.clean()
        instance._meta.get_field('tag').run_validators(instance.tag)
