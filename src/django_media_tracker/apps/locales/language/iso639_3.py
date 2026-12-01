"""
Represent languages in the bundled ISO 639-3 snapshot.
"""

import csv
from dataclasses import dataclass
from enum import StrEnum
from io import StringIO
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language.common import LanguageCollection
from django_media_tracker.apps.locales.language.common import index_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-3.tab'
COLUMN_FIELDS = {
    'id': '_alpha3',
    'part2b': '_alpha3b',
    'part2t': '_alpha3t',
    'part1': '_alpha2',
    'scope': '_scope',
    'language_type': '_type',
    'ref_name': 'name',
    'comment': '_comment',
}


class LanguageScope(StrEnum):
    """
    Identify the scopes used by ISO 639-3 language codes.
    """

    INDIVIDUAL = 'I'
    MACROLANGUAGE = 'M'
    SPECIAL = 'S'


class LanguageType(StrEnum):
    """
    Identify published language types, including the legacy ancient type.
    """

    ANCIENT = 'A'
    CONSTRUCTED = 'C'
    EXTINCT = 'E'
    HISTORICAL = 'H'
    LIVING = 'L'
    SPECIAL = 'S'


@dataclass(frozen=True, slots=True)
class ISO6393Language:
    """
    Store a language identifier, its classification, and ISO cross-references.
    """

    _alpha3: str
    _alpha3b: str | None
    _alpha3t: str | None
    _alpha2: str | None
    _scope: LanguageScope
    _type: LanguageType
    name: str
    _comment: str | None

    @property
    def code(self) -> str:
        """
        Return the ISO 639-3 alpha-3 identifier.
        """
        return self._alpha3


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6393Language]:
    """
    Read ISO 639-3 records keyed by their alpha-3 identifier.
    """
    return parse_languages(path.read_text(encoding='utf-8-sig'), source=path)


def parse_languages(
    text: str, *, source: Path | str = 'ISO 639-3'
) -> dict[str, ISO6393Language]:
    """
    Parse the publisher's tab-delimited table.
    """
    reader = csv.DictReader(StringIO(text, newline=''), delimiter='\t')
    headers = [name.lower() for name in reader.fieldnames or []]
    if sorted(headers) != sorted(COLUMN_FIELDS):
        raise ValueError(f'{source}: invalid ISO 639-3 table header.')
    reader.fieldnames = [COLUMN_FIELDS[header] for header in headers]
    rows = []
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(
                f'{source}: invalid ISO 639-3 record on line {reader.line_num}.'
            )
        fields = {key: value or None for key, value in row.items()}
        try:
            fields['_scope'] = LanguageScope(row['_scope'])
        except ValueError as error:
            raise ValueError(
                f'{source}: invalid ISO 639-3 scope on line {reader.line_num}.'
            ) from error
        try:
            fields['_type'] = LanguageType(row['_type'])
        except ValueError as error:
            raise ValueError(
                f'{source}: invalid ISO 639-3 language type on line {reader.line_num}.'
            ) from error
        rows.append(fields)
    if not rows:
        raise ValueError(f'{source}: no ISO 639-3 language records.')
    return index_language_records(
        rows,
        ISO6393Language,
        '_alpha3',
        source,
        alias_fields=(
            '_alpha3b',
            '_alpha3t',
        ),
    )


LANGUAGES = LanguageCollection(
    load_languages,
    alternate_codes=lambda language: (
        language._alpha2,
        language._alpha3b,
        language._alpha3t,
    ),
)
