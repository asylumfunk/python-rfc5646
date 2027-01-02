"""
Parse and validate the RFC 6497 transformed content extension.
"""

import re
from dataclasses import replace
from functools import cache
from functools import cached_property
from pathlib import Path
from xml.etree import ElementTree

from rfc5646.subtag.extension.common import BaseExtension
from rfc5646.subtag.extension.common import ExtensionKey
from rfc5646.subtag.extension.common import ExtensionKeyCollection
from rfc5646.subtag.extension.common import ExtensionValue
from rfc5646.subtag.extension.common import ExtensionValueCollection
from rfc5646.subtag.extension.common import ExtensionValueType
from rfc5646.subtag.extension.common import load_snapshots
from rfc5646.subtag.extension.common import read_value
from rfc5646.subtag.extension.common import select_registered_value
from rfc5646.subtag.iana import LanguageTag
from rfc5646.subtag.variant import are_variant_codes_well_formed

SNAPSHOT_DIRECTORY = Path(__file__).resolve().parents[2] / 'data/cldr/common/bcp47'
SNAPSHOT_NAMES = (
    'transform.xml',
    'transform-destination.xml',
    'transform_hybrid.xml',
    'transform_ime.xml',
    'transform_keyboard.xml',
    'transform_mt.xml',
    'transform_private_use.xml',
)
_KEY = re.compile(r'[a-z][0-9]')
_VALUE = re.compile(r'[a-z0-9]{3,8}(?:-[a-z0-9]{3,8})*')


def read_snapshot(content: bytes) -> ExtensionKeyCollection:
    """
    Load and verify the transform keys in one CLDR snapshot.
    """
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise ValueError('Invalid CLDR transform XML.') from error
    keys: dict[str, ExtensionKey] = {}
    for element in root.findall('./keyword/key'):
        code = element.get('name', '')
        value_type = element.get('valueType', ExtensionValueType.SINGLE)
        if (
            element.get('extension') != TransformedExtension.SINGLETON
            or not _KEY.fullmatch(code)
            or code in keys
            or value_type not in (ExtensionValueType.SINGLE, ExtensionValueType.ANY)
        ):
            raise ValueError(f'Unsupported CLDR transform key {code!r}.')
        values: dict[str, ExtensionValue] = {}
        for item in element.findall('type'):
            value = item.get('name', '')
            if (
                not _VALUE.fullmatch(value)
                and not (
                    value == 'PRIVATE_USE'
                    and code == 'x0'
                    and value_type == ExtensionValueType.ANY
                )
            ) or value in values:
                raise ValueError(f'Invalid CLDR transform value {value!r}.')
            values[value] = read_value(item)
        if not values and value_type != ExtensionValueType.ANY:
            raise ValueError(f'Missing CLDR transform values for {code!r}.')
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
        raise ValueError('Missing CLDR transform keys.')
    return ExtensionKeyCollection(keys)


@cache
def allowed_keys() -> ExtensionKeyCollection:
    """
    Load the bundled CLDR transform registry on first use.
    """
    return load_snapshots(SNAPSHOT_DIRECTORY, SNAPSHOT_NAMES, read_snapshot)


class TransformedLanguageTag(LanguageTag):
    """
    Represent the source language of a transformation.

    Grandfathered tags cannot serve as sources, even when they have a
    valid preferred value. Redundant registrations must satisfy the
    source grammar and ordinary component checks.

    Examples:
        >>> from rfc5646.subtag.extension.t import TransformedLanguageTag
        >>> TransformedLanguageTag('art-lojban').is_valid
        False
        >>> TransformedLanguageTag('bs-Latn').is_valid
        True
    """

    @property
    def is_well_formed(self) -> bool:
        """
        Check the source grammar before consulting registered subtags.
        """
        parts = self._parts
        if not self._valid_shape or not self._tag.isascii() or parts is None:
            return False
        # The tag parser has already checked both codes' spelling and lengths.
        primary_length = len(parts.language)
        return (
            primary_length != 4
            and parts.has_valid_extlang_position
            and not parts.extensions
            and not parts.private_use
            and are_variant_codes_well_formed(parts.variants.split('-')[1:])
        )

    @property
    def is_valid(self) -> bool:
        """
        Require registered source subtags and a Unicode-compatible canonical source.

        Returns:
            True if the original and canonical forms meet the source requirements.
                Return False if canonicalization fails, for example when promoting
                `zh-cmn` to `cmn` removes the required `zh` in `zh-cmn-Latn-pinyin`.
        """
        if not self.is_well_formed or self.is_grandfathered or not super().is_valid:
            return False
        # Promotion can invalidate a variant prefix on an otherwise valid source.
        try:
            canonical_code = self._render_validated(canonicalize=True)
        except ValueError:
            return False
        canonical = TransformedLanguageTag(canonical_code)
        return (
            canonical._parts is not None
            and not canonical._parts.extlang
            and canonical.is_well_formed
        )


class TransformedExtension(BaseExtension):
    """
    Parse a standalone RFC 6497 extension, including its singleton.
    """

    SINGLETON = 't'

    @property
    def _allowed_keys(self) -> ExtensionKeyCollection:
        return allowed_keys()

    @cached_property
    def _parsed(self) -> tuple[TransformedLanguageTag | None, dict[str, str]] | None:
        if self._extension is None:
            return None, {}
        parts = self._extension.lower().split('-')
        if (
            not self._extension.isascii()
            or parts[0] != self.SINGLETON
            or len(parts) == 1
        ):
            return None
        boundaries = [
            index for index, part in enumerate(parts[1:], 1) if _KEY.fullmatch(part)
        ]
        boundaries.append(len(parts))
        source = None
        if boundaries[0] > 1:
            source = TransformedLanguageTag('-'.join(parts[1 : boundaries[0]]))
            if not source.is_well_formed:
                return None
        fields = self._parse_fields(parts[boundaries[0] :], _KEY, allow_empty=False)
        if fields is not None:
            return (source, fields)
        return None

    @property
    def source(self) -> TransformedLanguageTag | None:
        """
        Return the parsed source language, when present.
        """
        if self._parsed:
            return self._parsed[0]
        return None

    @staticmethod
    def _select_values(
        key: ExtensionKey, value: str
    ) -> tuple[ExtensionValue, ...] | None:
        selected = select_registered_value(key, value)
        if selected is None and key.value_type == ExtensionValueType.ANY:
            marker = key._allowed.get('PRIVATE_USE')
            if marker:
                selected = replace(marker, code=value)
            else:
                selected = ExtensionValue(value)
        if selected is not None:
            return (selected,)
        return None

    @property
    def is_valid(self) -> bool:
        """
        Check source language and registered fields.
        """
        return super().is_valid and (self.source is None or self.source.is_valid)

    def _render(self, *, canonicalize: bool) -> str:
        """
        Render the extension independently of its default preference.

        Args:
            canonicalize: Canonicalize the source language and sort fields.

        Returns:
            The lowercase extension, or an empty string if absent.

        Raises:
            ValueError: The extension is invalid.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid transformed extension: {self._extension!r}.')
        if self._extension is None:
            return ''
        if not canonicalize:
            return self._extension.lower()
        parts = [
            self.SINGLETON,
        ]
        if self.source is not None:
            parts.append(self.source._render(canonicalize=canonicalize).lower())
        parts.extend(self._canonical_fields())
        return '-'.join(parts)
