"""
Expose read-only language collections backed by bundled ISO snapshots.
"""

import json
from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Iterator
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path
from typing import TypeVar

from django_media_tracker.apps.locales.common.codes import expand_alpha_range

LanguageT = TypeVar('LanguageT')


class LanguageCollection(Mapping[str, LanguageT]):
    """
    Load a snapshot lazily and look up primary and alternate codes by case.
    """

    def __init__(
        self,
        load: Callable[[], Mapping[str, LanguageT]],
        *,
        alternate_codes: Callable[[LanguageT], tuple[str | None, ...]] | None = None,
    ) -> None:
        """
        Defer reading the snapshot until the collection is used.
        """
        self._load = load
        self._alternate_codes = alternate_codes

    @cached_property
    def _languages(self) -> Mapping[str, LanguageT]:
        return self._load()

    @cached_property
    def _aliases(self) -> dict[str, LanguageT]:
        aliases: dict[str, LanguageT] = {}
        if self._alternate_codes is not None:
            for language in self._languages.values():
                for code in self._alternate_codes(language):
                    if code:
                        key = code.lower()
                        previous = aliases.setdefault(key, language)
                        if previous is not language:
                            raise ValueError(
                                f'Duplicate alternate language code: {code}.'
                            )
        return aliases

    def __getitem__(self, code: str) -> LanguageT:
        """
        Resolve an exact code first, with case-insensitive alias fallback.
        """
        key = code.lower()
        if key in self._languages:
            return self._languages[key]
        return self._aliases[key]

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over primary codes in snapshot order.
        """
        return iter(self._languages)

    def __len__(self) -> int:
        """
        Return the number of language records.
        """
        return len(self._languages)


def load_language_records(
    path: Path,
    record_type: type[LanguageT],
    code_field: str,
    *,
    alias_fields: tuple[str, ...] = (),
) -> dict[str, LanguageT]:
    """
    Read ISO records and assign separate objects to codes in a literal range.
    """
    rows = json.loads(path.read_text(encoding='utf-8'))['languages']
    return index_language_records(
        rows, record_type, code_field, path, alias_fields=alias_fields
    )


def index_language_records(
    rows: Iterable[dict[str, str | None]],
    record_type: type[LanguageT],
    code_field: str,
    source: Path | str,
    *,
    alias_fields: tuple[str, ...] = (),
) -> dict[str, LanguageT]:
    """
    Index parsed records by code and expand literal ranges into individual records.
    """
    languages: dict[str, LanguageT] = {}
    for row in rows:
        code = row[code_field]
        if not code:
            raise ValueError(f'{source}: missing language code.')
        for expanded in expand_alpha_range(code, width=3):
            key = expanded.lower()
            if key in languages:
                raise ValueError(f'{source}: duplicate language code {expanded}.')
            fields = row.copy()
            for field in (code_field, *alias_fields):
                if fields.get(field) == code:
                    fields[field] = expanded
            languages[key] = record_type(**fields)
    return languages
