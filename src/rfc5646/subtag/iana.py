"""
Expose typed records from the local IANA Language Subtag Registry.

[`IanaSubtagRegistry`][IanaSubtagRegistry] shares its lazy collections with
the individual subtag modules. For a complete identifier, inspect
[`LanguageTag.whole_tag`][LanguageTag.whole_tag] or call
[`get_whole_tag`][rfc5646.subtag.whole_tag.get_whole_tag] directly.
"""

from __future__ import annotations

import re
from functools import cached_property

from rfc5646.subtag import _langtag
from rfc5646.subtag import extlang as extlang_subtags
from rfc5646.subtag import language as language_subtags
from rfc5646.subtag import region as region_subtags
from rfc5646.subtag import script as script_subtags
from rfc5646.subtag import whole_tag
from rfc5646.subtag._langtag import ExtensionCollection as ExtensionCollection
from rfc5646.subtag._registry import BUNDLED_REGISTRY_PATH as BUNDLED_REGISTRY_PATH
from rfc5646.subtag._registry import EntryT as EntryT
from rfc5646.subtag._registry import Registry as Registry
from rfc5646.subtag._registry import RegistryCollection as RegistryCollection
from rfc5646.subtag._registry import RegistryEntry as RegistryEntry
from rfc5646.subtag._registry import RegistryRecord as RegistryRecord
from rfc5646.subtag._registry import read_registry as read_registry
from rfc5646.subtag._registry import read_registry_snapshot as read_registry_snapshot
from rfc5646.subtag._registry import registry_date as registry_date
from rfc5646.subtag._registry import registry_value as registry_value
from rfc5646.subtag.extlang import ExtlangSubtag as ExtlangSubtag
from rfc5646.subtag.language import (
    ISO639SupplementalLanguage as ISO639SupplementalLanguage,
)
from rfc5646.subtag.language import LanguageSubtag as LanguageSubtag
from rfc5646.subtag.private_use import PrivateUseCollection
from rfc5646.subtag.private_use import build_private_use_suffix
from rfc5646.subtag.variant import VARIANTS as VARIANTS
from rfc5646.subtag.variant import VariantCollection as VariantCollection
from rfc5646.subtag.variant import VariantSubtag as VariantSubtag


class IanaSubtagRegistry:
    """
    Expose the seven record collections from the bundled IANA snapshot.

    Attributes:
        languages: Primary language records.
        extlangs: Extended language records.
        scripts: Script records.
        regions: Region records.
        variants: Variant records.
        grandfathered: Shared mapping of complete grandfathered identifiers.
        redundant: Shared mapping of redundant registrations.
    """

    def __init__(self) -> None:
        """
        Set up lazy collections for the bundled registry.
        """
        self.languages = language_subtags.LANGUAGES
        self.extlangs = extlang_subtags.EXTLANGS
        self.scripts = script_subtags.SCRIPTS
        self.regions = region_subtags.REGIONS
        self.variants = VARIANTS
        self.grandfathered = whole_tag.GRANDFATHERED
        self.redundant = whole_tag.REDUNDANT


_registry = IanaSubtagRegistry()
LANGUAGES = _registry.languages
EXTLANGS = _registry.extlangs
SCRIPTS = _registry.scripts
REGIONS = _registry.regions
GRANDFATHERED = _registry.grandfathered
REDUNDANT = _registry.redundant


class LanguageTag:
    """
    Inspect, validate and render an RFC 5646 language tag.

    Supply a complete string or individual components in their original
    spelling. Inspect [`is_valid`][LanguageTag.is_valid] before rendering
    untrusted input. Rendering leaves the original components available.

    A complete grandfathered tag is a single unit, including regular
    forms such as `art-lojban`. Its primary language, extended language,
    script and region are `None` and its collections are empty.
    Explicit components must validate in their declared roles.
    A redundant registration retains its individual
    components in either constructor form. See
    [RFC 5646 §2.2.8](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.8).

    A private-use sequence can follow the core tag and its extensions or
    constitute the entire tag. Validation and rendering of private-use-only
    tags require no registry data. See
    [RFC 5646 §2.2.7](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.7).

    Attributes:
        canonicalize: Whether `str()` canonicalizes the entire tag, including
            extensions, without changing the preferences of nested objects.
        whole_tag: Shared registration for the original identifier, or `None`.
        is_grandfathered: Whether the original tag is grandfathered.
        is_redundant: Whether the original tag has a redundant registration.
        language: Original primary language record or candidate, if present.
        extlang: Original extended language record or candidate, if present.
        script: Original script or `None` when absent.
        region: Original region or `None` when absent.
        variants: Read-only mapping of variant codes to records.
        extensions: Extensions indexed by singleton before private use.
        private_use: Ordered private-use subtags after the first `x`, or an
            empty collection when absent.
        is_valid: Whether the input passes syntax and registration checks.

    Examples:
        >>> from rfc5646.subtag.iana import LanguageTag
        >>> tag = LanguageTag('art-lojban')
        >>> tag.is_grandfathered, tag.language is None, str(tag)
        (True, True, 'jbo')
        >>> LanguageTag(language='art', variants=('lojban',)).is_valid
        False
        >>> tag = LanguageTag('en-Latn-US-x-Lab7')
        >>> tag.is_valid, str(tag), tag.private_use[0].code
        (True, 'en-US-x-lab7', 'Lab7')
        >>> local = LanguageTag(private_use=('Lab7', 'Draft'))
        >>> local.language is None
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
        canonicalize: bool = True,
    ) -> None:
        """
        Accept a complete tag or its individual components.

        Args:
            tag: Complete tag in any letter case, including the introducing
                `x` if private use is present. Supply grandfathered tags here
                to preserve their whole-tag meaning.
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
        self._language_code = language
        self._extlang_code = extlang
        self._script_code = script
        self._region_code = region
        if variants is None:
            self._variant_codes = None
        else:
            self._variant_codes = tuple(variants)
        self._variant_prefix = tuple(filter(None, components[:4]))
        self._private_use_codes = tuple(private_use or ())
        if tag is not None:
            if any(part is not None for part in components):
                raise TypeError('Supply either a complete tag or tag components.')
            self._tag = tag
            self._valid_shape = True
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
                == _langtag.TagParts(
                    *fields,
                    variant_suffix,
                    extension_suffix,
                    private_suffix,
                )
            )

    @cached_property
    def _parts(self) -> _langtag.TagParts | None:
        """
        Parse regular tag boundaries once without consulting the registry.

        Returns:
            Original fields or `None` for private-use-only or unmatched input.
        """
        parts = _langtag.extract_tag_parts(self._tag)
        # LanguageTag exposes a single extended language, never reserved slots.
        if parts and '-' in parts.extlang:
            return None
        return parts

    @property
    def whole_tag(self) -> whole_tag.WholeTag | None:
        """
        Look up the original identifier before canonicalization.

        This property and the mutually exclusive predicates
        [`is_grandfathered`][LanguageTag.is_grandfathered] and
        [`is_redundant`][LanguageTag.is_redundant] are read-only.
        Changing `canonicalize` leaves all three unchanged.

        Returns:
            The shared [`WholeTag`][rfc5646.subtag.whole_tag.WholeTag] record
                for the complete input or valid assembled redundant tag.
                Private-use-only tags and unmatched inputs return `None`.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('BS-latn')
            >>> str(tag), tag.whole_tag.tag, tag.is_redundant
            ('bs', 'bs-Latn', True)
            >>> tag.canonicalize = False
            >>> str(tag), tag.script.code
            ('bs-Latn', 'Latn')
            >>> assembled = LanguageTag(language='bs', script='Latn')
            >>> assembled.whole_tag is tag.whole_tag
            True
            >>> LanguageTag('en-Latn').whole_tag is None
            True
        """
        return self._whole_tag

    @cached_property
    def _whole_tag(self) -> whole_tag.WholeTag | None:
        """
        Resolve the registration once while respecting explicit component roles.
        """
        if not self._valid_shape or self._is_private_use_only:
            return None
        if self._has_complete_tag_input:
            return whole_tag.get_whole_tag(self._tag)
        record = whole_tag.REDUNDANT.get(self._tag)
        if record is None:
            return None
        if self._parts is not None and self._parts.is_valid:
            return record
        return None

    @property
    def is_grandfathered(self) -> bool:
        """
        Return whether the original complete tag is registered as grandfathered.
        """
        return self._has_complete_tag_input and isinstance(
            self.whole_tag, whole_tag.GrandfatheredTag
        )

    @property
    def is_redundant(self) -> bool:
        """
        Return whether the original identifier has a redundant registration.

        Script suppression alone does not imply redundant registration.
        """
        return isinstance(self.whole_tag, whole_tag.RedundantTag)

    @property
    def _core_parts(self) -> _langtag.TagParts | None:
        """
        Exclude whole grandfathered tags from core component extraction.
        """
        if self._is_private_use_only or self.is_grandfathered:
            return None
        return self._parts

    @property
    def language(self) -> LanguageSubtag | None:
        """
        Look up the original primary language before canonicalization.

        This read-only property caches the
        [`LanguageSubtag`][rfc5646.subtag.language.LanguageSubtag] even if a
        later component makes the tag invalid. Use `tag.language.code` for
        the original identifier and
        [`reference`][rfc5646.subtag.language.LanguageSubtag.reference] for
        its exact ISO 639 record. Rendering can replace the whole tag or
        promote an extended language without changing this property.

        Returns:
            The shared IANA record in registry casing, or a candidate retaining
                the supplied spelling. An explicit `language=` value stays one
                candidate even when malformed. Missing languages, private-use-only
                tags, complete grandfathered tags and unparseable complete tags
                return `None`. An explicit `und` is a registered language.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('IW-IL')
            >>> tag.language.code, tag.language.reference.code, str(tag)
            ('iw', 'iw', 'he-IL')
            >>> LanguageTag('en-rozaj').language.code
            'en'
            >>> LanguageTag('i-klingon').language is None
            True
            >>> LanguageTag('art-lojban').language is None
            True
            >>> LanguageTag(language='art', variants=('lojban',)).language.code
            'art'
        """
        return self._language

    @cached_property
    def _language(self) -> LanguageSubtag | None:
        """
        Preserve explicit component boundaries and whole-tag registrations.
        """
        code = self._language_code
        if self._has_complete_tag_input:
            parts = self._core_parts
            if parts is None:
                return None
            code = parts.language
        if code is not None:
            return LanguageSubtag._from_code(code)
        return None

    @property
    def extlang(self) -> ExtlangSubtag | None:
        """
        Return the original extended language before canonicalization.

        This read-only property caches the
        [`ExtlangSubtag`][rfc5646.subtag.extlang.ExtlangSubtag] immediately
        following the [`language`][LanguageTag.language]. A whole-tag
        replacement or language promotion leaves both records intact.
        Use [`matches_prefix`][rfc5646.subtag.extlang.ExtlangSubtag.matches_prefix]
        to check whether the registered prefix matches the original language.

        Returns:
            The shared registration in registry casing or a candidate retaining
                the supplied spelling, even when the tag is invalid. An explicit
                `extlang=` stays one component. The result is `None` when absent
                or when a complete tag is private-use-only, grandfathered,
                unparseable or contains multiple extended languages.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('AR-AJP')
            >>> str(tag), tag.language.code, tag.extlang.code
            ('apc', 'ar', 'ajp')
            >>> LanguageTag('zh-min').extlang is None
            True
            >>> LanguageTag('zh-aAa').extlang.code
            'aAa'
            >>> explicit = LanguageTag(language='zh', extlang='cmn-yue')
            >>> explicit.extlang.code, explicit.is_valid
            ('cmn-yue', False)
            >>> LanguageTag('zh-cmn-yue').extlang is None
            True
        """
        return self._extlang

    @cached_property
    def _extlang(self) -> ExtlangSubtag | None:
        """
        Cache the explicit candidate or the single parsed extended language.
        """
        if not self._valid_shape:
            # Invalid explicit components must keep their supplied boundaries.
            if self._extlang_code is None:
                return None
            return ExtlangSubtag._from_code(self._extlang_code)
        parts = self._core_parts
        if parts is None:
            return None
        return parts.extlang_subtag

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

        Complete grandfathered tags have no separate variants. Explicit
        variants remain available for inspection even when invalid.
        """
        return self._variants

    @cached_property
    def _variants(self) -> VariantCollection:
        """
        Cache variants using the supplied prefix or the original core fields.
        """
        if not self._has_complete_tag_input:
            return VariantCollection(self._variant_codes or (), self._variant_prefix)
        parts = self._core_parts
        if parts is None:
            return VariantCollection((), ())
        return parts.variant_collection

    @cached_property
    def extensions(self) -> ExtensionCollection:
        """
        Return cached extension objects indexed by singleton.
        """
        parts = self._parts
        if parts is None:
            return ExtensionCollection([])
        return parts.extension_collection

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

        The library requires matching extended language and variant prefixes
        before rendering in either mode. This enforces the recommendation in
        [RFC 5646 §3.1.8](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.8)
        in addition to the formal validity criteria in
        [§2.2.9](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.9).

        Returns:
            True for a recognized grandfathered tag, a well-formed private-use-only
                tag or a regular tag whose components pass their checks. An
                introducing `x` always requires at least one private-use code.

        Examples:
            >>> from rfc5646.subtag.iana import LanguageTag
            >>> tag = LanguageTag('en-cmn')
            >>> tag.language.is_valid, tag.extlang.is_valid, tag.is_valid
            (True, True, False)
        """
        tag = self._tag
        if not self._valid_shape or not tag.isascii():
            return False
        if self._is_private_use_only:
            return bool(self.private_use) and self.private_use.is_valid
        if self.is_grandfathered:
            return True
        parts = self._parts
        if parts is None or (parts.private_use and not self.private_use.is_valid):
            return False
        return parts.is_valid

    def __str__(self) -> str:
        """
        Render the tag according to its `canonicalize` preference.

        Enable canonicalization to apply preferred values, script suppression
        and extension canonicalization. Disable it to retain the supplied
        subtags in conventional case.

        A whole-tag preferred value takes precedence. Otherwise an extended
        language replaces the original primary language and follows its own
        [`canonical_code`][rfc5646.subtag.extlang.ExtlangSubtag.canonical_code].
        The resulting tag must still satisfy variant prefix checks.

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
        return self._render_validated(canonicalize=canonicalize)

    def _render_validated(self, *, canonicalize: bool) -> str:
        """
        Render the original components after validation without reparsing them.

        Args:
            canonicalize: Whether to apply whole-tag and component replacements.

        Returns:
            The rendered tag in the requested form.

        Raises:
            ValueError: A replacement is invalid or circular.
        """
        if self._is_private_use_only:
            return str(self.private_use)
        record = self.whole_tag
        if canonicalize and record is not None and record.preferred_value is not None:
            return whole_tag._render_canonical(record)
        if isinstance(record, whole_tag.GrandfatheredTag):
            return record.code
        parts = self._parts
        if parts is None:
            raise ValueError('Missing language tag components.')
        if canonicalize:
            return parts.render_canonical()
        return parts.render_conventional()
