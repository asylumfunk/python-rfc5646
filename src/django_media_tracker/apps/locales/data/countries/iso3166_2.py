"""
Represent subdivisions from the synced ISO 3166-2 snapshot.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.data.countries import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.countries import CountryCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-2.json'


@dataclass(frozen=True, slots=True)
class ISO3166Subdivision:
    """
    Store a subdivision's code, name, type, and optional parent code.
    """

    code: str
    name: str
    type: str
    parent: str | None = None


def load_subdivisions(
    path: Path = DEFAULT_PATH,
) -> dict[str, ISO3166Subdivision]:
    """
    Read the synced ISO JSON and index subdivisions by their full code.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['3166-2']
    subdivisions: dict[str, ISO3166Subdivision] = {}
    for record in records:
        subdivision = ISO3166Subdivision(**record)
        code = subdivision.code
        if not code or code in subdivisions:
            raise ValueError(f'Missing or duplicate ISO 3166-2 code: {code!r}')
        subdivisions[code] = subdivision
    return subdivisions


SUBDIVISIONS = CountryCollection(load_subdivisions)
