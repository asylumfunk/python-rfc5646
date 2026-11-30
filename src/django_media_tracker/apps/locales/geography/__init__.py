"""
Expose read-only country collections backed by local reference snapshots.
"""

from collections.abc import Callable
from collections.abc import Iterator
from collections.abc import Mapping
from functools import cached_property
from typing import Generic
from typing import TypeVar

from django_media_tracker.apps.locales.common import (
    REFERENCE_DIRECTORY as REFERENCE_DIRECTORY,
)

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
        alpha3_code: Callable[[CountryT], str | None] | None = None,
    ) -> None:
        """
        Store the snapshot loader and optional lookup prefix and alpha-3 accessor.
        """
        self._load = load
        self._code_prefix = code_prefix.upper()
        self._alpha3_code = alpha3_code

    @cached_property
    def _countries(self) -> Mapping[str, CountryT]:
        return self._load()

    @cached_property
    def _countries_by_alpha3_code(self) -> dict[str, CountryT]:
        if self._alpha3_code is None:
            return {}
        return {
            code.upper(): country
            for country in self._countries.values()
            if (code := self._alpha3_code(country))
        }

    def __getitem__(self, code: str) -> CountryT:
        """
        Fetch a record by code, allowing an optional prefix on lookup.
        """
        key = code.upper()
        if key in self._countries:
            return self._countries[key]
        key = key.removeprefix(self._code_prefix)
        if key in self._countries or len(key) != 3 or self._alpha3_code is None:
            return self._countries[key]
        return self._countries_by_alpha3_code[key]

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
