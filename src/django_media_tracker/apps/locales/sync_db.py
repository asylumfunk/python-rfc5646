"""
Populate locale reference tables from downloaded datasets.
"""

import json
from pathlib import Path
from typing import TypeVar

from django.db import models
from django.db import transaction

from django_media_tracker.apps.locales.geography import iso3166_1
from django_media_tracker.apps.locales.geography import unm49
from django_media_tracker.apps.locales.language import iso639_3
from django_media_tracker.apps.locales.language import iso639_5
from django_media_tracker.apps.locales.models import Country
from django_media_tracker.apps.locales.models import ExtendedLanguageSubtag
from django_media_tracker.apps.locales.models import IANARegistryImport
from django_media_tracker.apps.locales.models import Language
from django_media_tracker.apps.locales.models import LanguageScope
from django_media_tracker.apps.locales.models import LanguageVariant
from django_media_tracker.apps.locales.models import PrimaryLanguageSubtag
from django_media_tracker.apps.locales.models import RegionSubtag
from django_media_tracker.apps.locales.models import ScriptSubtag
from django_media_tracker.apps.locales.models import VariantSubtag
from django_media_tracker.apps.locales.script import iso15924
from django_media_tracker.apps.locales.subtag.iana import Registry
from django_media_tracker.apps.locales.subtag.iana import RegistryRecord
from django_media_tracker.apps.locales.subtag.iana import read_registry_snapshot
from django_media_tracker.apps.locales.subtag.iana import registry_date
from django_media_tracker.apps.locales.subtag.iana import registry_value

LocaleModel = TypeVar('LocaleModel', bound=models.Model)


def read_rows(path: Path, key: str) -> list[dict[str, str | None]]:
    """
    Read record objects from one downloaded JSON dataset.
    """
    try:
        records = json.loads(path.read_text(encoding='utf-8'))[key]
        if not isinstance(records, list) or any(
            not isinstance(row, dict) for row in records
        ):
            raise ValueError(f'Expected a list of {key}.')
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(f'{path}: {error}') from error
    return records


def language_scope(fields: RegistryRecord) -> LanguageScope:
    """
    Use individual scope when IANA omits the field and reject unknown values.
    """
    value = registry_value(fields, 'Scope')
    return LanguageScope(value) if value else LanguageScope.INDIVIDUAL


def upsert(
    model: type[LocaleModel],
    rows: list[LocaleModel],
    key: str,
    *fields: str,
) -> dict[str, LocaleModel]:
    """
    Refresh records by their stable source keys and return their saved instances.
    """
    keys = [getattr(row, key) for row in rows]
    if len(keys) != len(set(keys)):
        raise ValueError(f'Duplicate keys for {model.__name__}.')
    model.objects.bulk_create(
        rows,
        update_conflicts=True,
        update_fields=fields,
        unique_fields=[
            key,
        ],
    )
    return model.objects.in_bulk(keys, field_name=key)


def m49_names(rows: list[dict[str, str]]) -> dict[str, str]:
    """
    Index country and geographic area names by their numeric M49 codes.
    """
    names = {}
    for row in rows:
        names[row['m49_code']] = row['country_or_area']
        for level in (
            'global',
            'region',
            'subregion',
            'intermediate_region',
        ):
            code = row[f'{level}_code']
            name = row[f'{level}_name']
            if code and name:
                names[code] = name
    return names


def sync_primary_languages(
    registry: dict[str, RegistryRecord],
    paths: dict[str, Path],
    scripts: dict[str, ScriptSubtag],
) -> dict[str, PrimaryLanguageSubtag]:
    """
    Enrich primary subtags with ISO names, living status, and IANA relationships.
    """
    names: dict[str, str] = {}
    language_types: dict[str, str] = {}
    for language in iso639_3.load_languages(paths['iso-639-3']).values():
        if language.name:
            names[language.code] = language.name
            if language._alpha2:
                names[language._alpha2] = language.name
        language_types[language.code] = language._type.value
        if language._alpha2:
            language_types[language._alpha2] = language._type.value

    for code, group in iso639_5.load_languages(paths['iso-639-5']).items():
        names[code] = group.name

    languages = upsert(
        PrimaryLanguageSubtag,
        [
            PrimaryLanguageSubtag(
                code=code,
                name=names.get(code) or registry_value(record, 'Description'),
                language_type=language_types.get(code, ''),
                scope=language_scope(record),
                descriptions=record.get('Description', []),
                comments=record.get('Comments', []),
                added_on=registry_date(record, 'Added'),
                deprecated_on=registry_date(record, 'Deprecated'),
                suppress_script=scripts.get(registry_value(record, 'Suppress-Script')),
            )
            for code, record in registry.items()
        ],
        'code',
        'name',
        'language_type',
        'scope',
        'descriptions',
        'comments',
        'added_on',
        'deprecated_on',
        'suppress_script',
    )
    for code, language in languages.items():
        language.macrolanguage = languages.get(
            registry_value(registry[code], 'Macrolanguage')
        )
    PrimaryLanguageSubtag.objects.bulk_update(
        languages.values(),
        [
            'macrolanguage',
        ],
    )
    return languages


def sync_language_tags(
    registry: Registry,
    primary: dict[str, PrimaryLanguageSubtag],
    extlangs: dict[int, ExtendedLanguageSubtag],
    scripts: dict[str, ScriptSubtag],
    regions: dict[str, RegionSubtag],
    variants: dict[str, VariantSubtag],
) -> None:
    """
    Seed active standalone languages and registered IANA whole tags.
    """
    bare_tags = Language.objects.filter(
        primary_language__isnull=False,
        extlang__isnull=True,
        script__isnull=True,
        region__isnull=True,
        private_use='',
        variant_links__isnull=True,
        extensions__isnull=True,
    ).values_list('primary_language_id', flat=True)
    existing_primary = set(bare_tags)
    Language.objects.bulk_create(
        [
            Language(primary_language=language)
            for language in primary.values()
            if not language.deprecated_on
            and language.scope != LanguageScope.PRIVATE_USE
            and language.pk not in existing_primary
        ],
    )

    Language.objects.bulk_create(
        [
            Language(
                grandfathered_tag=tag,
                descriptions=record.get('Description', []),
                comments=record.get('Comments', []),
                added_on=registry_date(record, 'Added'),
                deprecated_on=registry_date(record, 'Deprecated'),
            )
            for tag, record in registry.get('grandfathered', {}).items()
        ],
        update_conflicts=True,
        update_fields=[
            'descriptions',
            'comments',
            'added_on',
            'deprecated_on',
        ],
        unique_fields=[
            'grandfathered_tag',
        ],
    )

    registered_tags = {
        tag: [entry.pk]
        for tag, entry in Language.objects.in_bulk(
            registry.get('grandfathered', {}), field_name='grandfathered_tag'
        ).items()
    }
    for tag, record in registry.get('redundant', {}).items():
        ids = find_or_create_language_tag(
            tag, primary, extlangs, scripts, regions, variants
        )
        registered_tags[tag] = ids
        Language.objects.filter(pk__in=ids).update(
            descriptions=record.get('Description', []),
            comments=record.get('Comments', []),
            added_on=registry_date(record, 'Added'),
            deprecated_on=registry_date(record, 'Deprecated'),
        )

    for records in (registry.get('grandfathered', {}), registry.get('redundant', {})):
        for tag, record in records.items():
            preferred = registry_value(record, 'Preferred-Value')
            target_ids = registered_tags.get(preferred)
            if preferred and target_ids is None:
                target_ids = find_or_create_language_tag(
                    preferred, primary, extlangs, scripts, regions, variants
                )
            Language.objects.filter(pk__in=registered_tags[tag]).update(
                preferred_value_id=target_ids[0] if target_ids else None,
            )


def find_or_create_language_tag(
    tag: str,
    primary: dict[str, PrimaryLanguageSubtag],
    extlangs: dict[int, ExtendedLanguageSubtag],
    scripts: dict[str, ScriptSubtag],
    regions: dict[str, RegionSubtag],
    variants: dict[str, VariantSubtag],
) -> list[int]:
    """
    Resolve a tag by its components and ordered variants, creating it if needed.
    """
    code, *parts = tag.split('-')
    language = primary[code]
    extended = (
        extlangs.get(primary[parts[0]].pk) if parts and parts[0] in primary else None
    )
    if extended and extended.prefix_id == language.pk:
        parts.pop(0)
    else:
        extended = None
    script = scripts[parts.pop(0)] if parts and parts[0] in scripts else None
    region = regions[parts.pop(0)] if parts and parts[0] in regions else None
    variant_ids = [variants[part].pk for part in parts]
    matches = (
        Language.objects.filter(
            primary_language=language,
            extlang=extended,
            script=script,
            region=region,
            private_use='',
            extensions__isnull=True,
        )
        .order_by('pk')
        .prefetch_related(
            models.Prefetch(
                'variant_links',
                queryset=LanguageVariant.objects.order_by('position'),
            ),
        )
    )
    matching_ids = [
        match.pk
        for match in matches
        if [link.variant_id for link in match.variant_links.all()] == variant_ids
    ]
    if matching_ids:
        return matching_ids
    saved = Language.objects.create(
        primary_language=language,
        extlang=extended,
        script=script,
        region=region,
    )
    LanguageVariant.objects.bulk_create(
        [
            LanguageVariant(language=saved, variant_id=variant_id, position=position)
            for position, variant_id in enumerate(variant_ids)
        ],
    )
    return [saved.pk]


def sync_preferred_subtags(
    model: type[LocaleModel],
    entries: dict[str, LocaleModel],
    records: dict[str, RegistryRecord],
) -> None:
    """
    Link replacements after importing the subtags of this type.
    """
    replacements = []
    for code, entry in entries.items():
        target = entries.get(registry_value(records[code], 'Preferred-Value'))
        target_id = target.pk if target is not None else None
        if entry.preferred_value_id != target_id:
            entry.preferred_value_id = target_id
            replacements.append(entry)
    model.objects.bulk_update(
        replacements,
        [
            'preferred_value',
        ],
    )


@transaction.atomic
def sync_database(paths: dict[str, Path]) -> None:
    """
    Import the locale datasets as an atomic, repeatable update.
    """
    file_date, registry = read_registry_snapshot(paths['iana'])
    countries = upsert(
        Country,
        [
            Country(
                alpha2=country._alpha2_code,
                alpha3=country._alpha3_code,
                numeric_code=country._numeric_code,
                name=country._short_name_lower_case or country._short_name,
                name_full=country._full_name or '',
            )
            for country in iso3166_1.load_countries(
                paths['iso-3166-1-details'],
                paths['iso-3166-1-fallback'],
            ).values()
        ],
        'alpha2',
        'alpha3',
        'numeric_code',
        'name',
        'name_full',
    )
    script_names = {
        code: script.name_en
        for code, script in iso15924.load_scripts(paths['iso-15924']).items()
    }
    scripts = upsert(
        ScriptSubtag,
        [
            ScriptSubtag(
                code=code,
                name=script_names.get(code) or registry_value(record, 'Description'),
                descriptions=record.get('Description', []),
                comments=record.get('Comments', []),
                added_on=registry_date(record, 'Added'),
                deprecated_on=registry_date(record, 'Deprecated'),
            )
            for code, record in registry.get('script', {}).items()
        ],
        'code',
        'name',
        'descriptions',
        'comments',
        'added_on',
        'deprecated_on',
    )
    numeric_countries = {
        country.numeric_code: country for country in countries.values()
    }
    region_names = m49_names(unm49.read_country_rows(paths['un-m-49']))
    regions = upsert(
        RegionSubtag,
        [
            RegionSubtag(
                code=code,
                name=region_names.get(code) or registry_value(record, 'Description'),
                descriptions=record.get('Description', []),
                comments=record.get('Comments', []),
                added_on=registry_date(record, 'Added'),
                deprecated_on=registry_date(record, 'Deprecated'),
                country=countries.get(code) or numeric_countries.get(code),
            )
            for code, record in registry.get('region', {}).items()
        ],
        'code',
        'name',
        'descriptions',
        'comments',
        'added_on',
        'deprecated_on',
        'country',
    )
    variants = upsert(
        VariantSubtag,
        [
            VariantSubtag(
                code=code,
                name=registry_value(record, 'Description'),
                prefixes=record.get('Prefix', []),
                descriptions=record.get('Description', []),
                comments=record.get('Comments', []),
                added_on=registry_date(record, 'Added'),
                deprecated_on=registry_date(record, 'Deprecated'),
            )
            for code, record in registry.get('variant', {}).items()
        ],
        'code',
        'name',
        'prefixes',
        'descriptions',
        'comments',
        'added_on',
        'deprecated_on',
    )
    primary = sync_primary_languages(registry['language'], paths, scripts)
    ExtendedLanguageSubtag.objects.bulk_create(
        [
            ExtendedLanguageSubtag(
                language=primary[code],
                prefix=primary[registry_value(record, 'Prefix')],
                suppress_script=scripts.get(registry_value(record, 'Suppress-Script')),
                macrolanguage=primary.get(registry_value(record, 'Macrolanguage')),
                scope=language_scope(record),
                descriptions=record.get('Description', []),
                comments=record.get('Comments', []),
                added_on=registry_date(record, 'Added'),
                deprecated_on=registry_date(record, 'Deprecated'),
            )
            for code, record in registry.get('extlang', {}).items()
        ],
        update_conflicts=True,
        update_fields=[
            'prefix',
            'suppress_script',
            'macrolanguage',
            'scope',
            'descriptions',
            'comments',
            'added_on',
            'deprecated_on',
        ],
        unique_fields=[
            'language',
        ],
    )
    extlangs = ExtendedLanguageSubtag.objects.in_bulk(field_name='language_id')
    sync_preferred_subtags(PrimaryLanguageSubtag, primary, registry['language'])
    sync_preferred_subtags(ScriptSubtag, scripts, registry.get('script', {}))
    sync_preferred_subtags(RegionSubtag, regions, registry.get('region', {}))
    sync_preferred_subtags(VariantSubtag, variants, registry.get('variant', {}))
    sync_preferred_subtags(
        ExtendedLanguageSubtag,
        {code: extlangs[primary[code].pk] for code in registry.get('extlang', {})},
        registry.get('extlang', {}),
    )
    sync_language_tags(registry, primary, extlangs, scripts, regions, variants)
    IANARegistryImport.objects.create(file_date=file_date)
