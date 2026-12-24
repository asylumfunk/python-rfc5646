"""
Read IANA snapshots and build typed registry collections.
"""

import re
from collections.abc import Callable
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from functools import cache
from functools import cached_property
from pathlib import Path
from typing import ClassVar
from typing import TypeVar

from rfc5646.common import REFERENCE_DIRECTORY
from rfc5646.common.codes import expand_alpha_range

BUNDLED_REGISTRY_PATH = REFERENCE_DIRECTORY / 'language_iana-subtag-registry.txt'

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
    seen_codes: dict[str, set[str]] = {}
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
            else:
                codes = (code,)
            seen = seen_codes.setdefault(kind, set())
            for entry_code in codes:
                key = entry_code.lower()
                if key in seen:
                    raise ValueError(
                        f'{path}: duplicate {kind} registry record {entry_code}.'
                    )
                seen.add(key)
                if not include_ranges and '..' in entry_code:
                    continue
                entry = fields
                if entry_code != code:
                    entry = dict(
                        fields,
                        Subtag=[
                            entry_code,
                        ],
                    )
                registry.setdefault(kind, {})[entry_code] = entry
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
        if not isinstance(code, str) or not code.isascii():
            raise KeyError(code)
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


def _preferred_code(code: str, entries: Mapping[str, RegistryEntry]) -> str:
    seen: set[str] = set()
    while (entry := entries.get(code.lower())) is not None and entry.preferred_value:
        key = code.lower()
        if key in seen:
            raise ValueError('IANA Preferred-Value cycle.')
        seen.add(key)
        code = entry.preferred_value
    return code


@cache
def _load_bundled_registry() -> Registry:
    """
    Share the bundled snapshot across the default registry collections.
    """
    return read_registry(BUNDLED_REGISTRY_PATH, include_ranges=True)
