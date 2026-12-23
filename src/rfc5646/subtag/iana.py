"""
Expose typed records from the local IANA Language Subtag Registry.
"""

from __future__ import annotations

import re
from collections import ChainMap
from collections.abc import Callable
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from functools import cached_property
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING
from typing import ClassVar
from typing import TypeVar

from rfc5646.common import REFERENCE_DIRECTORY
from rfc5646.common.codes import expand_alpha_range
from rfc5646.language import iso639_1
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.script import iso15924

if TYPE_CHECKING:
    from rfc5646.geography import iso3166_1
    from rfc5646.geography import iso3166_3
    from rfc5646.geography import unm49

if TYPE_CHECKING:
    from rfc5646.subtag.extension.t import TransformedExtension
    from rfc5646.subtag.extension.u import LocaleExtension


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
        from rfc5646.geography import iso3166_1
        from rfc5646.geography import iso3166_3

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
        from rfc5646.geography import iso3166_1

        if len(self.subtag) == 2 and self.subtag.isalpha():
            return iso3166_1.COUNTRIES.get(self.subtag)
        return None

    @property
    def unm49_country(self) -> unm49.UNM49Country | None:
        """
        Resolve an exact alpha-2 or M49 code to a UN country or area.
        """
        from rfc5646.geography import unm49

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
        from rfc5646.geography import unm49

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


_TAG_PATTERN = re.compile(
    r'([a-z]{2,8})(?:-([a-z]{3}))?(?:-([a-z]{4}))?'
    r'(?:-([a-z]{2}|[0-9]{3}))?'
    r'((?:-(?:[a-z0-9]{5,8}|[0-9][a-z0-9]{3}))*)'
    r'((?:-[0-9a-wy-z](?:-[a-z0-9]{2,8})+)*)'
    r'(-x(?:-[a-z0-9]{1,8})+)?',
)
_PRIVATE_TAG = re.compile(r'x(?:-[a-z0-9]{1,8})+')
_EXTENSION_BLOCK = re.compile(r'-([0-9a-wy-z])((?:-[a-z0-9]{2,8})+)')
# https://unicode.org/reports/tr35/#BCP_47_Conformance
_REGISTERED_EXTENSIONS = frozenset('tu')


def _matches_prefix(before: list[str], prefix: str) -> bool:
    wanted = prefix.lower().split('-')
    if wanted[0] != before[0]:
        return False
    remaining = iter(before[1:])
    return all(part in remaining for part in wanted[1:])


def _preferred_code(code: str, entries: Mapping[str, RegistryEntry]) -> str:
    seen: set[str] = set()
    while (entry := entries.get(code)) is not None and entry.preferred_value:
        key = code.lower()
        if key in seen:
            raise ValueError('IANA Preferred-Value cycle.')
        seen.add(key)
        code = entry.preferred_value
    return code


@dataclass(frozen=True, slots=True)
class TagComponents:
    """
    Hold the explicit components commonly used for tag filtering.
    """

    language: str | None
    script: str | None
    region: str | None


class LanguageTag:
    """
    Validate and render a language tag using the local IANA registry.
    """

    def __init__(
        self,
        tag: str | None = None,
        *,
        language: str | None = None,
        extlang: str | None = None,
        script: str | None = None,
        region: str | None = None,
        variants: tuple[str, ...] | list[str] | None = None,
        extensions: tuple[tuple[str, str], ...] | list[tuple[str, str]] | None = None,
        private_use: tuple[str, ...] | list[str] | None = None,
        grandfathered: str | None = None,
        canonicalize: bool = True,
    ) -> None:
        """
        Accept a complete tag or its individual components.
        """
        self.canonicalize = canonicalize
        components = (
            language,
            extlang,
            script,
            region,
            variants,
            extensions,
            private_use,
        )
        if tag is not None:
            if grandfathered is not None or any(
                part is not None for part in components
            ):
                raise TypeError('Supply either a complete tag or tag components.')
            self._tag = tag
            self._valid_shape = True
        elif grandfathered is not None:
            self._tag = grandfathered
            self._valid_shape = (
                all(part is None for part in components)
                and grandfathered.isascii()
                and grandfathered in GRANDFATHERED
            )
        else:
            variant_suffix = ''.join(f'-{value}' for value in variants or ())
            extension_suffix = ''.join(
                f'-{key}-{value}' for key, value in extensions or ()
            )
            private_suffix = '-x-' + '-'.join(private_use) if private_use else ''
            fields = tuple(value or '' for value in components[:4])
            self._tag = (
                '-'.join(filter(None, fields))
                + variant_suffix
                + extension_suffix
                + private_suffix
            )
            if not any(fields):
                self._tag = self._tag.removeprefix('-')
            match = _TAG_PATTERN.fullmatch(self._tag.lower())
            self._valid_shape = (
                all(value is None or value for value in components[:4])
                and all(value and '-' not in value for value in variants or ())
                and all(
                    len(key) == 1
                    and re.fullmatch(r'[a-z0-9]{2,8}(?:-[a-z0-9]{2,8})*', value.lower())
                    for key, value in extensions or ()
                )
                and all(value and '-' not in value for value in private_use or ())
                and (
                    (
                        match is not None
                        and match.groups(default='')
                        == tuple(
                            value.lower()
                            for value in (
                                *fields,
                                variant_suffix,
                                extension_suffix,
                                private_suffix,
                            )
                        )
                    )
                    or (
                        not any(fields)
                        and not variants
                        and not extensions
                        and bool(private_use)
                    )
                )
            )

    @cached_property
    def extensions(self) -> ExtensionCollection:
        """
        Return cached extension objects indexed by singleton.
        """
        match = _TAG_PATTERN.fullmatch(self._tag.lower())
        return ExtensionCollection(
            _EXTENSION_BLOCK.findall(match.group(6)) if match else [],
            canonicalize=self.canonicalize,
        )

    @property
    def is_valid(self) -> bool:
        """
        Check the original tag for RFC 5646 syntax and compatible registrations.
        """
        tag = self._tag
        if not self._valid_shape or not tag.isascii():
            return False
        if tag in GRANDFATHERED or _PRIVATE_TAG.fullmatch(tag.lower()):
            return True
        match = _TAG_PATTERN.fullmatch(tag.lower())
        if match is None:
            return False
        language, extlang, script, region, variants, extensions, _ = match.groups('')
        if language not in LANGUAGES or (script and script not in SCRIPTS):
            return False
        if region and region not in REGIONS:
            return False
        if extlang:
            entry = EXTLANGS.get(extlang)
            if entry is None or language not in entry.prefixes:
                return False
        before = list(filter(None, (language, extlang, script, region)))
        seen: set[str] = set()
        for variant in variants.split('-')[1:]:
            record = VARIANTS.get(variant)
            if record is None or variant in seen:
                return False
            if record.prefixes and not any(
                _matches_prefix(before, prefix) for prefix in record.prefixes
            ):
                return False
            before.append(variant)
            seen.add(variant)
        singletons = [key for key, _ in _EXTENSION_BLOCK.findall(extensions)]
        transformed = self.extensions['t'] if 't' in singletons else None
        if transformed is not None and not transformed.is_valid:
            return False
        locale = self.extensions['u'] if 'u' in singletons else None
        if locale is not None and not locale.is_valid:
            return False
        return len(singletons) == len(
            set(singletons)
        ) and _REGISTERED_EXTENSIONS.issuperset(singletons)

    @property
    def components(self) -> TagComponents:
        """
        Return the explicit language, script, and region of a valid tag.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid language tag: {self._tag!r}.')
        if self._tag not in GRANDFATHERED:
            match = _TAG_PATTERN.fullmatch(self._tag.lower())
            if match is not None:
                language, _, script, region, *_ = match.groups('')
                return TagComponents(
                    language, script.title() or None, region.upper() or None
                )
        return TagComponents(None, None, None)

    def __str__(self) -> str:
        """
        Render a valid tag in conventional case, optionally canonicalizing it.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid language tag: {self._tag!r}.')
        tag = self._tag
        if self.canonicalize:
            tag = _preferred_code(tag, ChainMap(GRANDFATHERED, REDUNDANT))
        if (whole := GRANDFATHERED.get(tag)) is not None:
            return whole.code
        if _PRIVATE_TAG.fullmatch(tag.lower()):
            return tag.lower()
        match = _TAG_PATTERN.fullmatch(tag.lower())
        if match is None:
            raise ValueError(f'Invalid preferred language tag: {tag!r}.')
        language, extlang, script, region, variants, extensions, private = match.groups(
            ''
        )
        variant_codes = variants.split('-')[1:]
        if self.canonicalize:
            if extlang and (preferred := EXTLANGS[extlang].preferred_value):
                language, extlang = preferred, ''
            language = _preferred_code(language, LANGUAGES)
            script = _preferred_code(script, SCRIPTS) if script else ''
            region = _preferred_code(region, REGIONS) if region else ''
            variant_codes = [_preferred_code(code, VARIANTS) for code in variant_codes]
            transformed = self.extensions.t
            locale = self.extensions.u
            extensions = ''.join(
                f'-{transformed}'
                if key == 't'
                else f'-{locale}'
                if key == 'u'
                else f'-{key}{payload}'
                for key, payload in sorted(_EXTENSION_BLOCK.findall(extensions))
            )
        suffix = extensions + private
        core = [
            language.lower(),
            extlang,
            script.title(),
            region.upper(),
            *variant_codes,
        ]
        if self.canonicalize:
            entry = LANGUAGES.get(language)
            if script and entry is not None and script.title() == entry.suppress_script:
                without_script = '-'.join(filter(None, (core[0], core[1], *core[3:])))
                if LanguageTag(without_script + suffix).is_valid:
                    core[2] = ''
        result = '-'.join(filter(None, core)) + suffix
        if self.canonicalize and not LanguageTag(result).is_valid:
            raise ValueError(f'Invalid canonical language tag: {result!r}.')
        return result


class ExtensionCollection(Mapping[str, 'TransformedExtension | LocaleExtension']):
    """
    Index present extensions and provide cached empty registered extensions.
    """

    __slots__ = ('_present', '_objects')

    def __init__(self, blocks: list[tuple[str, str]], *, canonicalize: bool) -> None:
        """
        Construct registered extension objects without loading their registries.
        """
        from rfc5646.subtag.extension.t import TransformedExtension
        from rfc5646.subtag.extension.u import LocaleExtension

        payloads = {}
        for key, payload in blocks:
            payloads.setdefault(key, payload)
        self._present = tuple(key for key in payloads if key in _REGISTERED_EXTENSIONS)
        self._objects = MappingProxyType(
            {
                't': TransformedExtension(
                    't' + payloads['t'] if 't' in payloads else None,
                    canonicalize=canonicalize,
                ),
                'u': LocaleExtension(
                    'u' + payloads['u'] if 'u' in payloads else None,
                    canonicalize=canonicalize,
                ),
            }
        )

    def __getitem__(self, key: str) -> TransformedExtension | LocaleExtension:
        if not isinstance(key, str) or not key.isascii():
            raise KeyError(key)
        return self._objects[key.lower()]

    def __iter__(self) -> Iterator[str]:
        return iter(self._present)

    def __len__(self) -> int:
        return len(self._present)

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and key.isascii() and key.lower() in self._present

    def __getattr__(self, key: str) -> TransformedExtension | LocaleExtension:
        if key in _REGISTERED_EXTENSIONS:
            return self[key]
        raise AttributeError(key)
