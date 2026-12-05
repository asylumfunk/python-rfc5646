"""
Represent countries and territories from the synced ISO 3166-1 snapshot.
"""

import csv
import json
import re
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import cached_property
from itertools import chain
from pathlib import Path
from typing import TYPE_CHECKING

from django_media_tracker.apps.locales.common.codes import expand_alpha_range
from django_media_tracker.apps.locales.geography import iso3166_3
from django_media_tracker.apps.locales.geography.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.geography.common import CountryCollection

if TYPE_CHECKING:
    from django_media_tracker.apps.locales.subtag.iana import RegionSubtag

DETAILS_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-1_details.json'
FALLBACK_PATH = REFERENCE_DIRECTORY / 'country_iso-3166-1_fallback.csv'
DEFAULT_PATH = DETAILS_PATH
_USER_ASSIGNED_ALPHA2_RANGES = (
    'AA',
    'QM-QZ',
    'XA-XZ',
    'ZZ',
)
_USER_ASSIGNED_ALPHA3_RANGES = (
    'AAA-AAZ',
    'QMA-QZZ',
    'XAA-XZZ',
    'ZZA-ZZZ',
)


@dataclass(frozen=True, slots=True)
class ISO3166Country:
    """
    Store an ISO assignment and the accompanying details from the snapshot.
    """

    _alpha2_code: str
    _alpha3_code: str
    _numeric_code: str
    _short_name: str
    _short_name_lower_case: str
    _full_name: str | None = None
    _remarks: str | None = None
    _independent: bool | None = None
    _territory_name: str | None = None
    _status: str | None = None
    _subdivision_categories: list[dict[str, object]] | None = None
    _subdivisions: list[dict[str, object]] | None = None
    _additional_information: list[dict[str, object]] | None = None
    _change_history: list[dict[str, object]] | None = None

    @property
    def iana_region(self) -> 'RegionSubtag | None':
        """
        Resolve the IANA region subtag registered for this alpha-2 code.
        """
        from django_media_tracker.apps.locales.subtag import iana

        return iana.REGIONS.get(self._alpha2_code) if self._alpha2_code else None

    @property
    def code(self) -> str:
        """
        Return the alpha-2 code or the sole code of a user-assigned entry.
        """
        return self._alpha2_code or self._alpha3_code or self._numeric_code

    @property
    def name(self) -> str:
        """
        Return the record's display name.
        """
        return self._short_name_lower_case


class ReservationStatus(StrEnum):
    """
    Identify the three ISO 3166-1 reservation categories.
    """

    EXCEPTIONAL = 'Exceptionally reserved'
    TRANSITIONAL = 'Transitionally reserved'
    INDETERMINATE = 'Indeterminately reserved'


@dataclass(frozen=True, slots=True)
class ISO3166ReservedCode:
    """
    Store a reservation and any other codes associated with its source record.
    """

    code: str
    status: ReservationStatus
    name: str | None = None
    alpha3_code: str | None = None
    numeric_code: str | None = None


def _index_reserved_codes(
    rows: Iterable[dict[str, str | None]], *, source: Path | str
) -> dict[str, ISO3166ReservedCode]:
    """
    Validate and index reserved records by their alpha-2 codes.
    """
    reservations = {}
    for row in rows:
        code = row['alpha2_code']
        alpha3 = row.get('alpha3_code')
        numeric = row.get('numeric_code')
        if not code or not re.fullmatch(r'[A-Z]{2}', code):
            raise ValueError(f'{source}: invalid reserved alpha-2 code {code!r}.')
        if code in reservations:
            raise ValueError(f'{source}: duplicate reserved alpha-2 code {code!r}.')
        if alpha3 is not None and not re.fullmatch(r'[A-Z]{3}', alpha3):
            raise ValueError(f'{source}: invalid reserved alpha-3 code {alpha3!r}.')
        if numeric is not None and not re.fullmatch(r'[0-9]{3}', numeric):
            raise ValueError(f'{source}: invalid associated numeric code {numeric!r}.')
        reservations[code] = ISO3166ReservedCode(
            code=code,
            status=ReservationStatus(row['status']),
            name=row.get('name'),
            alpha3_code=alpha3,
            numeric_code=numeric,
        )
    if not reservations:
        raise ValueError(f'{source}: no ISO 3166-1 reserved codes.')
    return reservations


def _load_reserved_codes(path: Path = DEFAULT_PATH) -> dict[str, ISO3166ReservedCode]:
    """
    Build a reserved-code view from the shared ISO 3166-1 snapshot.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['countries']
    reserved_statuses = {status.value for status in ReservationStatus}
    rows = []
    for record in records:
        if record.get('status') not in reserved_statuses:
            continue
        alpha2 = record.get('alpha2_code')
        alpha3 = record.get('alpha3_code')
        if alpha2 == 'GF' and alpha3 == 'ASC':
            alpha2 = 'AC'
        numeric = record.get('numeric_code')
        rows.append(
            {
                'alpha2_code': alpha2,
                'alpha3_code': alpha3,
                'numeric_code': str(numeric).zfill(3) if numeric is not None else None,
                'name': record.get('short_name_lower_case')
                or record.get('short_name')
                or record.get('name'),
                'status': record['status'],
            },
        )
    return _index_reserved_codes(rows, source=path)


class ISO3166ReservedCodeCollection(CountryCollection[ISO3166ReservedCode]):
    """
    Look up reserved elements and preserve shared historical numeric codes.
    """

    @cached_property
    def _by_related_code(self) -> dict[str, tuple[ISO3166ReservedCode, ...]]:
        entries: dict[str, list[ISO3166ReservedCode]] = defaultdict(list)
        for record in self._countries.values():
            for code in (record.alpha3_code, record.numeric_code):
                if code is not None:
                    entries[code].append(record)
        return {code: tuple(records) for code, records in entries.items()}

    def lookup_all(self, code: str) -> tuple[ISO3166ReservedCode, ...]:
        """
        Return all records matching an alpha-2, alpha-3, or numeric code.
        """
        key = code.upper()
        if (record := self._countries.get(key)) is not None:
            return (record,)
        return self._by_related_code.get(key, ())

    def __getitem__(self, code: str) -> ISO3166ReservedCode:
        """
        Return the unique match for a reserved or associated code.
        """
        matches = self.lookup_all(code)
        if len(matches) != 1:
            raise KeyError(code)
        return matches[0]


RESERVED_CODES = ISO3166ReservedCodeCollection(_load_reserved_codes)


def load_countries(
    path: Path = DEFAULT_PATH,
    fallback_path: Path | None = None,
) -> dict[str, ISO3166Country]:
    """
    Build assigned countries from the details and fallback snapshots.
    """
    records = json.loads(path.read_text(encoding='utf-8'))['countries']
    if path == DEFAULT_PATH:
        fallback_path = fallback_path or FALLBACK_PATH
    if fallback_path is not None:
        with fallback_path.open(encoding='utf-8', newline='') as source:
            fallbacks = list(csv.DictReader(source))
        present_codes = {
            record.get('alpha2_code')
            for record in records
            if record.get('status') == 'Officially assigned'
        }
        for fallback in fallbacks:
            code = fallback['Alpha-2']
            if code in present_codes:
                continue
            independent = fallback['Independent']
            if independent == 'true':
                independent = 'Yes'
            elif independent == 'false':
                independent = 'No'
            elif independent == '':
                independent = None
            else:
                raise ValueError(
                    f'Invalid English ISO 3166-1 Independent value: {independent!r}'
                )
            records.append(
                {
                    'alpha2_code': code,
                    'alpha3_code': fallback['Alpha-3'],
                    'numeric_code': fallback['Numeric'],
                    'short_name': fallback['Name'].upper(),
                    'short_name_lower_case': fallback['Name'],
                    'independent': independent,
                    'remarks': fallback['Remarks'] or None,
                    'status': 'Officially assigned',
                },
            )
    countries: dict[str, ISO3166Country] = {}
    for record in records:
        if record.get('status') not in (None, 'Officially assigned'):
            continue
        for entry in record.get('change_history') or []:
            if date_text := entry.get('date'):
                entry['date'] = date.fromisoformat(date_text)
        normalized = record.copy()
        numeric = normalized.get('numeric_code')
        if numeric is not None:
            normalized['numeric_code'] = str(numeric).zfill(3)
        normalized['short_name'] = normalized.get('short_name') or ''
        normalized['short_name_lower_case'] = (
            normalized.get('short_name_lower_case') or normalized['short_name'].title()
        )
        independent = normalized.get('independent')
        if independent == 'Yes':
            normalized['independent'] = True
        elif independent == 'No':
            normalized['independent'] = False
        elif independent in ('', None):
            normalized['independent'] = None
        else:
            raise ValueError(f'Invalid ISO 3166-1 Independent value: {independent!r}')
        country = ISO3166Country(
            **{
                f'_{key}': value
                for key, value in normalized.items()
                if f'_{key}' in ISO3166Country.__dataclass_fields__
            }
        )
        code = country._alpha2_code
        if not code or code in countries:
            raise ValueError(f'Missing or duplicate ISO 3166-1 alpha-2 code: {code!r}')
        countries[code] = country
    return countries


def _load_user_assigned_codes() -> dict[str, ISO3166Country]:
    alpha2 = (
        code
        for bounds in _USER_ASSIGNED_ALPHA2_RANGES
        for code in expand_alpha_range(bounds, width=2)
    )
    alpha3 = (
        code
        for bounds in _USER_ASSIGNED_ALPHA3_RANGES
        for code in expand_alpha_range(bounds, width=3)
    )
    numeric = (str(number) for number in range(900, 1000))
    return {
        code: ISO3166Country(
            _alpha2_code=code if len(code) == 2 else '',
            _alpha3_code=code if len(code) == 3 and code.isalpha() else '',
            _numeric_code=code if code.isdecimal() else '',
            _short_name='USER-ASSIGNED',
            _short_name_lower_case='User-assigned',
            _status='User-assigned',
        )
        for code in chain(alpha2, alpha3, numeric)
    }


USER_ASSIGNED = CountryCollection(_load_user_assigned_codes)


class ISO3166CountryCollection(CountryCollection[ISO3166Country]):
    """
    Resolve current countries, user-assigned codes, and historical aliases.
    """

    def get_exact_alpha2(self, code: str) -> ISO3166Country | None:
        """
        Look up an assigned or user-assigned alpha-2 code directly.
        """
        if len(code) != 2 or not code.isascii() or not code.isalpha():
            return None
        return self._countries.get(code.upper()) or USER_ASSIGNED.get(code)

    @cached_property
    def _countries_by_numeric_code(self) -> dict[str, ISO3166Country]:
        return {country._numeric_code: country for country in self._countries.values()}

    def __getitem__(self, code: str) -> ISO3166Country:
        """
        Resolve published assignments and replacements before using a placeholder.
        """
        if len(code) == 3 and code.isdecimal():
            if country := self._countries_by_numeric_code.get(code):
                return country
        try:
            return super().__getitem__(code)
        except KeyError:
            pass
        try:
            return iso3166_3.lookup_country_alias(code, self._countries)
        except KeyError:
            if country := USER_ASSIGNED.get(code):
                return country
            raise


COUNTRIES = ISO3166CountryCollection(
    load_countries, alpha3_code=lambda country: country._alpha3_code
)
