"""
Represent subdivisions from the synced ISO 3166-2 snapshot.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.data.countries import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.data.countries import CountryCollection
from django_media_tracker.apps.locales.data.countries import iso3166_1

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-2.json'


@dataclass(frozen=True, slots=True)
class ISO3166Subdivision:
    """
    Store a subdivision with its explicit or inferred parent code.
    """

    code: str
    name: str
    type: str
    parent_code: str | None = None

    def __post_init__(self) -> None:
        """
        Use the alpha-2 prefix when no parent code was supplied.
        """
        if self.parent_code is None:
            object.__setattr__(self, 'parent_code', self.code.partition('-')[0])

    @property
    def parent(self) -> iso3166_1.ISO3166Country | None:
        """
        Resolve the country using the subdivision code's alpha-2 prefix.
        """
        return iso3166_1.COUNTRIES.get(self.code.partition('-')[0])


def load_subdivisions(
    path: Path = DEFAULT_PATH,
) -> dict[str, ISO3166Subdivision]:
    """
    Read the synced ISO JSON and index subdivisions by their full code.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['3166-2']
    subdivisions: dict[str, ISO3166Subdivision] = {}
    for record in records:
        parent_code = record.pop('parent', None)
        subdivision = ISO3166Subdivision(**record, parent_code=parent_code)
        code = subdivision.code
        if not code or code in subdivisions:
            raise ValueError(f'Missing or duplicate ISO 3166-2 code: {code!r}')
        subdivisions[code] = subdivision
    return subdivisions


SUBDIVISIONS = CountryCollection(load_subdivisions)
