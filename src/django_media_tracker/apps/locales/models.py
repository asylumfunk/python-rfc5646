"""
Store ISO countries and the components of structured BCP 47 language tags.
"""

import re
from collections import ChainMap
from collections.abc import Iterable
from collections.abc import Mapping

from django.core.exceptions import ObjectDoesNotExist
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db import router
from django.db import transaction

from django_media_tracker.apps.locales.subtag import iana

EXTENSION_SINGLETON = r'[0-9a-wy-z]'
LANGUAGE_TAG_PATTERN = re.compile(
    r'(?P<primary>[a-z]{2,8})'
    r'(?:-(?P<extlang>[a-z]{3}))?'
    r'(?:-(?P<script>[a-z]{4}))?'
    r'(?:-(?P<region>[a-z]{2}|[0-9]{3}))?'
    r'(?P<variants>(?:-(?:[a-z0-9]{5,8}|[0-9][a-z0-9]{3}))*)'
    rf'(?P<extensions>(?:-{EXTENSION_SINGLETON}(?:-[a-z0-9]{{2,8}})+)*)'
    r'(?:-x-(?P<private_use>[a-z0-9]{1,8}(?:-[a-z0-9]{1,8})*))?',
    flags=re.IGNORECASE | re.ASCII,
)
EXTENSION_PATTERN = re.compile(rf'-({EXTENSION_SINGLETON})((?:-[a-z0-9]{{2,8}})+)')


def _preferred_value(code: str, entries: Mapping[str, iana.RegistryEntry]) -> str:
    seen: set[str] = set()
    while code:
        entry = entries.get(code)
        if entry is None or not entry.preferred_value:
            break
        key = code.lower()
        if key in seen:
            raise ValidationError('The IANA preferred values form a cycle.')
        seen.add(key)
        code = entry.preferred_value
    return code


def _apply_preferred_values(tag: str) -> str:
    tag = _preferred_value(tag, ChainMap(iana.GRANDFATHERED, iana.REDUNDANT))
    match = LANGUAGE_TAG_PATTERN.fullmatch(tag)
    if match is None or tag in iana.GRANDFATHERED:
        return tag

    parts = match.groupdict(default='')
    primary = parts['primary']
    extlang = parts['extlang']
    extlang_entry = iana.EXTLANGS.get(extlang) if extlang else None
    if extlang_entry is not None:
        if primary.lower() not in extlang_entry.prefixes:
            raise ValidationError('This extlang requires a different prefix.')
        if extlang_entry.preferred_value:
            primary = extlang_entry.preferred_value
            extlang = ''

    variants = parts['variants'].lower().split('-')[1:]
    if len(variants) != len(set(variants)):
        raise ValidationError('A language tag cannot repeat a variant.')
    core = [
        _preferred_value(primary, iana.LANGUAGES),
        extlang,
        _preferred_value(parts['script'], iana.SCRIPTS),
        _preferred_value(parts['region'], iana.REGIONS),
        *(_preferred_value(variant, iana.VARIANTS) for variant in variants),
    ]
    private_use = f'-x-{parts["private_use"]}' if parts['private_use'] else ''
    return '-'.join(filter(None, core)) + parts['extensions'] + private_use


class Country(models.Model):
    """
    Identify an ISO 3166-1 country or territory.
    """

    name = models.CharField(max_length=255)
    name_full = models.CharField(max_length=255, blank=True)
    alpha2 = models.CharField(
        max_length=2,
        unique=True,
        validators=[
            RegexValidator(r'\A[A-Z]{2}\Z'),
        ],
    )
    alpha3 = models.CharField(
        max_length=3,
        unique=True,
        validators=[
            RegexValidator(r'\A[A-Z]{3}\Z'),
        ],
    )
    numeric_code = models.CharField(
        max_length=3,
        unique=True,
        validators=[
            RegexValidator(r'\A[0-9]{3}\Z'),
        ],
    )

    def __str__(self) -> str:
        """
        Return the English short name.
        """
        return self.name


class IANARegistryImport(models.Model):
    """
    Record the file date of one successful IANA registry import.
    """

    file_date = models.DateField()


class RegisteredSubtag(models.Model):
    """
    Share the display and registration metadata of IANA subtags.
    """

    name = models.CharField(max_length=255)
    descriptions = models.JSONField(
        default=list,
        blank=True,
        help_text='IANA descriptions in registry order.',
    )
    comments = models.JSONField(
        default=list,
        blank=True,
        help_text='IANA comments in registry order.',
    )
    added_on = models.DateField(blank=True, null=True)
    deprecated_on = models.DateField(blank=True, null=True)
    preferred_value = models.ForeignKey(
        'self', on_delete=models.SET_NULL, blank=True, null=True, related_name='+'
    )

    class Meta:
        """
        Keep shared fields on the concrete subtag tables.
        """

        abstract = True

    def __str__(self) -> str:
        """
        Return the subtag in its customary casing.
        """
        return self.code


class ScriptSubtag(RegisteredSubtag):
    """
    Represent an IANA script subtag based on an ISO 15924 code.
    """

    code = models.CharField(
        max_length=4,
        unique=True,
        validators=[
            RegexValidator(r'\A[A-Z][a-z]{3}\Z'),
        ],
    )


class LanguageScope(models.TextChoices):
    """
    Classify a language subtag using the IANA registry's scope values.
    """

    INDIVIDUAL = 'individual', 'Individual'
    MACROLANGUAGE = 'macrolanguage', 'Macrolanguage'
    COLLECTION = 'collection', 'Collection'
    SPECIAL = 'special', 'Special'
    PRIVATE_USE = 'private-use', 'Private use'


class PrimaryLanguageSubtag(RegisteredSubtag):
    """
    Represent an IANA primary language subtag and its ISO 639-3 classification.
    """

    class LanguageType(models.TextChoices):
        """
        Preserve the language type codes from ISO 639-3.
        """

        ANCIENT = 'A', 'Ancient'
        CONSTRUCTED = 'C', 'Constructed'
        EXTINCT = 'E', 'Extinct'
        HISTORICAL = 'H', 'Historical'
        LIVING = 'L', 'Living'
        SPECIAL = 'S', 'Special'

    code = models.CharField(
        max_length=8,
        unique=True,
        validators=[
            RegexValidator(r'\A[a-z]{2,8}\Z'),
        ],
    )
    language_type = models.CharField(max_length=1, choices=LanguageType, blank=True)
    scope = models.CharField(
        max_length=13,
        choices=LanguageScope,
        default=LanguageScope.INDIVIDUAL,
    )
    suppress_script = models.ForeignKey(
        ScriptSubtag,
        on_delete=models.PROTECT,
        related_name='languages_with_suppressed_script',
        blank=True,
        null=True,
    )
    macrolanguage = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        related_name='encompassed_languages',
        blank=True,
        null=True,
    )


class ExtendedLanguageSubtag(models.Model):
    """
    Link an extlang to its equivalent primary subtag and its required prefix.
    """

    language = models.OneToOneField(
        PrimaryLanguageSubtag,
        on_delete=models.PROTECT,
        related_name='extended_form',
    )
    prefix = models.ForeignKey(
        PrimaryLanguageSubtag,
        on_delete=models.PROTECT,
        related_name='extended_subtags',
    )
    suppress_script = models.ForeignKey(
        ScriptSubtag,
        on_delete=models.PROTECT,
        related_name='extlangs_with_suppressed_script',
        blank=True,
        null=True,
    )
    macrolanguage = models.ForeignKey(
        PrimaryLanguageSubtag,
        on_delete=models.PROTECT,
        related_name='encompassed_extlangs',
        blank=True,
        null=True,
    )
    descriptions = models.JSONField(
        default=list,
        blank=True,
        help_text='IANA descriptions in registry order.',
    )
    comments = models.JSONField(
        default=list,
        blank=True,
        help_text='IANA comments in registry order.',
    )
    added_on = models.DateField(blank=True, null=True)
    deprecated_on = models.DateField(blank=True, null=True)
    preferred_value = models.ForeignKey(
        'self', on_delete=models.SET_NULL, blank=True, null=True, related_name='+'
    )
    scope = models.CharField(
        max_length=13,
        choices=LanguageScope,
        default=LanguageScope.INDIVIDUAL,
    )

    def clean(self) -> None:
        """
        Require the extlang's equivalent primary code to be three letters.
        """
        super().clean()
        if (
            PrimaryLanguageSubtag.objects.filter(pk=self.language_id)
            .exclude(
                code__regex=r'^[a-z]{3}$',
            )
            .exists()
        ):
            raise ValidationError(
                {
                    'language': 'The extlang needs a three-letter code.',
                },
            )

    def __str__(self) -> str:
        """
        Return the extlang code shared with its primary subtag.
        """
        return self.language.code


class RegionSubtag(RegisteredSubtag):
    """
    Represent an IANA region subtag based on ISO 3166-1 or UN M49.
    """

    code = models.CharField(
        max_length=3,
        unique=True,
        validators=[
            RegexValidator(r'\A(?:[A-Z]{2}|[0-9]{3})\Z'),
        ],
    )
    country = models.ForeignKey(
        Country,
        on_delete=models.PROTECT,
        related_name='region_subtags',
        blank=True,
        null=True,
    )

    def clean(self) -> None:
        """
        Verify the code matches the country when a country is supplied.
        """
        super().clean()
        if (
            Country.objects.filter(pk=self.country_id)
            .exclude(
                models.Q(alpha2=self.code) | models.Q(numeric_code=self.code),
            )
            .exists()
        ):
            raise ValidationError(
                {
                    'country': 'The country does not match this region code.',
                },
            )


class VariantSubtag(RegisteredSubtag):
    """
    Represent an IANA variant subtag.
    """

    prefixes = models.JSONField(
        default=list,
        blank=True,
        help_text='Recommended IANA tag prefixes in registry order.',
    )
    code = models.CharField(
        max_length=8,
        unique=True,
        validators=[
            RegexValidator(r'\A(?:[a-z0-9]{5,8}|[0-9][a-z0-9]{3})\Z'),
        ],
    )


class Language(models.Model):
    """
    Compose a BCP 47 tag from registered subtags and optional suffixes.
    """

    primary_language = models.ForeignKey(
        PrimaryLanguageSubtag,
        on_delete=models.PROTECT,
        related_name='language_tags',
        blank=True,
        null=True,
    )
    grandfathered_tag = models.CharField(
        max_length=255, blank=True, null=True, unique=True
    )
    extlang = models.ForeignKey(
        ExtendedLanguageSubtag,
        on_delete=models.PROTECT,
        related_name='language_tags',
        blank=True,
        null=True,
    )
    script = models.ForeignKey(
        ScriptSubtag,
        on_delete=models.PROTECT,
        related_name='language_tags',
        blank=True,
        null=True,
    )
    region = models.ForeignKey(
        RegionSubtag,
        on_delete=models.PROTECT,
        related_name='language_tags',
        blank=True,
        null=True,
    )
    variants = models.ManyToManyField(
        VariantSubtag,
        through='LanguageVariant',
        related_name='language_tags',
        blank=True,
    )
    private_use = models.CharField(
        max_length=255,
        blank=True,
        validators=[
            RegexValidator(r'\A[a-z0-9]{1,8}(?:-[a-z0-9]{1,8})*\Z'),
        ],
        help_text='Private-use subtags without the x- prefix.',
    )
    descriptions = models.JSONField(
        default=list,
        blank=True,
        help_text='IANA descriptions in registry order.',
    )
    comments = models.JSONField(
        default=list,
        blank=True,
        help_text='IANA comments in registry order.',
    )
    added_on = models.DateField(
        blank=True,
        null=True,
        help_text='IANA registration date for this whole tag, when available.',
    )
    deprecated_on = models.DateField(
        blank=True,
        null=True,
        help_text='IANA deprecation date for this whole tag, when available.',
    )
    preferred_value = models.ForeignKey(
        'self', on_delete=models.SET_NULL, blank=True, null=True, related_name='+'
    )
    _parsed_variants: tuple[VariantSubtag, ...] = ()
    _parsed_extensions: tuple[tuple[str, str], ...] = ()

    class Meta:
        """
        Keep the three supported tag forms mutually exclusive.
        """

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        primary_language__isnull=False, grandfathered_tag__isnull=True
                    )
                    | (
                        models.Q(
                            primary_language__isnull=True,
                            extlang__isnull=True,
                            script__isnull=True,
                            region__isnull=True,
                        )
                        & (
                            (
                                models.Q(grandfathered_tag__isnull=True)
                                & ~models.Q(private_use='')
                            )
                            | (
                                models.Q(
                                    grandfathered_tag__isnull=False, private_use=''
                                )
                                & ~models.Q(grandfathered_tag='')
                            )
                        )
                    )
                ),
                name='locales_language_valid_tag_form',
            ),
        ]

    @classmethod
    def from_string(cls, tag: str, *, canonicalize: bool = False) -> 'Language':
        """
        Build an unsaved tag, optionally applying IANA preferred values.

        Raise ValidationError if its syntax or registered subtags are invalid
        or the tag cannot be represented by this model.
        """
        if not tag.isascii():
            raise ValidationError(f'Invalid language tag: {tag!r}.')
        if canonicalize and tag[:2].lower() != 'x-':
            tag = _apply_preferred_values(tag)
        if tag[:2].lower() == 'x-':
            language = cls()
            language.private_use = cls._meta.get_field('private_use').clean(
                tag[2:].lower(), language
            )
            if not language.private_use:
                raise ValidationError(f'Invalid private-use tag: {tag!r}.')
            return language
        if '-' in tag:
            grandfathered = iana.GRANDFATHERED.get(tag)
            if grandfathered is not None:
                return cls(
                    grandfathered_tag=grandfathered.tag,
                    descriptions=list(grandfathered.descriptions),
                    comments=list(grandfathered.comments),
                    added_on=grandfathered.added,
                    deprecated_on=grandfathered.deprecated,
                )

        match = LANGUAGE_TAG_PATTERN.fullmatch(tag)
        if match is None:
            raise ValidationError(f'Invalid or unsupported language tag: {tag!r}.')
        parts = match.groupdict(default='')
        primary_code = parts['primary'].lower()
        extlang_code = parts['extlang'].lower()
        if extlang_code and len(primary_code) > 3:
            raise ValidationError('An extlang requires a two- or three-letter primary.')
        script_code = parts['script'].title()
        region_code = parts['region'].upper()
        variant_codes = parts['variants'].lower().split('-')[1:]
        if len(variant_codes) != len(set(variant_codes)):
            raise ValidationError('A language tag cannot repeat a variant.')

        extensions: dict[str, str] = {}
        for singleton, suffix in EXTENSION_PATTERN.findall(parts['extensions'].lower()):
            if singleton in extensions:
                raise ValidationError('A language tag cannot repeat an extension.')
            extension = LanguageExtension(singleton=singleton)
            extensions[singleton] = extension._meta.get_field('value').clean(
                suffix[1:], extension
            )

        try:
            primary = PrimaryLanguageSubtag.objects.get(code=primary_code)
            extlang = (
                ExtendedLanguageSubtag.objects.select_related('language').get(
                    language__code=extlang_code, prefix=primary
                )
                if extlang_code
                else None
            )
            script = ScriptSubtag.objects.get(code=script_code) if script_code else None
            region = RegionSubtag.objects.get(code=region_code) if region_code else None
        except ObjectDoesNotExist as error:
            raise ValidationError(
                f'Language tag has an unknown or incompatible subtag: {tag!r}.'
            ) from error

        variants = VariantSubtag.objects.in_bulk(variant_codes, field_name='code')
        if len(variants) != len(variant_codes):
            raise ValidationError(f'Language tag has an unknown variant: {tag!r}.')
        language = cls(
            primary_language=primary,
            extlang=extlang,
            script=script,
            region=region,
        )
        if '-' in tag and (registered := iana.REDUNDANT.get(tag)) is not None:
            language.descriptions = list(registered.descriptions)
            language.comments = list(registered.comments)
            language.added_on = registered.added
            language.deprecated_on = registered.deprecated
        language.private_use = cls._meta.get_field('private_use').clean(
            parts['private_use'].lower(), language
        )
        language._parsed_variants = tuple(variants[code] for code in variant_codes)
        language._parsed_extensions = tuple(sorted(extensions.items()))
        return language

    def save(
        self,
        force_insert: bool | tuple[type[models.Model], ...] = False,
        force_update: bool = False,
        using: str | None = None,
        update_fields: Iterable[str] | None = None,
    ) -> None:
        """
        Persist any parsed variant and extension rows with the tag.
        """
        if update_fields is not None or not (
            self._parsed_variants or self._parsed_extensions
        ):
            super().save(
                force_insert=force_insert,
                force_update=force_update,
                using=using,
                update_fields=update_fields,
            )
            return

        database = using or router.db_for_write(type(self), instance=self)
        original_pk = self.pk
        original_db = self._state.db
        was_adding = self._state.adding
        try:
            with transaction.atomic(using=database):
                super().save(
                    force_insert=force_insert, force_update=force_update, using=database
                )
                LanguageVariant.objects.using(database).bulk_create(
                    [
                        LanguageVariant(
                            language=self, variant=variant, position=position
                        )
                        for position, variant in enumerate(self._parsed_variants)
                    ],
                )
                LanguageExtension.objects.using(database).bulk_create(
                    [
                        LanguageExtension(language=self, singleton=key, value=value)
                        for key, value in self._parsed_extensions
                    ],
                )
        except Exception:
            self.pk = original_pk
            self._state.adding = was_adding
            self._state.db = original_db
            raise
        self._parsed_variants = ()
        self._parsed_extensions = ()

    def clean(self) -> None:
        """
        Validate registered grandfathered tags and extlang prefixes.
        """
        super().clean()
        if self.grandfathered_tag is not None:
            entry = iana.GRANDFATHERED.get(self.grandfathered_tag)
            if entry is None or not self.grandfathered_tag.isascii():
                raise ValidationError(
                    {
                        'grandfathered_tag': 'Enter a registered grandfathered tag.',
                    },
                )
            self.grandfathered_tag = entry.tag
        if (
            ExtendedLanguageSubtag.objects.filter(pk=self.extlang_id)
            .exclude(
                prefix_id=self.primary_language_id,
            )
            .exists()
        ):
            raise ValidationError(
                {
                    'extlang': 'This extlang requires a different prefix.',
                },
            )

    @property
    def tag(self) -> str:
        """
        Render the tag using conventional subtag casing and order.
        """
        if self.grandfathered_tag:
            return self.grandfathered_tag
        if self.primary_language_id is None:
            return f'x-{self.private_use}' if self.private_use else ''
        parts = [
            self.primary_language.code,
        ]
        if self.extlang_id:
            parts.append(self.extlang.language.code)
        if self.script_id:
            parts.append(self.script.code)
        if self.region_id:
            parts.append(self.region.code)
        if self._state.adding:
            parts.extend(variant.code for variant in self._parsed_variants)
            parts.extend(f'{key}-{value}' for key, value in self._parsed_extensions)
        else:
            parts.extend(
                self.variant_links.order_by('position').values_list(
                    'variant__code', flat=True
                ),
            )
            parts.extend(
                str(extension) for extension in self.extensions.order_by('singleton')
            )
        if self.private_use:
            parts.append(f'x-{self.private_use}')
        return '-'.join(parts)

    def __str__(self) -> str:
        """
        Return the assembled BCP 47 tag.
        """
        return self.tag


class LanguageVariant(models.Model):
    """
    Attach a variant to a language tag at a specific position.
    """

    language = models.ForeignKey(
        Language,
        on_delete=models.CASCADE,
        related_name='variant_links',
    )
    variant = models.ForeignKey(
        VariantSubtag,
        on_delete=models.PROTECT,
        related_name='language_links',
    )
    position = models.PositiveIntegerField()

    def clean(self) -> None:
        """
        Attach variants only to tags with a primary language.
        """
        super().clean()
        language = getattr(self, 'language', None)
        if language is not None and language.primary_language_id is None:
            raise ValidationError('Variants require a primary language.')

    class Meta:
        """
        Prevent duplicate variants and positions within the same tag.
        """

        constraints = [
            models.UniqueConstraint(
                fields=[
                    'language',
                    'variant',
                ],
                name='locales_language_variant_unique',
            ),
            models.UniqueConstraint(
                fields=[
                    'language',
                    'position',
                ],
                name='locales_language_variant_position_unique',
            ),
        ]


class LanguageExtension(models.Model):
    """
    Attach an extension sequence to a language tag by its singleton.
    """

    language = models.ForeignKey(
        Language,
        on_delete=models.CASCADE,
        related_name='extensions',
    )
    singleton = models.CharField(
        max_length=1,
        validators=[
            RegexValidator(r'\A' + EXTENSION_SINGLETON + r'\Z'),
        ],
    )
    value = models.CharField(
        max_length=255,
        validators=[
            RegexValidator(r'\A[a-z0-9]{2,8}(?:-[a-z0-9]{2,8})*\Z'),
        ],
    )

    class Meta:
        """
        Allow each extension singleton at most once per tag.
        """

        constraints = [
            models.UniqueConstraint(
                fields=[
                    'language',
                    'singleton',
                ],
                name='locales_language_extension_singleton_unique',
            ),
        ]

    def clean(self) -> None:
        """
        Attach extensions only to tags with a primary language.
        """
        super().clean()
        language = getattr(self, 'language', None)
        if language is not None and language.primary_language_id is None:
            raise ValidationError('Extensions require a primary language.')

    def __str__(self) -> str:
        """
        Return the extension with its leading singleton.
        """
        return f'{self.singleton}-{self.value}'
