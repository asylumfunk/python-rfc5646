"""
Expose typed records from the local IANA Language Subtag Registry.
"""

from __future__ import annotations

import re
from collections import ChainMap
from collections.abc import Iterator
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cached_property
from types import MappingProxyType
from typing import TYPE_CHECKING
from typing import NamedTuple

from rfc5646.language import iso639_1
from rfc5646.language import iso639_2
from rfc5646.language import iso639_3
from rfc5646.language import iso639_5
from rfc5646.subtag import region as region_subtags
from rfc5646.subtag import script as script_subtags
from rfc5646.subtag._registry import BUNDLED_REGISTRY_PATH
from rfc5646.subtag._registry import EntryT as EntryT
from rfc5646.subtag._registry import Registry as Registry
from rfc5646.subtag._registry import RegistryCollection as RegistryCollection
from rfc5646.subtag._registry import RegistryEntry as RegistryEntry
from rfc5646.subtag._registry import RegistryRecord as RegistryRecord
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _preferred_code
from rfc5646.subtag._registry import _Subtag
from rfc5646.subtag._registry import _WholeTag
from rfc5646.subtag._registry import read_registry as read_registry
from rfc5646.subtag._registry import read_registry_snapshot as read_registry_snapshot
from rfc5646.subtag._registry import registry_date as registry_date
from rfc5646.subtag._registry import registry_value as registry_value
from rfc5646.subtag.private_use import PRIVATE_USE_SYNTAX
from rfc5646.subtag.private_use import PrivateUseCollection
from rfc5646.subtag.private_use import build_private_use_suffix
from rfc5646.subtag.region import REGION_SYNTAX
from rfc5646.subtag.script import SCRIPT_SYNTAX
from rfc5646.subtag.variant import VARIANT_SYNTAX
from rfc5646.subtag.variant import VARIANTS as VARIANTS
from rfc5646.subtag.variant import VariantCollection as VariantCollection
from rfc5646.subtag.variant import VariantSubtag as VariantSubtag

if TYPE_CHECKING:
    from rfc5646.subtag.extension.t import TransformedExtension
    from rfc5646.subtag.extension.u import LocaleExtension


@dataclass(frozen=True, slots=True)
class ISO639SupplementalLanguage:
    """
    Store a published ISO 639 assignment absent from the local tables.
    """

    code: str
    name: str
    scope: str


# https://mailarchive.ietf.org/arch/msg/ietf-languages/5omw-R9Mf1vricd2N0DDDXR4K5A/
_ASW = ISO639SupplementalLanguage(
    code='asw', name='Australian Indigenous Sign Languages', scope='collective'
)


class LanguageSubtag(_Subtag):
    """
    Represent a primary language subtag.
    """

    __slots__ = ()
    type = 'language'

    @property
    def language(
        self,
    ) -> (
        iso639_1.ISO6391Language
        | iso639_2.ISO6392Language
        | iso639_3.ISO6393Language
        | iso639_5.ISO6395LanguageGroup
        | iso639_1.ISO6391Retirement
        | iso639_2.ISO6392Retirement
        | iso639_3.ISO6393Retirement
        | ISO639SupplementalLanguage
    ):
        """
        Return the ISO 639 record for the original primary subtag.
        """
        code = self.code.lower()
        if len(code) == 2:
            sources = (iso639_1.LANGUAGES, iso639_1.RETIREMENTS)
        elif len(code) == 3:
            sources = (
                iso639_2.LANGUAGES,
                iso639_3.LANGUAGES,
                iso639_5.LANGUAGES,
                iso639_2.RETIREMENTS,
                iso639_3.RETIREMENTS,
            )
        else:
            sources = ()
        for source in sources:
            record = source.get(code)
            if record is not None and record.code == code:
                return record
        if code == _ASW.code:
            return _ASW
        raise ValueError(f'No ISO 639 language record for {self.code}.')


class ExtlangSubtag(_Subtag):
    """
    Represent an extended language subtag.
    """

    __slots__ = ()
    type = 'extlang'


class GrandfatheredTag(_WholeTag):
    """
    Represent a grandfathered language tag.
    """

    __slots__ = ()
    type = 'grandfathered'


class RedundantTag(_WholeTag):
    """
    Represent a redundant language tag.
    """

    __slots__ = ()
    type = 'redundant'


class IanaSubtagRegistry:
    """
    Expose the seven record collections from the bundled IANA snapshot.
    """

    def __init__(self) -> None:
        """
        Set up lazy collections for the bundled registry.
        """
        self.languages = RegistryCollection(
            _load_bundled_registry, LanguageSubtag, validate=self._validate_language
        )
        self.extlangs = RegistryCollection(_load_bundled_registry, ExtlangSubtag)
        self.scripts = script_subtags.SCRIPTS
        self.regions = region_subtags.REGIONS
        self.variants = VARIANTS
        self.grandfathered = RegistryCollection(
            _load_bundled_registry, GrandfatheredTag
        )
        self.redundant = RegistryCollection(_load_bundled_registry, RedundantTag)

    def _validate_language(self, entry: LanguageSubtag) -> None:
        try:
            entry.language
        except ValueError as error:
            raise ValueError(f'{BUNDLED_REGISTRY_PATH}: {error}') from error


_registry = IanaSubtagRegistry()
LANGUAGES = _registry.languages
EXTLANGS = _registry.extlangs
SCRIPTS = _registry.scripts
REGIONS = _registry.regions
GRANDFATHERED = _registry.grandfathered
REDUNDANT = _registry.redundant


_TAG_PATTERN = re.compile(
    r'([a-z]{2,8})(?:-([a-z]{3}))?'
    rf'(?:-({SCRIPT_SYNTAX}))?'
    rf'(?:-({REGION_SYNTAX}))?'
    rf'((?:-{VARIANT_SYNTAX})*)'
    r'((?:-[0-9a-wy-z](?:-[a-z0-9]{2,8})+)*)'
    rf'(-{PRIVATE_USE_SYNTAX})?',
)
_EXTENSION_BLOCK = re.compile(r'-([0-9a-wy-z])((?:-[a-z0-9]{2,8})+)')


class _TagParts(NamedTuple):
    """
    Preserve the original spelling of each regular tag capture in grammar order.

    Absent fields are empty strings. The three sequences include their leading
    hyphens so explicit component boundaries can be compared directly.
    """

    language: str
    extlang: str
    script: str
    region: str
    variants: str
    extensions: str
    private_use: str


@dataclass(frozen=True, slots=True)
class TagComponents:
    """
    Hold the explicit language used for tag filtering.

    Attributes:
        language: Lowercase language code or `None` when absent.
    """

    language: str | None


class LanguageTag:
    """
    Inspect, validate and render an RFC 5646 language tag.

    Supply a complete string or individual components in their original
    spelling. Inspect [`is_valid`][LanguageTag.is_valid] before rendering
    untrusted input. Rendering leaves the original components available.

    A private-use sequence can follow the core tag and its extensions or
    constitute the entire tag. Validation and rendering of private-use-only
    tags require no registry data. See
    [RFC 5646 §2.2.7](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.7).

    Attributes:
        canonicalize: Whether `str()` canonicalizes the entire tag, including
            extensions, without changing the preferences of nested objects.
        components: Explicit language of a valid tag, if present.
        script: Original script or `None` when absent.
        region: Original region or `None` when absent.
        variants: Read-only mapping of variant codes to records.
        extensions: Extensions indexed by singleton before private use.
        private_use: Ordered private-use subtags after the first `x`, or an
            empty collection when absent.
        is_valid: Whether the input passes syntax and registration checks.

    Examples:
        >>> from rfc5646.subtag.iana import LanguageTag
        >>> tag = LanguageTag('en-Latn-US-x-Lab7')
        >>> tag.is_valid, str(tag), tag.private_use[0].code
        (True, 'en-US-x-lab7', 'Lab7')
        >>> local = LanguageTag(private_use=('Lab7', 'Draft'))
        >>> local.components.language is None
        True
        >>> str(local)
        'x-lab7-draft'
    """

    def __init__(
        self,
        tag: str | None = None,
        *,
        language: str | None = None,
        extlang: str | None = None,
        script: str | None = None,
        region: str | None = None,
        variants: tuple[str, ...] | list[str] | None = None,
        extensions: tuple[tuple[str, str], ...] | list[tuple[str, str]] | None = None,
        private_use: tuple[str, ...] | list[str] | None = None,
        grandfathered: str | None = None,
        canonicalize: bool = True,
    ) -> None:
        """
        Accept a complete tag or its individual components.

        Args:
            tag: Complete tag in any letter case, including the introducing
                `x` if private use is present.
            language: Primary language code, omitted for private-use-only tags.
            extlang: Extended language code following the primary language.
            script: Explicit script code in any letter case.
            region: Explicit region code in any letter case.
            variants: Individual variant codes in tag order.
            extensions: Ordered singleton and payload pairs. Each payload
                contains the hyphen-separated codes after its singleton.
            private_use: Individual codes in order, without the introducing
                singleton. An explicit `x` here is a code. An empty sequence
                or `None` omits private use.
            grandfathered: Complete grandfathered registration supplied alone.
            canonicalize: Whether `str()` applies canonicalization by default.

        Raises:
            TypeError: A complete `tag` is combined with any component argument.
        """
        self.canonicalize = canonicalize
        components = (
            language,
            extlang,
            script,
            region,
            variants,
            extensions,
            private_use,
        )
        self._has_complete_tag_input = tag is not None
        self._script_code = script
        self._region_code = region
        self._variant_codes = None if variants is None else tuple(variants)
        self._variant_prefix = tuple(filter(None, components[:4]))
        self._private_use_codes = tuple(private_use or ())
        if tag is not None:
            if grandfathered is not None or any(
                part is not None for part in components
            ):
                raise TypeError('Supply either a complete tag or tag components.')
            self._tag = tag
            self._valid_shape = True
        elif grandfathered is not None:
            self._tag = grandfathered
            self._valid_shape = (
                all(part is None for part in components)
                and grandfathered.isascii()
                and grandfathered in GRANDFATHERED
            )
        else:
            variant_suffix = ''.join(f'-{value}' for value in variants or ())
            extension_suffix = ''.join(
                f'-{key}-{value}' for key, value in extensions or ()
            )
            private_suffix = build_private_use_suffix(self._private_use_codes)
            fields = tuple(value or '' for value in components[:4])
            self._tag = (
                '-'.join(filter(None, fields))
                + variant_suffix
                + extension_suffix
                + private_suffix
            )
            if not any(fields):
                self._tag = self._tag.removeprefix('-')
                self._valid_shape = (
                    all(part is None for part in components[:4])
                    and not variants
                    and not extensions
                    and bool(self._private_use_codes)
                )
                return
            self._valid_shape = (
                all(value is None or value for value in components[:4])
                and all(value and '-' not in value for value in variants or ())
                and all(
                    len(key) == 1
                    and re.fullmatch(r'[a-z0-9]{2,8}(?:-[a-z0-9]{2,8})*', value.lower())
                    for key, value in extensions or ()
                )
                and self._parts
                == _TagParts(
                    *fields,
                    variant_suffix,
                    extension_suffix,
                    private_suffix,
                )
            )

    @cached_property
    def _parts(self) -> _TagParts | None:
        """
        Parse regular tag boundaries once without consulting the registry.

        Returns:
            Original fields or `None` for private-use-only or unmatched input.
        """
        match = _TAG_PATTERN.fullmatch(self._tag.lower())
        if match is None:
            return None
        # Lowercasing can turn Unicode lookalikes into ASCII. Keep only the spans.
        return _TagParts._make(
            self._tag[start:end] if start >= 0 else '' for start, end in match.regs[1:]
        )

    @cached_property
    def _is_grandfathered(self) -> bool:
        """
        Check for a whole registration without loading IANA for private use.
        """
        return (
            not self._is_private_use_only
            and self._tag.isascii()
            and self._tag in GRANDFATHERED
        )

    @property
    def _core_parts(self) -> _TagParts | None:
        """
        Exclude whole grandfathered tags from core component extraction.
        """
        if self._is_private_use_only or self._is_grandfathered:
            return None
        return self._parts

    @property
    def script(self) -> script_subtags.ScriptSubtag | None:
        """
        Return the original [`ScriptSubtag`][rfc5646.subtag.script.ScriptSubtag].

        This read-only property caches the script from a complete tag or the
        explicit `script` argument. It never infers a script from the language,
        an extension or a private-use sequence. Rendering the tag leaves the
        record unchanged, even if a whole-tag replacement or script suppression
        changes the result.

        Returns:
            The shared registry record for a registered code. Unknown codes
                and malformed `script=` arguments retain their spelling in a
                candidate without registry metadata. A complete tag without a
                recognizable script position, including a grandfathered tag,
                returns `None`.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('en-lATN-US')
            >>> tag.script.code, str(tag.script), str(tag)
            ('Latn', 'Latn', 'en-US')
            >>> tag.canonicalize = False
            >>> str(tag)
            'en-Latn-US'
            >>> LanguageTag(language='sr', script='latn').script is tag.script
            True
            >>> LanguageTag('de-Qaaa').script.code
            'Qaaa'
            >>> LanguageTag('de-x-qaaa').script is None
            True
            >>> LanguageTag(language='en', script='Lat1').script.is_well_formed
            False
        """
        return self._script

    @cached_property
    def _script(self) -> script_subtags.ScriptSubtag | None:
        """
        Cache the explicit script or extract it from the original tag.
        """
        code = self._script_code
        if self._has_complete_tag_input:
            parts = self._core_parts
            if not parts or not parts.script:
                return None
            code = parts.script
        if code is None:
            return None
        return script_subtags.ScriptSubtag._from_code(code)

    @property
    def region(self) -> region_subtags.RegionSubtag | None:
        """
        Return the original [`RegionSubtag`][rfc5646.subtag.region.RegionSubtag].

        This read-only property caches the region from the complete tag or
        the explicit `region` argument. A transformed source, Unicode region
        override or private-use sequence cannot supply the tag's region.
        Rendering the tag leaves the cached record unchanged, even when a
        whole-tag replacement introduces or removes a region.

        Returns:
            The shared registry record, or a candidate retaining the supplied
                spelling for unknown codes and malformed `region=` arguments.
                Tags without a region and grandfathered tags return `None`.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('en-BU')
            >>> tag.region.code, str(tag.region), str(tag)
            ('BU', 'MM', 'en-MM')
            >>> original = LanguageTag(language='en', region='bu', canonicalize=False)
            >>> original.region is tag.region
            True
            >>> str(original), str(original.region)
            ('en-BU', 'MM')
            >>> LanguageTag('en-u-rg-uszzzz').region is None
            True
            >>> LanguageTag(language='en', region='USA').region.is_well_formed
            False
        """
        return self._region

    @cached_property
    def _region(self) -> region_subtags.RegionSubtag | None:
        """
        Cache the explicit region or extract it from the original tag.
        """
        code = self._region_code
        if self._has_complete_tag_input:
            parts = self._core_parts
            if not parts or not parts.region:
                return None
            code = parts.region
        if code is None:
            return None
        return region_subtags.RegionSubtag._from_code(code)

    @property
    def variants(self) -> VariantCollection:
        """
        Return the tag's read-only variant collection indexed by lowercase code.

        Grandfathered tags have no separate variants, even when assembled
        from individual components.
        """
        return self._variants

    @cached_property
    def _variants(self) -> VariantCollection:
        """
        Cache variants using the supplied prefix or the original core fields.
        """
        if not self._has_complete_tag_input:
            if self._variant_codes and self._is_grandfathered:
                return VariantCollection((), ())
            return VariantCollection(self._variant_codes or (), self._variant_prefix)
        parts = self._core_parts
        if parts is None:
            return VariantCollection((), ())
        prefix = tuple(filter(None, parts[:4]))
        return VariantCollection(tuple(parts.variants.split('-')[1:]), prefix)

    @cached_property
    def extensions(self) -> ExtensionCollection:
        """
        Return cached extension objects indexed by singleton.
        """
        parts = self._parts
        return ExtensionCollection(
            _EXTENSION_BLOCK.findall(parts.extensions.lower()) if parts else [],
        )

    @cached_property
    def _is_private_use_only(self) -> bool:
        """
        Recognize the initial singleton even when its payload is malformed.
        """
        return self._tag.partition('-')[0].lower() == 'x'

    @property
    def private_use(self) -> PrivateUseCollection:
        """
        Return the original private-use codes in order without the singleton.

        The first `x` ends interpretation of other components. An apparent
        region, variant or extension after it is private use. Accessing the
        sequence does not validate the preceding components or load registries.
        Use [`is_valid`][LanguageTag.is_valid] to check the entire tag.

        Returns:
            A cached, read-only
                [`PrivateUseCollection`][rfc5646.subtag.private_use.PrivateUseCollection]
                preserving spelling, order and duplicates. It is empty when
                private use is absent. Explicit codes retain their boundaries
                even when malformed.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('en-X-US-u-kn-x-US')
            >>> tag.region is None and not tag.extensions
            True
            >>> [code.code for code in tag.private_use]
            ['US', 'u', 'kn', 'x', 'US']
            >>> str(tag.private_use), str(tag)
            ('x-us-u-kn-x-us', 'en-x-us-u-kn-x-us')
            >>> LanguageTag('en-x').is_valid
            False
            >>> malformed = LanguageTag(language='en', private_use=('one-two',))
            >>> malformed.private_use[0].code, malformed.is_valid
            ('one-two', False)
        """
        return self._private_use

    @cached_property
    def _private_use(self) -> PrivateUseCollection:
        """
        Extract private use without interpreting codes from other arguments.
        """
        if not self._has_complete_tag_input:
            return PrivateUseCollection(self._private_use_codes)
        if self._is_private_use_only:
            return PrivateUseCollection._from_sequence(self._tag)
        parts = self._parts
        if parts is None or not parts.private_use:
            return PrivateUseCollection(())
        return PrivateUseCollection._from_sequence(parts.private_use[1:])

    @property
    def is_valid(self) -> bool:
        """
        Check the original tag for RFC 5646 syntax and compatible registrations.

        Returns:
            True for a recognized grandfathered tag, a well-formed private-use-only
                tag or a regular tag whose components pass their checks. An
                introducing `x` always requires at least one private-use code.
        """
        tag = self._tag
        if not self._valid_shape or not tag.isascii():
            return False
        if self._is_private_use_only:
            return bool(self.private_use) and self.private_use.is_valid
        if self._is_grandfathered:
            return True
        parts = self._parts
        if parts is None or (parts.private_use and not self.private_use.is_valid):
            return False
        language = parts.language.lower()
        extlang = parts.extlang.lower()
        if language not in LANGUAGES:
            return False
        script = self.script
        if script is not None and not script.is_valid:
            return False
        region = self.region
        if region is not None and not region.is_valid:
            return False
        if extlang:
            entry = EXTLANGS.get(extlang)
            if entry is None or language not in entry.prefixes:
                return False
        if not self.variants.is_valid:
            return False
        singletons = [
            key for key, _ in _EXTENSION_BLOCK.findall(parts.extensions.lower())
        ]
        return len(singletons) == len(set(singletons)) and all(
            key in self.extensions and self.extensions[key].is_valid
            for key in singletons
        )

    @property
    def components(self) -> TagComponents:
        """
        Return the explicit language of a valid tag.

        Use [`script`][LanguageTag.script], [`region`][LanguageTag.region] and
        [`private_use`][LanguageTag.private_use] for the original subtags.

        Returns:
            [`TagComponents`][TagComponents] with the lowercase language, or
                `None` in its language field for grandfathered and private-use-only
                tags.

        Raises:
            ValueError: The language tag is invalid.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid language tag: {self._tag!r}.')
        parts = self._core_parts
        return TagComponents(parts.language.lower() if parts else None)

    def __str__(self) -> str:
        """
        Render the tag according to its `canonicalize` preference.

        Enable canonicalization to apply preferred values, script suppression
        and extension canonicalization. Disable it to retain the supplied
        subtags in conventional case.

        Returns:
            The complete tag. Both modes lowercase private-use codes without
                applying preferred values, sorting or removing duplicates.

        Raises:
            ValueError: The original or canonical tag is invalid.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('en-t-de-Latn-DE', canonicalize=False)
            >>> str(tag), str(tag.extensions.t.source)
            ('en-t-de-latn-de', 'de-DE')
            >>> tag.canonicalize = True
            >>> str(tag)
            'en-t-de-de'
        """
        return self._render(canonicalize=self.canonicalize)

    def _render(self, *, canonicalize: bool) -> str:
        """
        Render a tag or transformed source without changing its preference.

        Args:
            canonicalize: Whether to canonicalize the complete result.

        Returns:
            The tag in canonical or conventional form.

        Raises:
            ValueError: The original or canonical tag is invalid.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid language tag: {self._tag!r}.')
        if self._is_private_use_only:
            return str(self.private_use)
        tag = self._tag
        if canonicalize:
            tag = _preferred_code(tag, ChainMap(GRANDFATHERED, REDUNDANT))
        if (whole := GRANDFATHERED.get(tag)) is not None:
            return whole.code
        resolved = self if tag == self._tag else LanguageTag(tag)
        if resolved._is_private_use_only:
            return str(resolved)
        parts = resolved._parts
        if parts is None:
            raise ValueError(f'Invalid preferred language tag: {tag!r}.')
        language = parts.language.lower()
        extlang = parts.extlang.lower()
        extensions = parts.extensions.lower()
        script = resolved.script
        script_part = ''
        if script is not None:
            script_part = str(script) if canonicalize else script.code.title()
        region = resolved.region
        region_part = ''
        if region is not None:
            region_part = str(region) if canonicalize else region.code.upper()
        variants = resolved.variants
        variant_part = '-'.join(variants)
        if canonicalize:
            if extlang and (preferred := EXTLANGS[extlang].preferred_value):
                language, extlang = preferred, ''
            language = _preferred_code(language, LANGUAGES)
            variant_part = str(variants)
            extensions = ''.join(
                f'-{resolved.extensions[key]._render(canonicalize=canonicalize)}'
                if key in resolved.extensions
                else f'-{key}{payload}'
                for key, payload in sorted(_EXTENSION_BLOCK.findall(extensions))
            )
        suffix = extensions
        if parts.private_use:
            suffix += f'-{resolved.private_use}'
        prefix = (
            language,
            extlang,
        )
        trailing = (
            region_part,
            variant_part,
        )
        if canonicalize and script_part:
            entry = LANGUAGES.get(language)
            if entry is not None and script_part == entry.suppress_script:
                # A variant prefix can require the language's default script.
                without_script = '-'.join(filter(None, prefix + trailing)) + suffix
                if LanguageTag(without_script).is_valid:
                    return without_script
        core = (
            *prefix,
            script_part,
            *trailing,
        )
        result = '-'.join(filter(None, core)) + suffix
        if canonicalize and not LanguageTag(result).is_valid:
            raise ValueError(f'Invalid canonical language tag: {result!r}.')
        return result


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
        if not isinstance(key, str) or not key.isascii():
            raise KeyError(key)
        return self._objects[key.lower()]

    def __iter__(self) -> Iterator[str]:
        return iter(self._present)

    def __len__(self) -> int:
        return len(self._present)

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and key.isascii() and key.lower() in self._present

    def __getattr__(self, key: str) -> TransformedExtension | LocaleExtension:
        if key in self._objects:
            return self[key]
        raise AttributeError(key)
