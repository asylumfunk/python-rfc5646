"""
Represent ISO 639-1 languages derived from the ISO 639-2 collection.
"""

from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.language import iso639_2
from django_media_tracker.apps.locales.language.common import LanguageCollection

DEFAULT_PATH = iso639_2.DEFAULT_PATH


@dataclass(frozen=True, slots=True)
class ISO6391Language:
    """
    Store an ISO 639-1 alpha-2 code and its name fields.
    """

    _alpha2: str
    name: str

    @property
    def code(self) -> str:
        """
        Return the ISO 639-1 alpha-2 code.
        """
        return self._alpha2


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6391Language]:
    """
    Select alpha-2 records, reusing the ISO 639-2 collection by default.
    """
    source = (
        iso639_2.LANGUAGES if path == DEFAULT_PATH else iso639_2.load_languages(path)
    )
    languages: dict[str, ISO6391Language] = {}
    for record in source.values():
        if not record._alpha2:
            continue
        code = record._alpha2.lower()
        if code == 'sh':
            # ISO 639-3 retains this deprecated alpha-2 code for historical lookup.
            continue
        if code in languages:
            raise ValueError(f'{path}: duplicate alpha-2 language code {code}.')
        languages[code] = ISO6391Language(code, record.name)
    return languages


LANGUAGES = LanguageCollection(load_languages)
