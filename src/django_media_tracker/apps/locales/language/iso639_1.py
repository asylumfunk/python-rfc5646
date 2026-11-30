"""
Represent ISO 639-1 languages derived from the ISO 639-2 collection.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.language import LanguageCollection
from django_media_tracker.apps.locales.language import iso639_2

DEFAULT_PATH = iso639_2.DEFAULT_PATH


@dataclass(frozen=True, slots=True)
class ISO6391Language:
    """
    Store an ISO 639-1 alpha-2 code and its name fields.
    """

    alpha2: str
    name_en: str
    name_fr: str


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6391Language]:
    """
    Select alpha-2 records, reusing the ISO 639-2 collection by default.
    """
    source = (
        iso639_2.LANGUAGES if path == DEFAULT_PATH else iso639_2.load_languages(path)
    )
    languages: dict[str, ISO6391Language] = {}
    for record in source.values():
        if not record.alpha2:
            continue
        code = record.alpha2.lower()
        if code == 'sh':
            # ISO 639-3 retains this deprecated alpha-2 code for historical lookup.
            continue
        if code in languages:
            raise ValueError(f'{path}: duplicate alpha-2 language code {code}.')
        languages[code] = ISO6391Language(code, record.name_en, record.name_fr)
    return languages


LANGUAGES = LanguageCollection(load_languages)
