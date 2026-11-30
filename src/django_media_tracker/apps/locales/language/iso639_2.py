"""
Represent ISO 639-2 languages through their ISO 639-3 cross-references.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import index_language_records
from django_media_tracker.apps.locales.language import iso639_3

SNAPSHOT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-2.txt'
DEFAULT_PATH = iso639_3.DEFAULT_PATH


@dataclass(frozen=True, slots=True)
class ISO6392Language:
    """
    Store an ISO 639-2 entry with its bibliographic and terminological codes.
    """

    alpha2: str | None
    alpha3_bibliographic: str
    alpha3_terminological: str
    name_en: str
    name_fr: str


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6392Language]:
    """
    Derive ISO 639-2 records from the ISO 639-3 collection's cross-references.
    """
    source = (
        iso639_3.LANGUAGES if path == DEFAULT_PATH else iso639_3.load_languages(path)
    )
    return {
        language.part2t: ISO6392Language(
            alpha2=language.part1,
            alpha3_bibliographic=language.part2b or language.part2t,
            alpha3_terminological=language.part2t,
            name_en=language.ref_name,
            name_fr='',
        )
        for language in source.values()
        if language.part2t
    }


def parse_languages(
    text: str, *, source: Path | str = 'ISO 639-2'
) -> dict[str, ISO6392Language]:
    """
    Parse the publisher's pipe-delimited code list for validation and comparison.
    """
    rows = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        columns = line.split('|')
        if len(columns) != 5:
            raise ValueError(f'{source}: expected five columns on line {line_number}.')
        bibliographic, terminological, alpha2, name_en, name_fr = columns
        rows.append(
            {
                'alpha2': alpha2 or None,
                'alpha3_bibliographic': bibliographic,
                'alpha3_terminological': terminological or bibliographic,
                'name_en': name_en,
                'name_fr': name_fr,
            },
        )
    if not rows:
        raise ValueError(f'{source}: no ISO 639-2 language records.')
    return index_language_records(
        rows,
        ISO6392Language,
        'alpha3_terminological',
        source,
        alias_fields=('alpha3_bibliographic',),
    )


LANGUAGES = LanguageCollection(
    load_languages,
    alternate_codes=lambda language: (
        language.alpha2,
        language.alpha3_bibliographic,
    ),
)
