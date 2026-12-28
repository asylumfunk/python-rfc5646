"""
Read IANA Language Subtag Registry snapshots and build typed collections.

The [registry](https://www.rfc-editor.org/rfc/rfc5646#section-3.1)
describes individual subtags and complete language tags. Its
[UTF-8 file format](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.1)
starts with a file date and separates records with `%%`. Each record has a
type, a `Subtag` or `Tag` identifier and one or more descriptions. See
[RFC 5646 §3.1.2](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.2)
for the record types and their fields.

Use [`read_registry_snapshot`][read_registry_snapshot] for the date and raw
records, or [`read_registry`][read_registry] for the records alone. Both
readers unfold continuation lines, preserve repeated fields and expand
language and region ranges. They reject duplicate identifiers within a
record type without regard to case.

For routine lookups, import the collections from `rfc5646.subtag.iana`.
They come from [`IanaSubtagRegistry`][rfc5646.subtag.iana.IanaSubtagRegistry]
and share a cached snapshot of the bundled file.
Each [`RegistryCollection`][RegistryCollection] builds its own index of
immutable [`RegistryEntry`][RegistryEntry] records on first access.

Attributes:
    BUNDLED_REGISTRY_PATH: Path to the registry file shipped with the package.
    RegistryRecord: Mapping from field names to lists of values in file order.
    Registry: Mapping from record types to mappings of identifiers to
        `RegistryRecord` objects. Keys preserve the spelling of single codes.
    EntryT: Type variable bound to `RegistryEntry` that identifies the record
        class returned by a collection.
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
    Read the records from a fresh registry snapshot.

    Args:
        path: UTF-8 registry file to read.
        include_ranges: Keep remaining identifiers containing `..`, such as
            script ranges. Language and region ranges expand in either mode.

    Returns:
        A mutable registry indexed by record type and identifier. Each call
            reads the file independently of the bundled cache.

    Raises:
        OSError: The file cannot be read.
        UnicodeDecodeError: The file is not valid UTF-8.
        ValueError: The snapshot fails the checks described by
            [`read_registry_snapshot`][read_registry_snapshot].

    Examples:
        >>> from rfc5646.subtag import iana
        >>> records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        >>> records['language']['en']['Description']
        ['English']
    """
    return read_registry_snapshot(path, include_ranges=include_ranges)[1]


def read_registry_snapshot(
    path: Path, *, include_ranges: bool = False
) -> tuple[date, Registry]:
    """
    Read the file date and records from a single registry snapshot.

    Each continuation line extends the preceding field value with a separating
    space. Repeated fields retain their order. Duplicate checks apply within
    each record type after range expansion and before filtering, so a range
    can conflict with a single code. Different types may share an identifier.

    Args:
        path: UTF-8 registry file beginning with a `File-Date` header.
        include_ranges: Retain unexpanded `..` identifiers. Three-letter language
            and two-letter region ranges always expand into individual records
            with the corresponding `Subtag` values.

    Returns:
        A pair containing the header date and a mutable registry keyed first
            by `Type`, then by `Subtag` or `Tag`.

    Raises:
        OSError: The file cannot be read.
        UnicodeDecodeError: The file is not valid UTF-8.
        ValueError: The header, date or field syntax is invalid, a record lacks
            its type, identifier or description, a language or region range
            is malformed or reversed, an identifier repeats ignoring case,
            or no language records remain.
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
            if kind == 'language':
                codes = expand_alpha_range(code, width=3)
            elif kind == 'region':
                codes = expand_alpha_range(code, width=2)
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
    Read the first occurrence of a registry field.

    Args:
        fields: Raw fields of one record.
        field: Field name with its original casing, such as `'Description'`.

    Returns:
        The first value, or an empty string for an absent field or empty list.
            Access the list directly to retrieve all occurrences.
    """
    values = fields.get(field)
    if values:
        return values[0]
    return ''


def registry_date(fields: RegistryRecord, field: str) -> date | None:
    """
    Parse the first value of a date field.

    Args:
        fields: Raw fields of one record.
        field: Case-sensitive field name, usually `'Added'` or `'Deprecated'`.

    Returns:
        The date parsed from [`registry_value`][registry_value], or `None` if
            the first value is empty or the field has no values.

    Raises:
        ValueError: A nonempty value cannot be parsed by `date.fromisoformat`.

    Examples:
        >>> from rfc5646.subtag import iana
        >>> records = iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        >>> fields = records['variant']['heploc']
        >>> iana.registry_value(fields, 'Preferred-Value')
        'alalc97'
        >>> iana.registry_date(fields, 'Deprecated').isoformat()
        '2010-02-07'
    """
    value = registry_value(fields, field)
    if value:
        return date.fromisoformat(value)
    return None


@dataclass(frozen=True, slots=True)
class RegistryEntry:
    """
    Store immutable metadata for one registry identifier.

    Concrete subclasses supply the record type. A
    [`RegistryCollection`][RegistryCollection] converts repeated fields to tuples
    in file order and uses the first value of each single-valued field. Missing
    repeated fields yield empty tuples. Optional scalar fields default to `None`.

    Attributes:
        type: IANA record type supplied by the concrete class.
        code: Subtag or complete tag with the spelling used by the registry.
        descriptions: Names or descriptions of the registered identifier.
        added: Registration date, if recorded.
        deprecated: Deprecation date, if the identifier is deprecated.
        preferred_value: Immediate replacement, if specified by the
            [Preferred-Value field](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.7).
        prefixes: Tag prefixes associated with an extended language or variant.
        suppress_script: Script normally omitted when writing this language.
        macrolanguage: Identifier of the encompassing macrolanguage, if any.
        scope: Explicit language classification, such as `'collection'`.
        comments: Additional registry notes.

    Examples:
        >>> from rfc5646.subtag import iana
        >>> english = iana.LANGUAGES['en']
        >>> english.descriptions
        ('English',)
        >>> english.deprecated is None
        True
        >>> iana.GRANDFATHERED['i-klingon'].preferred_value
        'tlh'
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
    """
    Represent an individual subtag using the shared registry fields.

    The concrete class determines which fields apply. Optional scalar fields
    are `None` when absent and missing repeated fields yield empty tuples.

    Attributes:
        type: Subtag category supplied by the concrete class.
        code: Individual registry identifier.
        subtag: Alias for `code` using the registry's field name.
        descriptions: Descriptions in registry order.
        added: Registration date, if recorded.
        deprecated: Deprecation date, if any.
        preferred_value: Recommended replacement, if any.
        prefixes: Prefixes for an extended language or variant.
        suppress_script: Script normally omitted for a language.
        macrolanguage: Enclosing macrolanguage identifier.
        scope: Explicit language classification.
        comments: Additional registry notes.

    Examples:
        >>> from rfc5646.subtag import iana
        >>> iana.LANGUAGES['EN'].subtag
        'en'
    """

    __slots__ = ()

    @property
    def subtag(self) -> str:
        """
        Return the record's `Subtag` value.

        Returns:
            The individual code with its stored casing.
        """
        return self.code


class _WholeTag(RegistryEntry):
    """
    Represent a grandfathered or redundant tag as a single registry record.

    The identifier covers the entire tag. Fields specific to individual
    subtags retain their empty defaults.

    Attributes:
        type: Either `'grandfathered'` or `'redundant'`.
        code: Complete registered tag.
        tag: Alias for `code` using the registry's field name.
        descriptions: Descriptions in registry order.
        added: Registration date, if recorded.
        deprecated: Deprecation date, if any.
        preferred_value: Recommended replacement tag, if any.
        prefixes: Empty tuple for whole tags.
        suppress_script: Normally `None` for whole tags.
        macrolanguage: Normally `None` for whole tags.
        scope: Normally `None` for whole tags.
        comments: Additional registry notes.

    Examples:
        >>> from rfc5646.subtag import iana
        >>> iana.GRANDFATHERED['I-KLINGON'].tag
        'i-klingon'
    """

    __slots__ = ()

    @property
    def tag(self) -> str:
        """
        Return the record's `Tag` value.

        Returns:
            The complete identifier with its stored casing and separators.
        """
        return self.code


EntryT = TypeVar('EntryT', bound=RegistryEntry)


class RegistryCollection(Mapping[str, EntryT]):
    """
    Provide a read-only mapping for one type of registry record.

    The first ASCII lookup, iteration or length check loads all records of the
    selected type. The collection caches the index after every record passes
    validation. A missing record type produces an empty collection.

    Lookups ignore ASCII letter case. Iteration yields the original identifiers
    in registry order. Deprecated identifiers remain accessible under their own
    keys, even when the registry recommends replacements.

    Attributes:
        _load: Zero-argument callable that supplies the raw registry.
        _entry_type: Concrete [`RegistryEntry`][RegistryEntry] subclass whose
            `type` selects the records to index.
        _validate: Optional callback invoked once per record during index
            construction. It signals failure by raising an exception.
        _entries: Cached mapping from lowercase identifiers to typed records.

    Examples:
        >>> from rfc5646.subtag import iana
        >>> from rfc5646.subtag.region import RegionSubtag
        >>> def load():
        ...     return iana.read_registry(iana.BUNDLED_REGISTRY_PATH)
        >>> regions = iana.RegistryCollection(load, RegionSubtag)
        >>> regions['us'] is regions['US']
        True
        >>> 'US' in list(regions)
        True
        >>> regions.get('missing') is None
        True
    """

    def __init__(
        self,
        load: Callable[[], Registry],
        entry_type: type[EntryT],
        *,
        validate: Callable[[EntryT], None] | None = None,
    ) -> None:
        """
        Configure a collection without loading any records.

        Args:
            load: Callable returning a registry indexed by type and identifier.
            entry_type: Record class with a `type` matching the desired registry
                category and a constructor accepting the registry fields.
            validate: Optional callback accepting a constructed record. Exceptions
                propagate to the operation that first requests the index.
        """
        self._load = load
        self._entry_type = entry_type
        self._validate = validate

    @cached_property
    def _entries(self) -> dict[str, EntryT]:
        """
        Build and validate the index before caching it.

        All records are constructed before validation begins. Exceptions from
        the loader or validator propagate unchanged. After a failure, the next
        access retries construction.

        Returns:
            The lowercase index for the selected type, empty if the type is absent.

        Raises:
            KeyError: A supplied record lacks its `Description` field.
            ValueError: A registration or deprecation date cannot be parsed.
        """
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
        Look up a record without resolving preferred values.

        Args:
            code: ASCII subtag or complete tag in any letter case.

        Returns:
            The cached record matching the supplied identifier.

        Raises:
            KeyError: The key is missing or is not an ASCII string.
        """
        if not isinstance(code, str) or not code.isascii():
            raise KeyError(code)
        return self._entries[code.lower()]

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over the collection's identifiers.

        Returns:
            An iterator over stored codes in registry order with casing preserved.
        """
        return (entry.code for entry in self._entries.values())

    def __len__(self) -> int:
        """
        Count the records of the selected type.

        Returns:
            The number of indexed identifiers, including deprecated entries.
        """
        return len(self._entries)


def _preferred_code(code: str, entries: Mapping[str, RegistryEntry]) -> str:
    """
    Follow successive IANA preferred values until the chain ends.

    Args:
        code: Starting identifier in any letter case.
        entries: Registry records accessible by lowercase identifier.

    Returns:
        The last replacement with its stored casing, even if it has no record.
            If there is no replacement, the input spelling is preserved.

    Raises:
        ValueError: The chain revisits an identifier ignoring case.
    """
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
    Load the shared registry used by the default collections.

    Returns:
        The cached mutable registry, including unexpanded ranges needed for
            script processing. Treat it as read-only to avoid affecting other
            collections. Use `read_registry` for an independent copy.

    Raises:
        OSError: The bundled file cannot be read.
        ValueError: The bundled data cannot be decoded or parsed.
    """
    return read_registry(BUNDLED_REGISTRY_PATH, include_ranges=True)
