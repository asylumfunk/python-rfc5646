"""
Represent extension registry records and parsed fields.
"""

import re
from abc import abstractmethod
from collections.abc import Callable
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import replace
from enum import StrEnum
from functools import cached_property
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING
from typing import ClassVar
from typing import Generic
from typing import TypeVar
from xml.etree.ElementTree import Element

if TYPE_CHECKING:
    from rfc5646.geography.iso3166_2 import ISO3166Subdivision
    from rfc5646.script.iso15924 import ISO15924Script
    from rfc5646.subtag.region import RegionSubtag


@dataclass(frozen=True, slots=True)
class ExtensionValue:
    """
    Describe a registered or selected extension value.

    Attributes:
        _canonical: the canonical code resolved by
            [`select_registered_value`][select_registered_value] from CLDR
            registry metadata before replacing code with the original
            input value.

                For example, the alias 'yes' resolves to the registered code
                'true' even when the registry provides no preferred
                replacement.
    """

    code: str
    name: str = ''
    _added_in_version: str | None = None
    _alias: tuple[str, ...] = ()
    _preferred: str | None = None
    _deprecated: bool = False
    _iana: str | None = None
    _region: str | None = None
    reference: 'ISO3166Subdivision | ISO15924Script | RegionSubtag | None' = None
    _canonical: str | None = None

    @property
    def code_canonical(self) -> str:
        """
        Return the effective canonical value code.
        """
        return self._canonical or self._preferred or self.code


class ExtensionValueType(StrEnum):
    """
    Identify the value selection rules for a CLDR extension key.
    """

    SINGLE = 'single'
    MULTIPLE = 'multiple'
    INCREMENTAL = 'incremental'
    ANY = 'any'


@dataclass(frozen=True, slots=True)
class ExtensionKey:
    """
    Describe a registered key and its allowed values.
    """

    code: str
    name: str
    _added_in_version: str | None
    _allowed: 'ExtensionValueCollection'
    value_type: ExtensionValueType = ExtensionValueType.SINGLE
    _alias: tuple[str, ...] = ()
    _deprecated: bool = False
    _preferred: str | None = None


Record = TypeVar('Record', ExtensionKey, ExtensionValue)


@dataclass(frozen=True)
class _Collection(Mapping[str, Record], Generic[Record]):
    records: Mapping[str, Record]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            'records',
            MappingProxyType(
                {code.lower(): record for code, record in self.records.items()}
            ),
        )

    def __getitem__(self, code: str) -> Record:
        return self.records[code.lower()]

    def __iter__(self) -> Iterator[str]:
        return iter(self.records)

    def __len__(self) -> int:
        return len(self.records)


@dataclass(frozen=True)
class ExtensionKeyCollection(_Collection[ExtensionKey]):
    """
    Index extension keys by code.
    """


@dataclass(frozen=True)
class ExtensionValueCollection(_Collection[ExtensionValue]):
    """
    Index extension values by code.
    """


def select_registered_value(key: ExtensionKey, value: str) -> ExtensionValue | None:
    """
    Resolve a literal registration or its wire-compatible alias.
    """
    selected = key._allowed.get(value)
    if selected is None:
        selected = next(
            (item for item in key._allowed.values() if value in item._alias),
            None,
        )
    if selected is None or selected.code.isupper():
        return None
    return replace(
        selected, code=value, _canonical=selected._preferred or selected.code
    )


SelectedValue = ExtensionValue | tuple[ExtensionValue, ...] | None


class BaseExtension(Mapping[str, SelectedValue]):
    """
    Provide read-only access to selected extension values.

    Use `str()` to render an extension according to its own `canonicalize`
    preference. Rendering the containing language tag leaves that preference
    unchanged.

    Concrete subclasses must implement `_render(self, *, canonicalize: bool)`
    and return a string. The inherited `__str__()` delegates to `_render()`
    with the extension's own preference. Use the supplied argument inside
    `_render()` because the containing tag can request a different mode.

    Attributes:
        SINGLETON: Single-character identifier for the extension.
        _extension: Original string including the singleton, such as
            `u-ca-gregory` or `t-de-m0-names`, or `None` for an absent extension.
        canonicalize: Default rendering mode for `str()`, independent of
            the containing language tag.
    """

    SINGLETON: ClassVar[str]

    def __init__(self, extension: str | None, *, canonicalize: bool = True) -> None:
        """
        Store the original extension and its default rendering preference.

        Args:
            extension: Complete extension including its singleton in any
                letter case, or `None` for an absent extension.
            canonicalize: Whether `str()` should use canonical rendering.
        """
        self._extension = extension
        self.canonicalize = canonicalize

    def __str__(self) -> str:
        """
        Render the extension using its own default preference.

        Returns:
            The extension including its singleton, or an empty string if absent.

        Raises:
            ValueError: The extension is invalid.
        """
        return self._render(canonicalize=self.canonicalize)

    @abstractmethod
    def _render(self, *, canonicalize: bool) -> str:
        """
        Render the extension without changing its default preference.

        Args:
            canonicalize: Apply canonical ordering and replacements.

        Returns:
            The extension including its singleton, or an empty string if absent.

        Raises:
            ValueError: The extension is invalid.
        """

    @property
    @abstractmethod
    def _parsed(self) -> tuple[object, dict[str, str]] | None:
        raise NotImplementedError

    @property
    @abstractmethod
    def _allowed_keys(self) -> ExtensionKeyCollection:
        raise NotImplementedError

    @staticmethod
    @abstractmethod
    def _select_values(
        key: ExtensionKey, value: str
    ) -> tuple[ExtensionValue, ...] | None:
        raise NotImplementedError

    @property
    def is_well_formed(self) -> bool:
        """
        Check extension syntax without loading the registry.
        """
        return self._parsed is not None

    @staticmethod
    def _parse_fields(
        parts: list[str], key_pattern: 're.Pattern[str]', *, allow_empty: bool
    ) -> dict[str, str] | None:
        fields: dict[str, str] = {}
        current = None
        for part in parts:
            if key_pattern.fullmatch(part):
                if part in fields or (
                    current is not None and not allow_empty and not fields[current]
                ):
                    return None
                current = part
                fields[current] = ''
            elif current is not None and re.fullmatch(r'[a-z0-9]{3,8}', part):
                fields[current] = '-'.join(filter(None, (fields[current], part)))
            else:
                return None
        if current is not None and not allow_empty and not fields[current]:
            return None
        return fields

    @cached_property
    def _selected(self) -> Mapping[str, tuple[ExtensionValue, ...] | None]:
        selected: dict[str, tuple[ExtensionValue, ...] | None] = {}
        if self._parsed is not None:
            for code, value in self._parsed[1].items():
                key = self._allowed_keys.get(code)
                if key:
                    selected[code] = self._select_values(key, value)
                else:
                    selected[code] = None
        return MappingProxyType(selected)

    def __getitem__(self, code: str) -> SelectedValue:
        if not isinstance(code, str) or not code.isascii():
            raise KeyError(code)
        code = code.lower()
        key = self._allowed_keys[code]
        if code not in self._selected:
            return None
        values = self._selected[code]
        if values is None:
            raise ValueError(f'Invalid selected value for {code!r}.')
        if key.value_type in (ExtensionValueType.MULTIPLE, ExtensionValueType.ANY):
            return values
        return values[0]

    def __iter__(self) -> Iterator[str]:
        return (code for code, values in self._selected.items() if values is not None)

    def __len__(self) -> int:
        return sum(1 for _ in self)

    def __contains__(self, code: object) -> bool:
        return (
            isinstance(code, str)
            and code.isascii()
            and self._selected.get(code.lower()) is not None
        )

    @property
    def is_valid(self) -> bool:
        """
        Check registered keys and selected values.
        """
        return self.is_well_formed and all(
            values is not None for values in self._selected.values()
        )

    def _canonical_fields(self, *, omit_true: bool = False) -> Iterator[str]:
        for code in sorted(self._selected):
            yield code
            for value in self._selected[code] or ():
                if not omit_true or value.code_canonical != 'true':
                    yield value.code_canonical


def load_snapshots(
    directory: Path,
    names: tuple[str, ...],
    reader: Callable[[bytes], ExtensionKeyCollection],
) -> ExtensionKeyCollection:
    """
    Combine registered keys from bundled snapshots.
    """
    keys: dict[str, ExtensionKey] = {}
    for filename in names:
        snapshot = reader((directory / filename).read_bytes())
        if keys.keys() & snapshot.keys():
            raise ValueError('Duplicate CLDR extension keys.')
        keys.update(snapshot)
    return ExtensionKeyCollection(keys)


def read_value(element: Element) -> ExtensionValue:
    """
    Read common CLDR value metadata.
    """
    return ExtensionValue(
        element.attrib['name'],
        element.attrib['description'],
        element.get('since'),
        tuple(element.get('alias', '').lower().split()),
        element.get('preferred'),
        element.get('deprecated') == 'true',
        element.get('iana'),
        element.get('region'),
    )
