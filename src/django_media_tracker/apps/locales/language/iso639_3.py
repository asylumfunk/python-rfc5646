"""
Represent languages in the bundled ISO 639-3 snapshot.
"""

import csv
from dataclasses import dataclass
from dataclasses import fields
from io import StringIO
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import index_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-3.tab'


@dataclass(frozen=True, slots=True)
class ISO6393Language:
    """
    Store a language identifier, its classification, and ISO cross-references.
    """

    id: str
    part2b: str | None
    part2t: str | None
    part1: str | None
    scope: str
    language_type: str
    ref_name: str
    comment: str | None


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
    if sorted(headers) != sorted(field.name for field in fields(ISO6393Language)):
        raise ValueError(f'{source}: invalid ISO 639-3 table header.')
    reader.fieldnames = headers
    rows = []
    for row in reader:
        if None in row or any(value is None for value in row.values()):
            raise ValueError(
                f'{source}: invalid ISO 639-3 record on line {reader.line_num}.'
            )
        rows.append({key: value or None for key, value in row.items()})
    if not rows:
        raise ValueError(f'{source}: no ISO 639-3 language records.')
    return index_language_records(
        rows,
        ISO6393Language,
        'id',
        source,
        alias_fields=(
            'part2b',
            'part2t',
        ),
    )


LANGUAGES = LanguageCollection(
    load_languages,
    alternate_codes=lambda language: (
        language.part1,
        language.part2b,
        language.part2t,
    ),
)
