"""
Represent languages and collections in the bundled ISO 639-2 snapshot.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import load_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-2.json'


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
    Read ISO 639-2 records keyed by terminological alpha-3 code.
    """
    return load_language_records(
        path,
        ISO6392Language,
        'alpha3_terminological',
        alias_fields=('alpha3_bibliographic',),
    )


LANGUAGES = LanguageCollection(
    load_languages,
    alternate_codes=lambda language: (
        language.alpha2,
        language.alpha3_bibliographic,
    ),
)
