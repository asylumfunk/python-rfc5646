"""
Parse and render ordinary language tags independently of whole-tag registrations.

The [langtag production](https://www.rfc-editor.org/rfc/rfc5646#section-2.1)
defines syntax. Component validation separately checks registrations, prefixes,
uniqueness and extension contents. Callers handle private-use-only tags and
grandfathered registrations outside this module.

Attributes:
    _TAG_PATTERN: Ordinary tag captures in grammar order.
    _EXTENSION_BLOCK: Extension singleton and hyphen-prefixed payload.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from types import MappingProxyType
from typing import TYPE_CHECKING

from rfc5646.subtag import language as language_subtags
from rfc5646.subtag.extlang import EXTLANG_SYNTAX
from rfc5646.subtag.extlang import ExtlangSubtag
from rfc5646.subtag.language import LANGUAGE_SYNTAX
from rfc5646.subtag.language import LanguageSubtag
from rfc5646.subtag.private_use import PRIVATE_USE_SYNTAX
from rfc5646.subtag.region import REGION_SYNTAX
from rfc5646.subtag.region import RegionSubtag
from rfc5646.subtag.script import SCRIPT_SYNTAX
from rfc5646.subtag.script import ScriptSubtag
from rfc5646.subtag.variant import VARIANT_SYNTAX
from rfc5646.subtag.variant import VariantCollection

if TYPE_CHECKING:
    from rfc5646.subtag.extension.t import TransformedExtension
    from rfc5646.subtag.extension.u import LocaleExtension

_TAG_PATTERN = re.compile(
    rf'({LANGUAGE_SYNTAX})'
    rf'(?:-({EXTLANG_SYNTAX}(?:-{EXTLANG_SYNTAX}){{0,2}}))?'
    rf'(?:-({SCRIPT_SYNTAX}))?'
    rf'(?:-({REGION_SYNTAX}))?'
    rf'((?:-{VARIANT_SYNTAX})*)'
    r'((?:-[0-9a-wy-z](?:-[a-z0-9]{2,8})+)*)'
    rf'(-{PRIVATE_USE_SYNTAX})?',
)
_EXTENSION_BLOCK = re.compile(r'-([0-9a-wy-z])((?:-[a-z0-9]{2,8})+)')


@dataclass(frozen=True)
class TagParts:
    """
    Preserve the original spelling of each regular tag capture in grammar order.

    Absent fields are empty strings. The three sequences include their leading
    hyphens so explicit component boundaries can be compared directly.

    Attributes:
        language: Original primary language.
        extlang: Extended language sequence, without the initial hyphen.
        has_valid_extlang_position: Whether the primary length permits the sequence.
        extlang_subtag: Resolved record or candidate for a single extended language.
        script: Script code, if supplied.
        region: Region code, if supplied.
        variants: Variant sequence in input order.
        extensions: Extension sequence including every singleton.
        private_use: Private-use suffix including the introducing singleton.
        variant_collection: Variants with their original prefix.
        extension_blocks: Lowercase singleton and payload pairs in input order.
        extension_collection: Registered extensions indexed by singleton.
        is_valid: Whether all components pass ordinary validation.
    """

    language: str
    extlang: str
    script: str
    region: str
    variants: str
    extensions: str
    private_use: str

    @property
    def has_valid_extlang_position(self) -> bool:
        """
        Allow extended languages only after two or three primary letters.
        """
        return not self.extlang or len(self.language) <= 3

    @cached_property
    def extlang_subtag(self) -> ExtlangSubtag | None:
        """
        Share a single lookup across inspection, validation and rendering.

        Returns:
            The original record or candidate, or `None` for an absent sequence
                or multiple reserved positions.
        """
        if not self.extlang or '-' in self.extlang:
            return None
        return ExtlangSubtag._from_code(self.extlang)

    @cached_property
    def variant_collection(self) -> VariantCollection:
        """
        Preserve the original core prefix for variant validation.
        """
        core = (
            self.language,
            self.extlang,
            self.script,
            self.region,
        )
        prefix = tuple(filter(None, core))
        return VariantCollection(tuple(self.variants.split('-')[1:]), prefix)

    @cached_property
    def extension_blocks(self) -> list[tuple[str, str]]:
        """
        Preserve duplicate singletons for validation before indexing by key.
        """
        return _EXTENSION_BLOCK.findall(self.extensions.lower())

    @cached_property
    def extension_collection(self) -> ExtensionCollection:
        """
        Build registered extension objects only when needed.
        """
        return ExtensionCollection(self.extension_blocks)

    @property
    def is_valid(self) -> bool:
        """
        Check the parsed components without a whole-tag registration shortcut.

        The grammar reserves space for two additional extended languages.
        Only one can be registered for the primary language. Private-use
        suffixes need no registry checks after parsing.

        Returns:
            True if all original components are valid in their supplied roles.
        """
        if not self.has_valid_extlang_position:
            return False
        if not LanguageSubtag(self.language).is_valid:
            return False
        if self.extlang:
            entry = self.extlang_subtag
            if entry is None or not entry._matches_registered_prefix(self.language):
                return False
        if self.script and not ScriptSubtag._from_code(self.script).is_valid:
            return False
        if self.region and not RegionSubtag._from_code(self.region).is_valid:
            return False
        if self.variants and not self.variant_collection.is_valid:
            return False
        if not self.extensions:
            return True
        # The index omits unknown singletons and collapses duplicate keys.
        extensions = self.extension_collection
        return len(self.extension_blocks) == len(extensions) and all(
            extension.is_valid for extension in extensions.values()
        )

    def render_conventional(self) -> str:
        """
        Apply conventional casing to a validated tag without replacing subtags.

        Returns:
            The original components in input order, including all suffixes.
        """
        core = (
            self.language.lower(),
            self.extlang.lower(),
            self.script.title(),
            self.region.upper(),
        )
        suffix = self.variants + self.extensions + self.private_use
        return '-'.join(filter(None, core)) + suffix.lower()

    def render_canonical(self) -> str:
        """
        Canonicalize valid ordinary components after whole-tag replacement.

        Returns:
            The canonical tag, omitting a suppressed script only when the
                remaining components still form a valid tag.

        Raises:
            ValueError: A replacement is circular or produces an invalid tag.
        """
        if self.extlang_subtag is not None:
            language = self.extlang_subtag._promote_language()
        else:
            language = LanguageSubtag(self.language).canonical_code
        script = ''
        if self.script:
            script = str(ScriptSubtag._from_code(self.script))
        region = ''
        if self.region:
            region = str(RegionSubtag._from_code(self.region))
        variants = str(self.variant_collection)
        extensions = ''.join(
            '-' + self.extension_collection[key]._render(canonicalize=True)
            for key, _ in sorted(self.extension_blocks)
        )
        suffix = extensions + self.private_use.lower()
        trailing = (
            region,
            variants,
        )
        if script:
            entry = language_subtags.LANGUAGES.get(language)
            if entry is not None and entry.suppresses_script(script):
                # A variant prefix can require the language's default script.
                without_script = '-'.join(filter(None, (language, *trailing))) + suffix
                parts = parse_langtag(without_script)
                if parts is not None and parts.is_valid:
                    return without_script
        core = (
            language,
            script,
            *trailing,
        )
        result = '-'.join(filter(None, core)) + suffix
        parts = parse_langtag(result)
        if parts is None or not parts.is_valid:
            raise ValueError(f"Invalid canonical language tag: '{result}'.")
        return result


def extract_tag_parts(code: str) -> TagParts | None:
    """
    Locate ordinary tag components without loading any registry data.

    Args:
        code: Original spelling, including invalid inputs used for inspection.
            Callers must check ASCII before accepting the result as well formed.

    Returns:
        Original fields or `None` when the ordinary grammar does not match.
    """
    match = _TAG_PATTERN.fullmatch(code.lower())
    if match is None:
        return None
    # Keep original spans so Unicode lookalikes remain visible to callers.
    return TagParts(
        *(code[start:end] if start >= 0 else '' for start, end in match.regs[1:])
    )


def parse_langtag(code: str) -> TagParts | None:
    """
    Match a complete ASCII identifier against the ordinary tag grammar.

    Args:
        code: Original spelling of a candidate language tag.

    Returns:
        Parsed fields or `None` for invalid syntax. Only primary languages
            of two or three letters can introduce extended languages.
    """
    if not code.isascii():
        return None
    parts = extract_tag_parts(code)
    if parts and not parts.has_valid_extlang_position:
        return None
    return parts


class ExtensionCollection(Mapping[str, 'TransformedExtension | LocaleExtension']):
    """
    Index present extensions and provide cached empty registered extensions.
    """

    __slots__ = ('_present', '_objects')

    def __init__(
        self, blocks: list[tuple[str, str]], *, canonicalize: bool = True
    ) -> None:
        """
        Construct registered extension objects without loading their registries.
        """
        from rfc5646.subtag.extension.t import TransformedExtension
        from rfc5646.subtag.extension.u import LocaleExtension

        payloads = {}
        for key, payload in blocks:
            payloads.setdefault(key, payload)
        self._objects = MappingProxyType(
            {
                extension.SINGLETON: extension(
                    extension.SINGLETON + payloads[extension.SINGLETON]
                    if extension.SINGLETON in payloads
                    else None,
                    canonicalize=canonicalize,
                )
                for extension in (
                    TransformedExtension,
                    LocaleExtension,
                )
            }
        )
        self._present = tuple(key for key in payloads if key in self._objects)

    def __getitem__(self, key: str) -> TransformedExtension | LocaleExtension:
        """
        Return a registered extension by ASCII singleton, ignoring case.
        """
        if not isinstance(key, str) or not key.isascii():
            raise KeyError(key)
        return self._objects[key.lower()]

    def __iter__(self) -> Iterator[str]:
        """
        Iterate over present registered singletons in input order.
        """
        return iter(self._present)

    def __len__(self) -> int:
        """
        Count distinct registered singletons present in the input.
        """
        return len(self._present)

    def __contains__(self, key: object) -> bool:
        """
        Check whether a registered singleton occurs in the input.
        """
        return isinstance(key, str) and key.isascii() and key.lower() in self._present

    def __getattr__(self, key: str) -> TransformedExtension | LocaleExtension:
        """
        Provide attribute access to registered extension objects.
        """
        if key in self._objects:
            return self[key]
        raise AttributeError(key)
