"""
Expose read-only country collections backed by local reference snapshots.
"""

from collections.abc import Callable
from collections.abc import Iterator
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path
from typing import Generic
from typing import TypeVar

REFERENCE_DIRECTORY = Path(__file__).resolve().parents[6] / 'etc'
CountryT = TypeVar('CountryT')


class CountryCollection(Mapping[str, CountryT], Generic[CountryT]):
    """
    Load a snapshot on first access and look up country codes case-insensitively.
    """

    def __init__(
        self,
        load: Callable[[], Mapping[str, CountryT]],
        *,
        code_prefix: str = '',
    ) -> None:
        """
        Store the snapshot loader and optional lookup prefix.
        """
        self._load = load
        self._code_prefix = code_prefix.upper()

    @cached_property
    def _countries(self) -> Mapping[str, CountryT]:
        return self._load()

    def __getitem__(self, code: str) -> CountryT:
        """
        Fetch a record by code, allowing an optional prefix on lookup.
        """
        key = code.upper()
        if key in self._countries:
            return self._countries[key]
        return self._countries[key.removeprefix(self._code_prefix)]

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over country codes.
        """
        return iter(self._countries)

    def __len__(self) -> int:
        """
        Return the number of countries.
        """
        return len(self._countries)
