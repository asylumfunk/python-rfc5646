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
from rfc5646.subtag.extension.common import BaseExtension
from rfc5646.subtag.extension.common import ExtensionKey
from rfc5646.subtag.extension.common import ExtensionKeyCollection
from rfc5646.subtag.extension.common import ExtensionValue
from rfc5646.subtag.extension.common import ExtensionValueCollection
from rfc5646.subtag.extension.common import ExtensionValueType
from rfc5646.subtag.extension.common import load_snapshots
from rfc5646.subtag.extension.common import read_value
from rfc5646.subtag.extension.common import select_registered_value
from rfc5646.subtag.region import REGION_SYNTAX
from rfc5646.subtag.region import REGIONS
from rfc5646.subtag.script import SCRIPT_SYNTAX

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
_SUBDIVISION = re.compile(rf'({REGION_SYNTAX})([a-z0-9]{{1,4}})')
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
        value_type = element.get('valueType', ExtensionValueType.SINGLE)
        if (
            element.get('extension', LocaleExtension.SINGLETON)
            != LocaleExtension.SINGLETON
            or not _KEY.fullmatch(code)
            or code in keys
            or value_type not in tuple(ExtensionValueType)
        ):
            raise ValueError(f'Invalid CLDR locale key {code!r}.')
        values: dict[str, ExtensionValue] = {}
        for item in element.findall('type'):
            value = item.get('name', '')
            if value in values or not (
                _VALUE.fullmatch(value) or value == _VARIABLE_TYPES.get(code)
            ):
                raise ValueError(f'Invalid CLDR locale value {value!r}.')
            values[value] = read_value(item)
        if not values:
            raise ValueError(f'Missing CLDR locale values for {code!r}.')
        keys[code] = ExtensionKey(
            code,
            element.attrib['description'],
            element.get('since'),
            ExtensionValueCollection(values),
            ExtensionValueType(value_type),
            tuple(element.get('alias', '').lower().split()),
            element.get('deprecated') == 'true',
            element.get('preferred'),
        )
    if root.tag != 'ldmlBCP47' or not keys:
        raise ValueError('Missing CLDR locale keys.')
    return ExtensionKeyCollection(keys)


@cache
def allowed_keys() -> ExtensionKeyCollection:
    """
    Load the bundled locale registry on first use.
    """
    return load_snapshots(SNAPSHOT_DIRECTORY, SNAPSHOT_NAMES, read_snapshot)


def _subdivision(value: str) -> bool:
    match = _SUBDIVISION.fullmatch(value)
    return bool(match and '-'.join(match.groups()).upper() in SUBDIVISIONS)


def _special_value(key: str, value: str) -> bool:
    if key == 'rg':
        return bool(
            re.fullmatch(rf'{REGION_SYNTAX}zzzz', value) and value[:-4] in REGIONS
        ) or _subdivision(value)
    if key == 'sd':
        return _subdivision(value)
    if key == 'kr':
        if value == 'others':
            return True
        if value in ('zyyy', 'zinh'):
            return False
    if key in ('kr', 'dx'):
        return bool(re.fullmatch(SCRIPT_SYNTAX, value) and value in SCRIPTS)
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
    ):
        reference = None
        if key.code in ('rg', 'sd'):
            if key.code == 'rg' and value.endswith('zzzz'):
                reference = REGIONS.get(value[:-4])
            if reference is None:
                match = _SUBDIVISION.fullmatch(value)
                if match:
                    reference = SUBDIVISIONS.get('-'.join(match.groups()).upper())
        elif key.code in ('kr', 'dx'):
            reference = SCRIPTS.get(value)
        return replace(key._allowed[marker], code=value, reference=reference)
    if key.value_type == ExtensionValueType.ANY:
        return ExtensionValue(value)
    return None


def _select_values(key: ExtensionKey, value: str) -> tuple[ExtensionValue, ...] | None:
    whole = _select_value(key, value)
    if whole is not None:
        preferred_parts = whole.code_canonical.split('-')
        if key.value_type == ExtensionValueType.INCREMENTAL and any(
            _select_value(key, '-'.join(preferred_parts[:index])) is None
            for index in range(1, len(preferred_parts))
        ):
            return None
        return (whole,)
    if key.value_type != ExtensionValueType.MULTIPLE:
        return None
    selected: list[ExtensionValue] = []
    for part in value.split('-'):
        item = _select_value(key, part)
        if item is None:
            return None
        selected.append(item)
    # Zzzz and others identify the same reordering block.
    canonical_codes = {
        'others' if key.code == 'kr' and item.code == 'zzzz' else item.code_canonical
        for item in selected
    }
    if key.code != 'vt' and len(canonical_codes) != len(selected):
        return None
    return tuple(selected)


class LocaleExtension(BaseExtension):
    """
    Represent a Unicode locale extension including its singleton.
    """

    SINGLETON = 'u'

    @property
    def _allowed_keys(self) -> ExtensionKeyCollection:
        return allowed_keys()

    @cached_property
    def _parsed(self) -> tuple[tuple[str, ...], dict[str, str]] | None:
        if self._extension is None:
            return (), {}
        parts = self._extension.lower().split('-')
        if (
            not self._extension.isascii()
            or parts[0] != self.SINGLETON
            or len(parts) == 1
        ):
            return None
        boundary = next(
            (index for index, part in enumerate(parts[1:], 1) if _KEY.fullmatch(part)),
            len(parts),
        )
        attributes = tuple(parts[1:boundary])
        if len(set(attributes)) != len(attributes) or any(
            not re.fullmatch(r'[a-z0-9]{3,8}', part) for part in attributes
        ):
            return None
        fields = self._parse_fields(parts[boundary:], _KEY, allow_empty=True)
        if fields is not None:
            return (attributes, fields)
        return None

    @property
    def attributes(self) -> tuple[str, ...]:
        """
        Return locale attributes in input order.
        """
        if self._parsed:
            return self._parsed[0]
        return ()

    @staticmethod
    def _select_values(
        key: ExtensionKey, value: str
    ) -> tuple[ExtensionValue, ...] | None:
        return _select_values(key, value or 'true')

    def _render(self, *, canonicalize: bool) -> str:
        """
        Render the extension independently of its default preference.

        Args:
            canonicalize: Sort attributes and fields and omit implicit true values.

        Returns:
            The lowercase extension, or an empty string if absent.

        Raises:
            ValueError: The extension is invalid.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid locale extension: {self._extension!r}.')
        if self._extension is None:
            return ''
        if not canonicalize:
            return self._extension.lower()
        parts = [self.SINGLETON, *sorted(self.attributes)]
        parts.extend(self._canonical_fields(omit_true=True))
        return '-'.join(parts)
