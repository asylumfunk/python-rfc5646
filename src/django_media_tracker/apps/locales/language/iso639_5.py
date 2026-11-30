"""
Represent language groups and families in the bundled ISO 639-5 snapshot.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import load_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-5.json'


@dataclass(frozen=True, slots=True)
class ISO6395LanguageGroup:
    """
    Store a language group or family and its published hierarchy and note code.
    """

    alpha3: str
    name_en: str
    name_fr: str
    iso_639_2: str
    hierarchy: str
    notes: str


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6395LanguageGroup]:
    """
    Read ISO 639-5 groups and families keyed by alpha-3 code.
    """
    return load_language_records(path, ISO6395LanguageGroup, 'alpha3')


LANGUAGES = LanguageCollection(load_languages)
