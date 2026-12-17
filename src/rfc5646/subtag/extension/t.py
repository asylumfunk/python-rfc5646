"""
Parse and validate the RFC 6497 transformed content extension.
"""

import re
from dataclasses import replace
from functools import cache
from functools import cached_property
from pathlib import Path
from xml.etree import ElementTree

from rfc5646.subtag.extension.common import ExtensionKey
from rfc5646.subtag.extension.common import ExtensionKeyCollection
from rfc5646.subtag.extension.common import ExtensionValue
from rfc5646.subtag.extension.common import ExtensionValueCollection
from rfc5646.subtag.iana import _TAG_PATTERN
from rfc5646.subtag.iana import GRANDFATHERED
from rfc5646.subtag.iana import LanguageTag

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
_SOURCE = re.compile(r'[a-z]{2,3}(?:-[a-z]{3})?|[a-z]{5,8}')
_EMPTY = ExtensionValueCollection({})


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
        value_type = element.get('valueType', 'single')
        if (
            element.get('extension') != 't'
            or not _KEY.fullmatch(code)
            or code in keys
            or value_type not in ('single', 'any')
        ):
            raise ValueError(f'Unsupported CLDR transform key {code!r}.')
        values: dict[str, ExtensionValue] = {}
        for item in element.findall('type'):
            value = item.get('name', '')
            if value == 'PRIVATE_USE' and code == 'x0' and value_type == 'any':
                continue
            if not _VALUE.fullmatch(value) or value in values:
                raise ValueError(f'Invalid CLDR transform value {value!r}.')
            values[value] = ExtensionValue(
                value,
                item.attrib['description'],
                item.get('since'),
                tuple(item.get('alias', '').lower().split()),
                item.get('preferred'),
            )
        if not values and value_type != 'any':
            raise ValueError(f'Missing CLDR transform values for {code!r}.')
        keys[code] = ExtensionKey(
            code,
            element.attrib['description'],
            element.get('since'),
            ExtensionValueCollection(values),
            _EMPTY,
            value_type,
        )
    if root.tag != 'ldmlBCP47' or not keys:
        raise ValueError('Missing CLDR transform keys.')
    return ExtensionKeyCollection(keys)


@cache
def allowed_keys() -> ExtensionKeyCollection:
    """
    Load the bundled CLDR transform registry on first use.
    """
    keys: dict[str, ExtensionKey] = {}
    for filename in SNAPSHOT_NAMES:
        snapshot = read_snapshot((SNAPSHOT_DIRECTORY / filename).read_bytes())
        if keys.keys() & snapshot.keys():
            raise ValueError('Duplicate CLDR transform keys.')
        keys.update(snapshot)
    return ExtensionKeyCollection(keys)


class TransformedLanguageTag(LanguageTag):
    """
    Represent the source language of a transformation.
    """

    @property
    def is_well_formed(self) -> bool:
        """
        Check the source grammar before consulting registered subtags.
        """
        match = _TAG_PATTERN.fullmatch(self._tag.lower())
        if not self._valid_shape or not self._tag.isascii() or match is None:
            return False
        language, extlang, _, _, variants, extensions, private = match.groups('')
        variant_codes = variants.split('-')[1:]
        return (
            not extensions
            and not private
            and len(variant_codes) == len(set(variant_codes))
            and _SOURCE.fullmatch('-'.join(filter(None, (language, extlang))))
            is not None
        )

    @property
    def is_valid(self) -> bool:
        """
        Require registered source subtags and a Unicode-compatible canonical source.
        """
        if (
            not self.is_well_formed
            or self._tag in GRANDFATHERED
            or not super().is_valid
        ):
            return False
        canonical = str(LanguageTag(self._tag))
        match = _TAG_PATTERN.fullmatch(canonical.lower())
        return (
            match is not None
            and not match.group(2)
            and TransformedLanguageTag(canonical).is_well_formed
        )


class TransformedExtension:
    """
    Parse a standalone RFC 6497 extension, including its singleton.
    """

    def __init__(self, extension: str, *, canonicalize: bool = True) -> None:
        """
        Accept a complete t extension.
        """
        self._extension = extension
        self.canonicalize = canonicalize

    @cached_property
    def _parsed(self) -> tuple[TransformedLanguageTag | None, dict[str, str]] | None:
        parts = self._extension.lower().split('-')
        if not self._extension.isascii() or parts[0] != 't' or len(parts) == 1:
            return None
        boundaries = [
            index for index, part in enumerate(parts[1:], 1) if _KEY.fullmatch(part)
        ]
        boundaries.append(len(parts))
        source = None
        if boundaries[0] > 1:
            source = TransformedLanguageTag(
                '-'.join(parts[1 : boundaries[0]]), canonicalize=self.canonicalize
            )
            if not source.is_well_formed:
                return None
        fields: dict[str, str] = {}
        for start, end in zip(boundaries, boundaries[1:]):
            key = parts[start]
            value = '-'.join(parts[start + 1 : end])
            if key in fields or not _VALUE.fullmatch(value):
                return None
            fields[key] = value
        return source, fields

    @property
    def is_well_formed(self) -> bool:
        """
        Check the RFC 6497 syntax.
        """
        return self._parsed is not None

    @property
    def source(self) -> TransformedLanguageTag | None:
        """
        Return the parsed source language, when present.
        """
        return self._parsed[0] if self._parsed else None

    @cached_property
    def fields(self) -> ExtensionKeyCollection:
        """
        Return parsed fields with their allowed and selected values.
        """
        fields: dict[str, ExtensionKey] = {}
        if self._parsed:
            for code, value in self._parsed[1].items():
                key = allowed_keys().get(
                    code, ExtensionKey(code, '', None, _EMPTY, _EMPTY)
                )
                selected = key._allowed.get(value)
                if selected is None:
                    selected = next(
                        (
                            item
                            for item in key._allowed.values()
                            if value in item._alias
                        ),
                        ExtensionValue(value),
                    )
                preferred = selected.preferred or selected.code
                fields[code] = replace(
                    key,
                    _values=ExtensionValueCollection(
                        {
                            value: replace(selected, code=value, preferred=preferred),
                        }
                    ),
                )
        return ExtensionKeyCollection(fields)

    @property
    def is_valid(self) -> bool:
        """
        Check the source and field registrations in the bundled snapshots.
        """
        return (
            self.is_well_formed
            and (self.source is None or self.source.is_valid)
            and all(
                key.value_type == 'any'
                or any(
                    value.code in key._allowed
                    or any(value.code in item._alias for item in key._allowed.values())
                    for value in key._values.values()
                )
                for key in self.fields.values()
            )
        )

    def __str__(self) -> str:
        """
        Render the extension, sorting fields when canonicalizing.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid transformed extension: {self._extension!r}.')
        if not self.canonicalize:
            return self._extension.lower()
        parts = [
            't',
        ]
        if self.source is not None:
            parts.append(str(self.source).lower())
        for code in sorted(self.fields):
            value = next(iter(self.fields[code]._values.values()))
            parts.extend((code, value.preferred or value.code))
        return '-'.join(parts)
