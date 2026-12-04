"""
Represent languages, macrolanguage memberships, and retirements from SIL.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from io import StringIO
from pathlib import Path

from django_media_tracker.apps.locales.common import REFERENCE_DIRECTORY
from django_media_tracker.apps.locales.language.common import LanguageCollection
from django_media_tracker.apps.locales.language.common import index_language_records

DEFAULT_PATH = REFERENCE_DIRECTORY / 'language_iso-639-3.tab'
MACROLANGUAGES_PATH = REFERENCE_DIRECTORY / 'language_iso-639-3-macrolanguages.tab'
RETIREMENTS_PATH = REFERENCE_DIRECTORY / 'language_iso-639-3-retirements.tab'
COLUMN_FIELDS = {
    'id': '_alpha3',
    'part2b': '_alpha3b',
    'part2t': '_alpha3t',
    'part1': '_alpha2',
    'scope': '_scope',
    'language_type': '_type',
    'ref_name': 'name',
    'comment': '_comment',
}


class LanguageScope(StrEnum):
    """
    Identify the scopes used by ISO 639-3 language codes.
    """

    INDIVIDUAL = 'I'
    MACROLANGUAGE = 'M'
    SPECIAL = 'S'


class LanguageType(StrEnum):
    """
    Identify published language types, including the legacy ancient type.
    """

    ANCIENT = 'A'
    CONSTRUCTED = 'C'
    EXTINCT = 'E'
    HISTORICAL = 'H'
    LIVING = 'L'
    SPECIAL = 'S'


class MacrolanguageMemberStatus(StrEnum):
    """
    Identify whether SIL lists a member code as active or retired.
    """

    ACTIVE = 'A'
    RETIRED = 'R'


class RetirementReason(StrEnum):
    """
    Preserve the reasons published in SIL's retirement table.
    """

    CODE_CHANGE = 'C'
    DUPLICATE = 'D'
    NON_EXISTENT = 'N'
    SPLIT = 'S'
    MERGE = 'M'


@dataclass(frozen=True, slots=True)
class ISO6393Language:
    """
    Store a language identifier, its classification, and ISO cross-references.
    """

    _alpha3: str
    _alpha3b: str | None
    _alpha3t: str | None
    _alpha2: str | None
    _scope: LanguageScope
    _type: LanguageType
    name: str
    _comment: str | None

    @property
    def code(self) -> str:
        """
        Return the ISO 639-3 alpha-3 identifier.
        """
        return self._alpha3

    @property
    def memberships(self) -> tuple[ISO6393MacrolanguageMembership, ...]:
        """
        Return the published membership rows for this macrolanguage.
        """
        return (
            MACROLANGUAGES.get(self.code, ())
            if self._scope is LanguageScope.MACROLANGUAGE
            else ()
        )

    @property
    def members(self) -> tuple[ISO6393Language, ...]:
        """
        Return active member languages in SIL's table order.
        """
        return tuple(
            language
            for membership in self.memberships
            if membership.status is MacrolanguageMemberStatus.ACTIVE
            if (language := LANGUAGES.get(membership._member_alpha3)) is not None
        )


@dataclass(frozen=True, slots=True)
class ISO6393MacrolanguageMembership:
    """
    Link a macrolanguage code to an active or retired member identifier.
    """

    _macrolanguage_alpha3: str
    _member_alpha3: str
    status: MacrolanguageMemberStatus

    @property
    def macrolanguage(self) -> ISO6393Language | None:
        """
        Look up the macrolanguage in the active table.
        """
        return LANGUAGES.get(self._macrolanguage_alpha3)

    @property
    def member(self) -> ISO6393Language | ISO6393Retirement | None:
        """
        Look up the member in the table matching its published status.
        """
        if self.status is MacrolanguageMemberStatus.RETIRED:
            return RETIREMENTS.get(self._member_alpha3)
        return LANGUAGES.get(self._member_alpha3)


@dataclass(frozen=True, slots=True)
class ISO6393Retirement:
    """
    Preserve the published retirement and its replacement guidance.
    """

    _alpha3: str
    name: str
    _reason: RetirementReason
    _change_to: str | None
    _remedy: str | None
    effective: date

    @property
    def code(self) -> str:
        """
        Return the former ISO 639-3 code.
        """
        return self._alpha3

    @property
    def successor_codes(self) -> tuple[str, ...]:
        """
        Return the direct replacement or the codes named in a split remedy.
        """
        if self._change_to:
            return (self._change_to,)
        if self._reason is RetirementReason.SPLIT and self._remedy:
            return tuple(dict.fromkeys(re.findall(r'\[([a-z]{3})\]', self._remedy)))
        return ()

    @property
    def replacements(self) -> tuple[ISO6393Language, ...]:
        """
        Follow replacement chains to all available active languages.
        """
        return _resolve_replacements(self.successor_codes)[0]

    @property
    def replacement(self) -> ISO6393Language | None:
        """
        Return a single active replacement when every branch leads to it.
        """
        replacements, complete = _resolve_replacements(self.successor_codes)
        return replacements[0] if complete and len(replacements) == 1 else None


def _resolve_replacements(
    codes: tuple[str, ...],
) -> tuple[tuple[ISO6393Language, ...], bool]:
    visiting: set[str] = set()
    completed: dict[str, bool] = {}
    active: dict[str, ISO6393Language] = {}

    def visit(code: str) -> bool:
        if code in visiting:
            return False
        if code in completed:
            return completed[code]
        if (language := LANGUAGES.get(code)) is not None:
            active[language.code] = language
            return True
        retirement = RETIREMENTS.get(code)
        if retirement is None or not (successors := retirement.successor_codes):
            return False

        visiting.add(code)
        # Visit every branch so partial results are available even if one fails.
        branches = [visit(successor) for successor in successors]
        visiting.remove(code)
        completed[code] = all(branches)
        return completed[code]

    branches = [visit(code) for code in codes]
    return tuple(active.values()), bool(branches) and all(branches)


def resolve_language(code: str) -> ISO6393Language | None:
    """
    Look up an active language or follow an unambiguous retirement chain.
    """
    if (language := LANGUAGES.get(code)) is not None:
        return language
    retirement = RETIREMENTS.get(code)
    return retirement.replacement if retirement is not None else None


def load_languages(path: Path = DEFAULT_PATH) -> dict[str, ISO6393Language]:
    """
    Read ISO 639-3 records keyed by their alpha-3 identifier.
    """
    return parse_languages(path.read_text(encoding='utf-8-sig'), source=path)


def parse_languages(
    text: str, *, source: Path | str = 'ISO 639-3'
) -> dict[str, ISO6393Language]:
    """
    Parse the publisher's tab-delimited table.
    """
    rows = []
    for line, values in _publisher_rows(
        text, tuple(COLUMN_FIELDS), source, flexible_header=True
    ):
        row = dict(zip(COLUMN_FIELDS.values(), values, strict=True))
        fields = {key: value or None for key, value in row.items()}
        try:
            fields['_scope'] = LanguageScope(row['_scope'])
        except ValueError as error:
            raise ValueError(
                f'{source}: invalid ISO 639-3 scope on line {line}.'
            ) from error
        try:
            fields['_type'] = LanguageType(row['_type'])
        except ValueError as error:
            raise ValueError(
                f'{source}: invalid ISO 639-3 language type on line {line}.'
            ) from error
        rows.append(fields)
    if not rows:
        raise ValueError(f'{source}: no ISO 639-3 language records.')
    return index_language_records(
        rows,
        ISO6393Language,
        '_alpha3',
        source,
        alias_fields=(
            '_alpha3b',
            '_alpha3t',
        ),
    )


def _publisher_rows(
    text: str,
    columns: tuple[str, ...],
    source: Path | str,
    *,
    flexible_header: bool = False,
) -> Iterator[tuple[int, list[str]]]:
    """
    Validate a SIL table and yield rows in the expected column order.
    """
    reader = csv.reader(
        StringIO(text, newline=''), delimiter='\t', strict=not flexible_header
    )
    header = tuple(next(reader, ()))
    positions = None
    if flexible_header:
        header = tuple(name.lower() for name in header)
        if sorted(header) != sorted(columns):
            raise ValueError(f'{source}: invalid ISO 639-3 table header.')
        positions = tuple(header.index(column) for column in columns)
    elif header != columns:
        raise ValueError(f'{source}: invalid ISO 639-3 table header.')
    for row in reader:
        if flexible_header and not row:
            continue
        if len(row) != len(columns):
            raise ValueError(
                f'{source}: invalid ISO 639-3 row on line {reader.line_num}.'
            )
        yield reader.line_num, row if positions is None else [row[i] for i in positions]


def parse_macrolanguages(
    text: str, *, source: Path | str = 'ISO 639-3 macrolanguages'
) -> dict[str, tuple[ISO6393MacrolanguageMembership, ...]]:
    """
    Index SIL's membership rows by macrolanguage code in published order.
    """
    columns = (
        'M_Id',
        'I_Id',
        'I_Status',
    )
    members: dict[str, dict[str, ISO6393MacrolanguageMembership]] = defaultdict(dict)
    for line, (macro, member, status) in _publisher_rows(text, columns, source):
        try:
            if not all(re.fullmatch(r'[a-z]{3}', code) for code in (macro, member)):
                raise ValueError('Invalid macrolanguage or member code.')
            if member in members[macro]:
                raise ValueError(f'Duplicate member {member!r} for {macro!r}.')
            members[macro][member] = ISO6393MacrolanguageMembership(
                macro, member, MacrolanguageMemberStatus(status)
            )
        except ValueError as error:
            raise ValueError(
                f'{source}: invalid membership on line {line}. {error}'
            ) from error
    if not members:
        raise ValueError(f'{source}: no ISO 639-3 macrolanguage memberships.')
    return {code: tuple(group.values()) for code, group in members.items()}


def _load_macrolanguages(
    path: Path = MACROLANGUAGES_PATH,
) -> dict[str, tuple[ISO6393MacrolanguageMembership, ...]]:
    """
    Read macrolanguage memberships from the local SIL snapshot.
    """
    return parse_macrolanguages(path.read_text(encoding='utf-8-sig'), source=path)


def parse_retirements(
    text: str, *, source: Path | str = 'ISO 639-3 retirements'
) -> dict[str, ISO6393Retirement]:
    """
    Index SIL's retirement rows by their former alpha-3 identifier.
    """
    columns = (
        'Id',
        'Ref_Name',
        'Ret_Reason',
        'Change_To',
        'Ret_Remedy',
        'Effective',
    )
    retirements = {}
    for line, (code, name, reason, target, remedy, effective) in _publisher_rows(
        text, columns, source
    ):
        try:
            if not re.fullmatch(r'[a-z]{3}', code) or not name:
                raise ValueError('Missing or invalid retired language code or name.')
            if target and not re.fullmatch(r'[a-z]{3}', target):
                raise ValueError(f'Invalid replacement code {target!r}.')
            if code in retirements:
                raise ValueError(f'Duplicate retired code {code!r}.')
            retirement_reason = RetirementReason(reason)
            needs_target = retirement_reason in (
                RetirementReason.CODE_CHANGE,
                RetirementReason.DUPLICATE,
                RetirementReason.MERGE,
            )
            if bool(target) != needs_target:
                raise ValueError(
                    'Replacement code does not match the retirement reason.'
                )
            retirements[code] = ISO6393Retirement(
                code,
                name,
                retirement_reason,
                target or None,
                remedy or None,
                date.fromisoformat(effective),
            )
        except ValueError as error:
            raise ValueError(
                f'{source}: invalid retirement on line {line}. {error}'
            ) from error
    if not retirements:
        raise ValueError(f'{source}: no ISO 639-3 retirements.')
    return retirements


def _load_retirements(path: Path = RETIREMENTS_PATH) -> dict[str, ISO6393Retirement]:
    """
    Read retired identifiers from the local SIL snapshot.
    """
    return parse_retirements(path.read_text(encoding='utf-8-sig'), source=path)


LANGUAGES = LanguageCollection(
    load_languages,
    alternate_codes=lambda language: (
        language._alpha2,
        language._alpha3b,
        language._alpha3t,
    ),
)
MACROLANGUAGES = LanguageCollection(_load_macrolanguages)
RETIREMENTS = LanguageCollection(_load_retirements)
