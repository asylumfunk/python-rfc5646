"""
Represent countries, areas, and historical changes from UN M49 snapshots.
"""

import csv
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from functools import cached_property
from io import StringIO
from pathlib import Path
from typing import TYPE_CHECKING

from django_media_tracker.apps.locales.geography.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.geography.common import CountryCollection

if TYPE_CHECKING:
    from django_media_tracker.apps.locales.geography import Country
    from django_media_tracker.apps.locales.geography import MetaCountryCollection
    from django_media_tracker.apps.locales.subtag.iana import RegionSubtag

DEFAULT_PATH = REFERENCE_DIRECTORY / 'country_un-m-49.csv'
HISTORY_PATH = REFERENCE_DIRECTORY / 'country_un-m-49_history.json'
COUNTRY_COLUMNS = {
    'Global Code': 'global_code',
    'Global Name': 'global_name',
    'Region Code': 'region_code',
    'Region Name': 'region_name',
    'Sub-region Code': 'subregion_code',
    'Sub-region Name': 'subregion_name',
    'Intermediate Region Code': 'intermediate_region_code',
    'Intermediate Region Name': 'intermediate_region_name',
    'Country or Area': 'country_or_area',
    'M49 Code': 'm49_code',
    'ISO-alpha2 Code': 'iso_alpha2_code',
    'ISO-alpha3 Code': 'iso_alpha3_code',
    'Least Developed Countries (LDC)': 'least_developed_countries',
    'Land Locked Developing Countries (LLDC)': 'landlocked_developing_countries',
    'Small Island Developing States (SIDS)': 'small_island_developing_states',
}


@dataclass(frozen=True, slots=True)
class UNM49Country:
    """
    Store a UN M49 country or area and its geographic classifications.
    """

    _country_or_area: str
    _m49_code: str
    _global_code: str
    _global_name: str
    _region_code: str
    _region_name: str
    _subregion_code: str
    _subregion_name: str
    _intermediate_region_code: str
    _intermediate_region_name: str
    _iso_alpha2_code: str = ''
    _iso_alpha3_code: str = ''
    _least_developed_countries: bool = False
    _landlocked_developing_countries: bool = False
    _small_island_developing_states: bool = False

    @property
    def iana_region(self) -> 'RegionSubtag | None':
        """
        Resolve an IANA region subtag by numeric M49 country or area code.
        """
        from django_media_tracker.apps.locales.subtag import iana

        return iana.REGIONS.get(self.code)

    @property
    def planet(self) -> 'Planet':
        """
        Resolve the planet identified by the global code.
        """
        return PLANETS[self._global_code]

    @property
    def region(self) -> 'Region | None':
        """
        Resolve the region when the country has a region code.
        """
        return REGIONS[self._region_code] if self._region_code else None

    @property
    def subregion(self) -> 'SubRegion | None':
        """
        Resolve the subregion when the country has a subregion code.
        """
        return SUBREGIONS[self._subregion_code] if self._subregion_code else None

    @property
    def intermediate_region(self) -> 'IntermediateRegion | None':
        """
        Resolve the intermediate region when the country has its code.
        """
        if self._intermediate_region_code:
            return INTERMEDIATE_REGIONS[self._intermediate_region_code]
        return None

    @property
    def parent(self) -> 'IntermediateRegion | SubRegion | Region | Planet':
        """
        Resolve the deepest geographic classification for this country or area.
        """
        return self.intermediate_region or self.subregion or self.region or self.planet

    @property
    def code(self) -> str:
        """
        Return the three-digit UN M49 code.
        """
        return self._m49_code

    @property
    def name(self) -> str:
        """
        Return the record's display name.
        """
        return self._country_or_area


def parse_country_rows(
    text: str, *, source: Path | str = 'UN M49'
) -> list[dict[str, str]]:
    """
    Parse the English UN Overview snapshot, keeping codes as text.
    """
    reader = csv.reader(StringIO(text, newline=''), strict=True)
    header = next(reader, [])
    if header != list(COUNTRY_COLUMNS):
        raise ValueError(f'{source}: invalid UN M49 CSV header.')
    records = []
    for row in reader:
        if not row:
            continue
        if len(row) != len(COUNTRY_COLUMNS) or not row[8] or not row[9]:
            raise ValueError(f'{source}: invalid UN M49 row on line {reader.line_num}.')
        records.append(dict(zip(COUNTRY_COLUMNS.values(), row, strict=True)))
    if not records:
        raise ValueError(f'{source}: no UN M49 country records.')
    return records


def read_country_rows(path: Path) -> list[dict[str, str]]:
    """
    Read the local English Overview CSV, preserving leading zeros.
    """
    return parse_country_rows(path.read_text(encoding='utf-8'), source=path)


def _load_countries(path: Path = DEFAULT_PATH) -> dict[str, UNM49Country]:
    """
    Read the synced UN CSV, using M49 codes for entries without alpha-2 codes.
    """
    countries: dict[str, UNM49Country] = {}
    for record in read_country_rows(path):
        fields: dict[str, str | bool] = {
            f'_{key}': value for key, value in record.items()
        }
        for flag in (
            'least_developed_countries',
            'landlocked_developing_countries',
            'small_island_developing_states',
        ):
            fields[f'_{flag}'] = bool(record[flag])
        country = UNM49Country(**fields)
        code = country._iso_alpha2_code or country.code
        if not code or code in countries:
            raise ValueError(f'Missing or duplicate UN M49 country key: {code!r}')
        countries[code] = country
    return countries


class UNM49CountryCollection(CountryCollection[UNM49Country]):
    """
    Index UN countries and areas by M49 codes and their ISO aliases.
    """

    @cached_property
    def _countries_by_m49_code(self) -> dict[str, UNM49Country]:
        return {country.code: country for country in self._countries.values()}

    def __getitem__(self, code: str) -> UNM49Country:
        """
        Resolve three-digit M49 codes or fall back to ISO code lookup.
        """
        if len(code) == 3 and code.isascii() and code.isdecimal():
            return self._countries_by_m49_code[code]
        return super().__getitem__(code)


COUNTRIES = UNM49CountryCollection(
    _load_countries, alpha3_code=lambda country: country._iso_alpha3_code
)


class _GeographicNode:
    __slots__ = ()
    code: str

    def __getitem__(self, code: str) -> '_GeographicNode':
        """
        Look up a geographic child by M49 code.
        """
        return self.children[code]

    @property
    def iana_region(self) -> 'RegionSubtag | None':
        """
        Resolve the IANA region subtag registered for this M49 geographic code.
        """
        from django_media_tracker.apps.locales.subtag import iana

        return iana.REGIONS.get(self.code) if self.code else None

    @property
    def children(self) -> CountryCollection['_GeographicNode']:
        """
        Return the immediate geographic subdivisions keyed by M49 code.
        """
        return CountryCollection(lambda: _geography().children.get(self, {}))

    @property
    def countries(self) -> 'MetaCountryCollection':
        """
        Return the countries assigned directly to this geographic node.
        """
        from django_media_tracker.apps.locales import geography

        return geography.MetaCountryCollection(
            lambda: _geography().countries.get(self, {}), historical_aliases=False
        )


class _Subdivision(_GeographicNode):
    __slots__ = ()

    @property
    def parent(self) -> _GeographicNode:
        """
        Resolve the nearest classified geographic ancestor.
        """
        return _geography().parents[self]


@dataclass(frozen=True, slots=True)
class Planet(_GeographicNode):
    """
    Represent an M49 global area.
    """

    code: str
    name: str


@dataclass(frozen=True, slots=True)
class Region(_Subdivision):
    """
    Represent an M49 region within a global area.
    """

    code: str
    name: str
    global_code: str


@dataclass(frozen=True, slots=True)
class SubRegion(_Subdivision):
    """
    Represent an M49 subregion within a region.
    """

    code: str
    name: str
    region_code: str


@dataclass(frozen=True, slots=True)
class IntermediateRegion(_Subdivision):
    """
    Represent an M49 intermediate region within a subregion.
    """

    code: str
    name: str
    subregion_code: str


@dataclass(frozen=True, slots=True)
class GeographicGrouping(_GeographicNode):
    """
    Represent an M49 grouping spanning branches of the geographic hierarchy.
    """

    code: str
    name: str
    member_codes: tuple[str, ...]

    @property
    def children(self) -> CountryCollection[_GeographicNode]:
        """
        Return member regions available in the local snapshot.
        """
        return CountryCollection(self._load_members)

    def _load_members(self) -> dict[str, _GeographicNode]:
        return {
            code: member
            for code in self.member_codes
            if (member := SUBREGIONS.get(code) or INTERMEDIATE_REGIONS.get(code))
        }

    @property
    def countries(self) -> 'MetaCountryCollection':
        """
        Return the countries and areas in all member regions and their descendants.
        """
        from django_media_tracker.apps.locales import geography

        return geography.MetaCountryCollection(
            self._load_countries, historical_aliases=False
        )

    def _load_countries(self) -> dict[str, 'Country']:
        countries: dict[str, 'Country'] = {}
        pending = list(self.children.values())
        while pending:
            member = pending.pop()
            countries.update(member.countries)
            pending.extend(member.children.values())
        return countries


@dataclass(slots=True)
class _Geography:
    planets: dict[str, Planet]
    regions: dict[str, Region]
    subregions: dict[str, SubRegion]
    intermediate_regions: dict[str, IntermediateRegion]
    parents: dict[_Subdivision, _GeographicNode]
    children: dict[_GeographicNode, dict[str, _GeographicNode]]
    countries: dict[_GeographicNode, dict[str, 'Country']]


@cache
def _geography() -> _Geography:
    from django_media_tracker.apps.locales.geography import (
        COUNTRIES as combined_countries,
    )

    geography = _Geography(
        planets={},
        regions={},
        subregions={},
        intermediate_regions={},
        parents={},
        children=defaultdict(dict),
        countries=defaultdict(dict),
    )
    for country in combined_countries.values():
        record = country._unm49
        node: _GeographicNode
        if record is None:
            node = geography.planets.setdefault('', Planet('', ''))
        else:
            node = _assign_geographic_nodes(geography, record)
        geography.countries[node][country.code] = country
    return geography


def _assign_geographic_nodes(
    geography: _Geography, record: UNM49Country
) -> _GeographicNode:
    planet = geography.planets.setdefault(
        record._global_code, Planet(record._global_code, record._global_name)
    )
    node: _GeographicNode = planet
    if record._region_code:
        region = geography.regions.setdefault(
            record._region_code,
            Region(record._region_code, record._region_name, record._global_code),
        )
        geography.parents[region] = node
        geography.children[node][region.code] = region
        node = region
    if record._subregion_code:
        subregion = geography.subregions.setdefault(
            record._subregion_code,
            SubRegion(
                record._subregion_code, record._subregion_name, record._region_code
            ),
        )
        geography.parents[subregion] = node
        geography.children[node][subregion.code] = subregion
        node = subregion
    if record._intermediate_region_code:
        intermediate = geography.intermediate_regions.setdefault(
            record._intermediate_region_code,
            IntermediateRegion(
                record._intermediate_region_code,
                record._intermediate_region_name,
                record._subregion_code,
            ),
        )
        geography.parents[intermediate] = node
        geography.children[node][intermediate.code] = intermediate
        node = intermediate
    return node


PLANETS = CountryCollection(lambda: _geography().planets)
REGIONS = CountryCollection(lambda: _geography().regions)
SUBREGIONS = CountryCollection(lambda: _geography().subregions)
INTERMEDIATE_REGIONS = CountryCollection(lambda: _geography().intermediate_regions)
GROUPINGS = CountryCollection(
    lambda: {
        '003': GeographicGrouping(
            code='003',
            name='North America',
            member_codes=(
                '021',  # Northern America
                '013',  # Central America
                '029',  # Caribbean
            ),
        ),
    },
)


# These successors are described in prose without a matching code-change row.
# https://unstats.un.org/unsd/methodology/m49/#changes (footnotes 4 and 8)
# https://unstats.un.org/unsd/publication/SeriesM/Series_M49_Rev4%281999%29_en.pdf#page=49
_SUPPLEMENTAL_SUCCESSORS = {
    '532': (  # Netherlands Antilles including Aruba
        '530',  # Netherlands Antilles after Aruba separated
    ),
    '810': (  # USSR
        '112',  # Belarus
        '804',  # Ukraine
    ),
    '890': (  # Socialist Federal Republic of Yugoslavia
        '891',  # Yugoslavia, later Serbia and Montenegro
    ),
}

_FORMER_CODE = re.compile(
    r'^(?:Formerly part of|Formerly included in|Part of) .+?'
    r'\((?:previous )?numerical code ([0-9]{3})\)'
)
_M49_CODE_REFERENCE = re.compile(r'\b(?:numerical )?code ([0-9]{3})\b')


@dataclass(frozen=True, slots=True)
class UNM49Change:
    """
    Preserve one row from the UN M49 Changes tables.
    """

    change_type: str
    m49_codes: tuple[str, ...]
    country_or_area: str
    date_of_change: str | None
    note: str
    footnotes: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class UNM49HistoricalCode:
    """
    Group historical records and immediate successor codes for an M49 code.
    """

    code: str
    records: tuple[UNM49Change, ...]
    successor_codes: tuple[str, ...]

    @property
    def successors(
        self,
    ) -> 'tuple[UNM49Country | _GeographicNode | UNM49HistoricalCode, ...]':
        """
        Resolve available successor codes to current entries or historical codes.
        """
        collections = (
            COUNTRIES,
            PLANETS,
            REGIONS,
            SUBREGIONS,
            INTERMEDIATE_REGIONS,
            GROUPINGS,
            HISTORY,
        )
        entries = []
        for code in self.successor_codes:
            for collection in collections:
                if (entry := collection.get(code)) is not None:
                    entries.append(entry)
                    break
        return tuple(entries)


def _history_successors(records: list[UNM49Change]) -> dict[str, set[str]]:
    """
    Derive links from successor rows, retirement notes, and referenced footnotes.
    """
    retired_types = ('code_no_longer_in_use', 'code_removed')
    former_codes = {
        code
        for record in records
        if record.change_type in retired_types
        for code in record.m49_codes
    }
    successors: dict[str, set[str]] = defaultdict(set)
    for record in records:
        if record.change_type in retired_types:
            # These clauses name successor codes directly on the former entry.
            if match := re.search(r'\b(?:refer to|Merged with) (.+)', record.note):
                codes = _M49_CODE_REFERENCE.findall(match[1])
                for former in record.m49_codes:
                    successors[former].update(codes)
        elif record.change_type in ('code_change', 'code_reintroduced'):
            if match := _FORMER_CODE.match(record.note):
                former = match[1]
                if former in former_codes:
                    successors[former].update(record.m49_codes)
            elif re.fullmatch(r'See footnote [0-9]+/\.?', record.note):
                # Merge and reintroduction notes can list both sides of a change.
                for footnote in record.footnotes:
                    codes = _M49_CODE_REFERENCE.findall(footnote)
                    if any(code in codes for code in record.m49_codes):
                        for former in codes:
                            if former in former_codes:
                                successors[former].update(record.m49_codes)
    return successors


def _load_history(path: Path = HISTORY_PATH) -> dict[str, UNM49HistoricalCode]:
    """
    Index the local Changes snapshot by each three-digit code in each row.
    """
    snapshot = json.loads(path.read_text(encoding='utf-8'))
    footnotes = snapshot.get('notes', {})
    changes: dict[str, list[UNM49Change]] = defaultdict(list)
    records = []
    for row in snapshot['history']:
        record = UNM49Change(
            change_type=row['change_type'],
            m49_codes=tuple(row['m49_codes']),
            country_or_area=row['country_or_area'],
            date_of_change=row['date_of_change'],
            note=row['note'],
            footnotes=tuple(
                footnotes[key]
                for number in re.findall(r'\b([0-9]+)/', row['note'])
                if (key := f'ftn{number}') in footnotes
            ),
        )
        records.append(record)
        for code in record.m49_codes:
            changes[code].append(record)

    successors = _history_successors(records)
    for code, additional_codes in _SUPPLEMENTAL_SUCCESSORS.items():
        if code in changes:
            successors[code].update(additional_codes)

    return {
        code: UNM49HistoricalCode(
            code,
            tuple(changes_for_code),
            tuple(sorted(successors[code])),
        )
        for code, changes_for_code in changes.items()
    }


HISTORY = CountryCollection(_load_history)
