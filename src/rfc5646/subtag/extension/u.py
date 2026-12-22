"""
Parse and validate Unicode locale extensions.
"""

import re
from dataclasses import replace
from functools import cache
from functools import cached_property
from pathlib import Path
from xml.etree import ElementTree

from rfc5646.geography.iso3166_2 import SUBDIVISIONS
from rfc5646.script.iso15924 import SCRIPTS
from rfc5646.subtag.extension.common import ExtensionKey
from rfc5646.subtag.extension.common import ExtensionKeyCollection
from rfc5646.subtag.extension.common import ExtensionValue
from rfc5646.subtag.extension.common import ExtensionValueCollection
from rfc5646.subtag.extension.common import select_registered_value
from rfc5646.subtag.iana import REGIONS

SNAPSHOT_DIRECTORY = Path(__file__).resolve().parents[2] / 'data/cldr/common/bcp47'
SNAPSHOT_NAMES = (
    'calendar.xml',
    'collation.xml',
    'currency.xml',
    'measure.xml',
    'number.xml',
    'segmentation.xml',
    'timezone.xml',
    'variant.xml',
)
_KEY = re.compile(r'[a-z0-9][a-z]')
_VALUE = re.compile(r'[a-z0-9]{3,8}(?:-[a-z0-9]{3,8})*')
_EMPTY = ExtensionValueCollection({})
_VARIABLE_TYPES = {
    'rg': 'RG_KEY_VALUE',
    'sd': 'SUBDIVISION_CODE',
    'kr': 'REORDER_CODE',
    'dx': 'SCRIPT_CODE',
    'vt': 'CODEPOINTS',
}


def read_snapshot(content: bytes) -> ExtensionKeyCollection:
    """
    Load and verify locale keys in a CLDR snapshot.
    """
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise ValueError('Invalid CLDR locale XML.') from error
    keys: dict[str, ExtensionKey] = {}
    for element in root.findall('./keyword/key'):
        code = element.get('name', '')
        value_type = element.get('valueType', 'single')
        if (
            element.get('extension', 'u') != 'u'
            or not _KEY.fullmatch(code)
            or code in keys
            or value_type not in ('single', 'multiple', 'incremental', 'any')
        ):
            raise ValueError(f'Invalid CLDR locale key {code!r}.')
        values: dict[str, ExtensionValue] = {}
        for item in element.findall('type'):
            value = item.get('name', '')
            if value in values or not (
                _VALUE.fullmatch(value) or value == _VARIABLE_TYPES.get(code)
            ):
                raise ValueError(f'Invalid CLDR locale value {value!r}.')
            values[value] = ExtensionValue(
                value,
                item.attrib['description'],
                item.get('since'),
                tuple(item.get('alias', '').lower().split()),
                item.get('preferred'),
            )
        if not values:
            raise ValueError(f'Missing CLDR locale values for {code!r}.')
        keys[code] = ExtensionKey(
            code,
            element.attrib['description'],
            element.get('since'),
            ExtensionValueCollection(values),
            _EMPTY,
            value_type,
        )
    if root.tag != 'ldmlBCP47' or not keys:
        raise ValueError('Missing CLDR locale keys.')
    return ExtensionKeyCollection(keys)


@cache
def allowed_keys() -> ExtensionKeyCollection:
    """
    Load the bundled locale registry on first use.
    """
    keys: dict[str, ExtensionKey] = {}
    for filename in SNAPSHOT_NAMES:
        snapshot = read_snapshot((SNAPSHOT_DIRECTORY / filename).read_bytes())
        if keys.keys() & snapshot.keys():
            raise ValueError('Duplicate CLDR locale keys.')
        keys.update(snapshot)
    return ExtensionKeyCollection(keys)


def _subdivision(value: str) -> bool:
    match = re.fullmatch(r'([a-z]{2}|[0-9]{3})([a-z0-9]{1,4})', value)
    return bool(match and '-'.join(match.groups()).upper() in SUBDIVISIONS)


def _special_value(key: str, value: str) -> bool:
    if key == 'rg':
        return bool(
            re.fullmatch(r'(?:[a-z]{2}|[0-9]{3})zzzz', value) and value[:-4] in REGIONS
        ) or _subdivision(value)
    if key == 'sd':
        return _subdivision(value)
    if key == 'kr':
        if value == 'others':
            return True
        if value in ('zyyy', 'zinh'):
            return False
    if key in ('kr', 'dx'):
        return bool(re.fullmatch(r'[a-z]{4}', value) and value.title() in SCRIPTS)
    if key == 'vt':
        return bool(
            re.fullmatch(r'[0-9a-f]{4,6}', value) and int(value, 16) <= 0x10FFFF
        )
    return False


def _select_value(key: ExtensionKey, value: str) -> ExtensionValue | None:
    selected = select_registered_value(key, value)
    if selected is not None:
        return selected
    marker = _VARIABLE_TYPES.get(key.code)
    if (
        marker is not None
        and marker in key._allowed
        and _special_value(key.code, value)
    ) or key.value_type == 'any':
        return ExtensionValue(value)
    return None


def _select_values(key: ExtensionKey, value: str) -> tuple[ExtensionValue, ...] | None:
    whole = _select_value(key, value)
    if whole is not None:
        preferred_parts = (whole.preferred or whole.code).split('-')
        if key.value_type == 'incremental' and any(
            _select_value(key, '-'.join(preferred_parts[:index])) is None
            for index in range(1, len(preferred_parts))
        ):
            return None
        return (whole,)
    if key.value_type != 'multiple':
        return None
    selected: list[ExtensionValue] = []
    for part in value.split('-'):
        item = _select_value(key, part)
        if item is None:
            return None
        selected.append(item)
    # Zzzz and others identify the same reordering block.
    canonical_codes = {
        'others'
        if key.code == 'kr' and item.code == 'zzzz'
        else item.preferred or item.code
        for item in selected
    }
    if key.code != 'vt' and len(canonical_codes) != len(selected):
        return None
    return tuple(selected)


class LocaleExtension:
    """
    Represent a Unicode locale extension including its singleton.
    """

    def __init__(self, extension: str, *, canonicalize: bool = True) -> None:
        """
        Accept a complete u extension.
        """
        self._extension = extension
        self.canonicalize = canonicalize

    @cached_property
    def _parsed(self) -> tuple[tuple[str, ...], dict[str, str]] | None:
        parts = self._extension.lower().split('-')
        if not self._extension.isascii() or parts[0] != 'u' or len(parts) == 1:
            return None
        attributes: list[str] = []
        fields: dict[str, str] = {}
        current = None
        for part in parts[1:]:
            if _KEY.fullmatch(part):
                if part in fields:
                    return None
                current = part
                fields[current] = ''
            elif re.fullmatch(r'[a-z0-9]{3,8}', part):
                if current is None:
                    if part in attributes:
                        return None
                    attributes.append(part)
                else:
                    fields[current] = '-'.join(filter(None, (fields[current], part)))
            else:
                return None
        return tuple(attributes), fields

    @property
    def is_well_formed(self) -> bool:
        """
        Check Unicode locale extension syntax.
        """
        return self._parsed is not None

    @property
    def attributes(self) -> tuple[str, ...]:
        """
        Return locale attributes in input order.
        """
        return self._parsed[0] if self._parsed else ()

    @cached_property
    def _selected(self) -> dict[str, tuple[ExtensionValue, ...] | None]:
        fields: dict[str, tuple[ExtensionValue, ...] | None] = {}
        if self._parsed is None:
            return fields
        for code, value in self._parsed[1].items():
            key = allowed_keys().get(code)
            fields[code] = _select_values(key, value or 'true') if key else None
        return fields

    @cached_property
    def fields(self) -> ExtensionKeyCollection:
        """
        Return parsed keys and selected values.
        """
        fields: dict[str, ExtensionKey] = {}
        for code, values in self._selected.items():
            key = allowed_keys().get(code, ExtensionKey(code, '', None, _EMPTY, _EMPTY))
            fields[code] = replace(
                key,
                _values=ExtensionValueCollection(
                    {item.code: item for item in values or ()}
                ),
                selected_values=values or (),
            )
        return ExtensionKeyCollection(fields)

    @property
    def is_valid(self) -> bool:
        """
        Check registered keywords and permitted values.
        """
        return self.is_well_formed and all(
            values is not None for values in self._selected.values()
        )

    def __str__(self) -> str:
        """
        Render the extension in canonical or original order.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid locale extension: {self._extension!r}.')
        if not self.canonicalize:
            return self._extension.lower()
        parts = ['u', *sorted(self.attributes)]
        for code, values in sorted(self._selected.items()):
            parts.append(code)
            for value in values or ():
                preferred = value.preferred or value.code
                if preferred != 'true':
                    parts.append(preferred)
        return '-'.join(parts)
