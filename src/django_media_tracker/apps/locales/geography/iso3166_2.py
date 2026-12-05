"""
Represent subdivisions from the synced ISO 3166-2 snapshot.
"""

import json
from collections import defaultdict
from collections.abc import Callable
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field
from dataclasses import replace
from functools import partial
from graphlib import TopologicalSorter
from pathlib import Path

from django_media_tracker.apps.locales import geography
from django_media_tracker.apps.locales.geography.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.geography.common import CountryCollection

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-2.json'


@dataclass(frozen=True, slots=True)
class ISO3166Subdivision:
    """
    Store a subdivision's code components and its published parent subdivision.
    """

    _alpha2: str
    _name: str
    _type: str
    _parent_code: str
    _subdivision_parent: 'ISO3166Subdivision | None' = None
    _load_children: 'Callable[[], Mapping[str, ISO3166Subdivision]] | None' = field(
        default=None, compare=False, repr=False
    )

    @property
    def parent(self) -> 'ISO3166Subdivision | geography.Country | None':
        """
        Return the parent subdivision, or resolve the country for a top-level entry.
        """
        return self._subdivision_parent or geography.COUNTRIES.get(self._parent_code)

    @property
    def children(self) -> 'CountryCollection[ISO3166Subdivision]':
        """
        Look up immediate subdivisions by suffix or full code.
        """
        return CountryCollection(
            self._load_children or dict, code_prefix=f'{self._parent_code}-'
        )

    @property
    def code(self) -> str:
        """
        Return the full ISO 3166-2 subdivision code.
        """
        return f'{self._parent_code}-{self._alpha2}'

    @property
    def name(self) -> str:
        """
        Return the record's display name.
        """
        return self._name


def _load_subdivisions(
    path: Path = DEFAULT_PATH,
) -> dict[str, ISO3166Subdivision]:
    """
    Read the synced ISO JSON and index subdivisions by their full code.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['3166-2']
    subdivisions: dict[str, ISO3166Subdivision] = {}
    parent_codes: dict[str, str] = {}
    children: dict[str, dict[str, ISO3166Subdivision]] = defaultdict(dict)
    for record in records:
        code = record['code']
        parent_code, _, alpha2 = code.partition('-')
        if not parent_code or not alpha2 or '-' in alpha2:
            raise ValueError(f'Invalid ISO 3166-2 code: {code!r}')
        if code in subdivisions:
            raise ValueError(f'Missing or duplicate ISO 3166-2 code: {code!r}')
        subdivision = ISO3166Subdivision(
            _alpha2=alpha2,
            _name=record['name'],
            _type=record['type'],
            _parent_code=parent_code,
            _load_children=partial(children.__getitem__, code),
        )
        subdivisions[code] = subdivision
        if parent := record.get('parent'):
            parent_codes[code] = parent

    hierarchy: TopologicalSorter[str] = TopologicalSorter()
    for code, parent in parent_codes.items():
        if parent not in subdivisions:
            raise ValueError(f'Unknown ISO 3166-2 parent {parent!r} for {code!r}.')
        hierarchy.add(code, parent)
    for code in hierarchy.static_order():
        if parent := parent_codes.get(code):
            subdivisions[code] = replace(
                subdivisions[code], _subdivision_parent=subdivisions[parent]
            )
    for code, parent in parent_codes.items():
        child = subdivisions[code]
        children[parent][child._alpha2] = child
    return subdivisions


SUBDIVISIONS = CountryCollection(_load_subdivisions)
