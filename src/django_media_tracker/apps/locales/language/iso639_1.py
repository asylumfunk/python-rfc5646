"""
Represent languages in the bundled ISO 639-1 snapshot.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import load_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-1.json'


@dataclass(frozen=True, slots=True)
class ISO6391Language:
    """
    Store an ISO 639-1 code and its bilingual names and ISO 639-2 codes.
    """

    alpha2: str
    alpha3_bibliographic: str
    alpha3_terminological: str
    name_en: str
    name_fr: str


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6391Language]:
    """
    Read ISO 639-1 records keyed by alpha-2 code.
    """
    return load_language_records(path, ISO6391Language, 'alpha2', width=2)


LANGUAGES = LanguageCollection(load_languages)
