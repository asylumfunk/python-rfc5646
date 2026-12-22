"""
Represent extension registry records and parsed fields.
"""

from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import replace
from types import MappingProxyType
from typing import Generic
from typing import TypeVar


@dataclass(frozen=True, slots=True)
class ExtensionValue:
    """
    Describe a registered or selected extension value.
    """

    code: str
    name: str = ''
    _added_in_version: str | None = None
    _alias: tuple[str, ...] = ()
    preferred: str | None = None


@dataclass(frozen=True, slots=True)
class ExtensionKey:
    """
    Describe a field and its allowed and selected values.
    """

    code: str
    name: str
    _added_in_version: str | None
    _allowed: 'ExtensionValueCollection'
    _values: 'ExtensionValueCollection'
    value_type: str = 'single'
    selected_values: tuple[ExtensionValue, ...] = ()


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
    return replace(selected, code=value, preferred=selected.preferred or selected.code)
