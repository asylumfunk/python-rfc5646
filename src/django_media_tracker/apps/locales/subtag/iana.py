"""
Expose typed records from the local IANA Language Subtag Registry.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING
from typing import ClassVar
from typing import TypeVar

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.common.codes import expand_alpha_range
from django_media_tracker.apps.locales.language import iso639_1
from django_media_tracker.apps.locales.language import iso639_2
from django_media_tracker.apps.locales.language import iso639_3
from django_media_tracker.apps.locales.language import iso639_5
from django_media_tracker.apps.locales.script import iso15924

if TYPE_CHECKING:
    from django_media_tracker.apps.locales.geography import iso3166_1
    from django_media_tracker.apps.locales.geography import iso3166_3
    from django_media_tracker.apps.locales.geography import unm49

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iana-subtag-registry.txt'

RegistryRecord = dict[str, list[str]]
Registry = dict[str, dict[str, RegistryRecord]]


def read_registry(path: Path, *, include_ranges: bool = False) -> Registry:
    """
    Read IANA records and expand private-use language and region ranges.
    """
    return read_registry_snapshot(path, include_ranges=include_ranges)[1]


def read_registry_snapshot(
    path: Path, *, include_ranges: bool = False
) -> tuple[date, Registry]:
    """
    Read the file date and records from the same registry snapshot.
    """
    text = path.read_text(encoding='utf-8')
    header, separator, data = text.partition('\n%%\n')
    if not separator or not re.fullmatch(
        r'File-Date: [0-9]{4}-[0-9]{2}-[0-9]{2}', header
    ):
        raise ValueError(f'{path}: invalid IANA registry header.')
    try:
        file_date = date.fromisoformat(header.removeprefix('File-Date: '))
    except ValueError as error:
        raise ValueError(f'{path}: invalid IANA registry file date.') from error

    registry: Registry = {}
    for block in re.split(r'^%%$', data, flags=re.MULTILINE):
        fields: RegistryRecord = {}
        field = ''
        for line in block.splitlines():
            if not line.strip():
                continue
            if line[0].isspace() and field:
                fields[field][-1] = f'{fields[field][-1]} {line.strip()}'
                continue
            field, colon, value = line.partition(':')
            if not colon or not field:
                raise ValueError(f'{path}: invalid registry field {line!r}.')
            fields.setdefault(field, []).append(value.strip())
        if fields:
            kind = registry_value(fields, 'Type')
            code = registry_value(fields, 'Subtag') or registry_value(fields, 'Tag')
            if not kind or not code or not registry_value(fields, 'Description'):
                raise ValueError(f'{path}: registry record is missing required fields.')
            if kind in ('language', 'region'):
                codes = expand_alpha_range(code, width=3 if kind == 'language' else 2)
            elif not include_ranges and '..' in code:
                continue
            else:
                codes = (code,)
            entries = registry.setdefault(kind, {})
            for entry_code in codes:
                if entry_code in entries:
                    raise ValueError(
                        f'{path}: duplicate {kind} registry record {entry_code}.'
                    )
                entry = fields
                if entry_code != code:
                    entry = dict(
                        fields,
                        Subtag=[
                            entry_code,
                        ],
                    )
                entries[entry_code] = entry
    if not registry.get('language'):
        raise ValueError(f'{path}: no primary language records.')
    return file_date, registry


def registry_value(fields: RegistryRecord, field: str) -> str:
    """
    Return the first value of an IANA field, or an empty string.
    """
    values = fields.get(field)
    return values[0] if values else ''


def registry_date(fields: RegistryRecord, field: str) -> date | None:
    """
    Convert an IANA registration or deprecation date when one is present.
    """
    value = registry_value(fields, field)
    return date.fromisoformat(value) if value else None


@dataclass(frozen=True, slots=True)
class RegistryEntry:
    """
    Store the fields of an IANA registry entry, including repeatable fields.
    """

    type: ClassVar[str]
    code: str
    descriptions: tuple[str, ...]
    added: date | None
    deprecated: date | None = None
    preferred_value: str | None = None
    prefixes: tuple[str, ...] = ()
    suppress_script: str | None = None
    macrolanguage: str | None = None
    scope: str | None = None
    comments: tuple[str, ...] = ()


class _Subtag(RegistryEntry):
    __slots__ = ()

    @property
    def subtag(self) -> str:
        """
        Return the code of this subtag.
        """
        return self.code


class _WholeTag(RegistryEntry):
    __slots__ = ()

    @property
    def tag(self) -> str:
        """
        Return the registry's complete Tag value.
        """
        return self.code


@dataclass(frozen=True, slots=True)
class ISO639SupplementalLanguage:
    """
    Store a published ISO 639 assignment absent from the local tables.
    """

    code: str
    name: str
    scope: str


# https://mailarchive.ietf.org/arch/msg/ietf-languages/5omw-R9Mf1vricd2N0DDDXR4K5A/
_ASW = ISO639SupplementalLanguage(
    code='asw', name='Australian Indigenous Sign Languages', scope='collective'
)


class LanguageSubtag(_Subtag):
    """
    Represent a primary language subtag.
    """

    __slots__ = ()
    type = 'language'

    @property
    def language(
        self,
    ) -> (
        iso639_1.ISO6391Language
        | iso639_2.ISO6392Language
        | iso639_3.ISO6393Language
        | iso639_5.ISO6395LanguageGroup
        | iso639_1.ISO6391Retirement
        | iso639_2.ISO6392Retirement
        | iso639_3.ISO6393Retirement
        | ISO639SupplementalLanguage
    ):
        """
        Return the ISO 639 record for the original primary subtag.
        """
        code = self.code.lower()
        if len(code) == 2:
            sources = (iso639_1.LANGUAGES, iso639_1.RETIREMENTS)
        elif len(code) == 3:
            sources = (
                iso639_2.LANGUAGES,
                iso639_3.LANGUAGES,
                iso639_5.LANGUAGES,
                iso639_2.RETIREMENTS,
                iso639_3.RETIREMENTS,
            )
        else:
            sources = ()
        for source in sources:
            record = source.get(code)
            if record is not None and record.code == code:
                return record
        if code == _ASW.code:
            return _ASW
        raise ValueError(f'No ISO 639 language record for {self.code}.')


class ExtlangSubtag(_Subtag):
    """
    Represent an extended language subtag.
    """

    __slots__ = ()
    type = 'extlang'


class ScriptSubtag(_Subtag):
    """
    Represent a script subtag.
    """

    __slots__ = ()
    type = 'script'

    @property
    def iso_script(self) -> iso15924.ISO15924Script:
        """
        Return the ISO 15924 record for this subtag.
        """
        return iso15924.SCRIPTS[self.subtag]


class RegionSubtag(_Subtag):
    """
    Represent a region subtag.
    """

    __slots__ = ()
    type = 'region'

    @property
    def region(
        self,
    ) -> (
        iso3166_1.ISO3166Country
        | iso3166_1.ISO3166ReservedCode
        | iso3166_3.ISO3166FormerCountry
        | unm49.Planet
        | unm49.Region
        | unm49.SubRegion
        | unm49.IntermediateRegion
        | unm49.GeographicGrouping
        | unm49.UNM49Country
    ):
        """
        Return the exact ISO alpha-2 or UN M49 numeric target.
        """
        from django_media_tracker.apps.locales.geography import iso3166_1
        from django_media_tracker.apps.locales.geography import iso3166_3

        if len(self.code) == 2 and self.code.isascii() and self.code.isalpha():
            code = self.code.upper()
            country = iso3166_1.COUNTRIES.get_exact_alpha2(code)
            if country is not None:
                return country
            reserved = iso3166_1.RESERVED_CODES.get(code)
            if reserved is not None and reserved.code.upper() == code:
                return reserved
            former = [
                record
                for record in iso3166_3.COUNTRIES.values()
                if record._alpha_2 == code
            ]
            if len(former) == 1:
                return former[0]
        elif target := self.unm49_geography or (
            self.unm49_country if len(self.code) == 3 else None
        ):
            return target
        raise ValueError(f'No ISO 3166 or UN M49 region record for {self.code}.')

    @property
    def iso_country(self) -> 'iso3166_1.ISO3166Country | None':
        """
        Resolve an alpha-2 subtag through the ISO 3166-1 country collection.
        """
        from django_media_tracker.apps.locales.geography import iso3166_1

        if len(self.subtag) == 2 and self.subtag.isalpha():
            return iso3166_1.COUNTRIES.get(self.subtag)
        return None

    @property
    def unm49_country(self) -> unm49.UNM49Country | None:
        """
        Resolve an exact alpha-2 or M49 code to a UN country or area.
        """
        from django_media_tracker.apps.locales.geography import unm49

        if (len(self.subtag) == 2 and self.subtag.isalpha()) or (
            len(self.subtag) == 3 and self.subtag.isascii() and self.subtag.isdecimal()
        ):
            return unm49.COUNTRIES.get(self.subtag)
        return None

    @property
    def unm49_geography(
        self,
    ) -> (
        unm49.Planet
        | unm49.Region
        | unm49.SubRegion
        | unm49.IntermediateRegion
        | unm49.GeographicGrouping
        | None
    ):
        """
        Resolve a three-digit subtag to an exact UN M49 geographic entry.
        """
        from django_media_tracker.apps.locales.geography import unm49

        if len(self.subtag) == 3 and self.subtag.isascii() and self.subtag.isdecimal():
            return (
                unm49.PLANETS.get(self.subtag)
                or unm49.REGIONS.get(self.subtag)
                or unm49.SUBREGIONS.get(self.subtag)
                or unm49.INTERMEDIATE_REGIONS.get(self.subtag)
                or unm49.GROUPINGS.get(self.subtag)
            )
        return None


class VariantSubtag(_Subtag):
    """
    Represent a variant subtag.
    """

    __slots__ = ()
    type = 'variant'


class GrandfatheredTag(_WholeTag):
    """
    Represent a grandfathered language tag.
    """

    __slots__ = ()
    type = 'grandfathered'


class RedundantTag(_WholeTag):
    """
    Represent a redundant language tag.
    """

    __slots__ = ()
    type = 'redundant'


EntryT = TypeVar('EntryT', bound=RegistryEntry)


class RegistryCollection(Mapping[str, EntryT]):
    """
    Provide read-only, case-insensitive lookups by subtag or whole tag.
    """

    def __init__(
        self,
        load: Callable[[], Registry],
        entry_type: type[EntryT],
        *,
        validate: Callable[[EntryT], None] | None = None,
    ) -> None:
        """
        Defer loading records of the selected type until first access.
        """
        self._load = load
        self._entry_type = entry_type
        self._validate = validate

    @cached_property
    def _entries(self) -> dict[str, EntryT]:
        entries = {
            code.lower(): self._entry_type(
                code=code,
                descriptions=tuple(fields['Description']),
                added=registry_date(fields, 'Added'),
                deprecated=registry_date(fields, 'Deprecated'),
                preferred_value=registry_value(fields, 'Preferred-Value') or None,
                prefixes=tuple(fields.get('Prefix', ())),
                suppress_script=registry_value(fields, 'Suppress-Script') or None,
                macrolanguage=registry_value(fields, 'Macrolanguage') or None,
                scope=registry_value(fields, 'Scope') or None,
                comments=tuple(fields.get('Comments', ())),
            )
            for code, fields in self._load().get(self._entry_type.type, {}).items()
        }
        if self._validate is not None:
            for entry in entries.values():
                self._validate(entry)
        return entries

    def __getitem__(self, code: str) -> EntryT:
        """
        Retrieve an entry by code without regard to case.
        """
        return self._entries[code.lower()]

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over codes with their original case and registry order.
        """
        return (entry.code for entry in self._entries.values())

    def __len__(self) -> int:
        """
        Return the number of entries of this type.
        """
        return len(self._entries)


class IanaSubtagRegistry:
    """
    Share one local registry snapshot across the seven record collections.
    """

    def __init__(self, path: Path = DEFAULT_PATH) -> None:
        """
        Set up lazy collections for the selected local file.
        """
        self._path = path
        self.languages = RegistryCollection(
            self._load, LanguageSubtag, validate=self._validate_language
        )
        self.extlangs = RegistryCollection(self._load, ExtlangSubtag)
        self.scripts = RegistryCollection(self._load_scripts, ScriptSubtag)
        self.regions = RegistryCollection(
            self._load, RegionSubtag, validate=self._validate_region
        )
        self.variants = RegistryCollection(self._load, VariantSubtag)
        self.grandfathered = RegistryCollection(self._load, GrandfatheredTag)
        self.redundant = RegistryCollection(self._load, RedundantTag)

    @cached_property
    def _records(self) -> Registry:
        return read_registry(self._path, include_ranges=True)

    def _load(self) -> Registry:
        return self._records

    def _validate_region(self, entry: RegionSubtag) -> None:
        try:
            entry.region
        except ValueError as error:
            raise ValueError(f'{self._path}: {error}') from error

    def _validate_language(self, entry: LanguageSubtag) -> None:
        try:
            entry.language
        except ValueError as error:
            raise ValueError(f'{self._path}: {error}') from error

    def _load_scripts(self) -> Registry:
        scripts: dict[str, RegistryRecord] = {}
        seen: set[str] = set()
        for code, fields in self._records.get('script', {}).items():
            for expanded in expand_alpha_range(code, width=4):
                entry_code = expanded.title() if expanded != code else code
                key = entry_code.lower()
                if key in seen:
                    raise ValueError(
                        f'{self._path}: duplicate script registry record {entry_code}.'
                    )
                if entry_code not in iso15924.SCRIPTS:
                    raise ValueError(
                        f'{self._path}: script subtag {entry_code} '
                        'has no ISO 15924 record.'
                    )
                seen.add(key)
                entry = fields
                if entry_code != code:
                    entry = dict(
                        fields,
                        Subtag=[
                            entry_code,
                        ],
                    )
                scripts[entry_code] = entry
        return {
            'script': scripts,
        }


_registry = IanaSubtagRegistry()
LANGUAGES = _registry.languages
EXTLANGS = _registry.extlangs
SCRIPTS = _registry.scripts
REGIONS = _registry.regions
VARIANTS = _registry.variants
GRANDFATHERED = _registry.grandfathered
REDUNDANT = _registry.redundant
