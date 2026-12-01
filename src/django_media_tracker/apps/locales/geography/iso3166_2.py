"""
Represent subdivisions from the synced ISO 3166-2 snapshot.
"""

import json
from dataclasses import dataclass
from pathlib import Path

from django_media_tracker.apps.locales.geography import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.geography import CountryCollection
from django_media_tracker.apps.locales.geography import meta

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-2.json'


@dataclass(frozen=True, slots=True)
class ISO3166Subdivision:
    """
    Store a subdivision with its explicit or inferred parent code.
    """

    _code: str
    _name: str
    _type: str
    _parent_code: str | None = None

    def __post_init__(self) -> None:
        """
        Use the alpha-2 prefix when no parent code was supplied.
        """
        if self._parent_code is None:
            object.__setattr__(self, '_parent_code', self.code.partition('-')[0])

    @property
    def parent(self) -> meta.Country | None:
        """
        Resolve the combined country record using the subdivision code's alpha-2 prefix.
        """
        return meta.COUNTRIES.get(self.code.partition('-')[0])

    @property
    def code(self) -> str:
        """
        Return the full ISO 3166-2 subdivision code.
        """
        return self._code

    @property
    def name(self) -> str:
        """
        Return the record's display name.
        """
        return self._name


def load_subdivisions(
    path: Path = DEFAULT_PATH,
) -> dict[str, ISO3166Subdivision]:
    """
    Read the synced ISO JSON and index subdivisions by their full code.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['3166-2']
    subdivisions: dict[str, ISO3166Subdivision] = {}
    for record in records:
        subdivision = ISO3166Subdivision(
            _code=record['code'],
            _name=record['name'],
            _type=record['type'],
            _parent_code=record.get('parent'),
        )
        code = subdivision.code
        if not code or code in subdivisions:
            raise ValueError(f'Missing or duplicate ISO 3166-2 code: {code!r}')
        subdivisions[code] = subdivision
    return subdivisions


SUBDIVISIONS = CountryCollection(load_subdivisions)
