"""
Represent languages in the bundled ISO 639-3 snapshot.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import load_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-3.json'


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
    return load_language_records(
        path,
        ISO6393Language,
        'id',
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
