"""
Validate, render and look up RFC 5646 script subtags.

A script identifies the writing system used for a language. For example,
`sr-Cyrl` and `sr-Latn` distinguish Serbian written in Cyrillic and Latin
letters. A tag can contain one script after its language and any extended
language, before the region, variants, extensions and private use. See
[RFC 5646 §2.2.3](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.3).

Use [`LanguageTag.script`][rfc5646.subtag.iana.LanguageTag.script] to inspect
a tag or look up a code directly in `SCRIPTS`. Both return the same
[`ScriptSubtag`][ScriptSubtag] for a registered code. The read-only
[`RegistryCollection`][rfc5646.subtag._registry.RegistryCollection] builds
its index on first access and checks every record against ISO 15924.
`iana.SCRIPTS` and all instances of
[`IanaSubtagRegistry`][rfc5646.subtag.iana.IanaSubtagRegistry] share this index.

* [`is_well_formed`][ScriptSubtag.is_well_formed] checks the four-letter
  syntax without loading the registry.
* [`is_valid`][ScriptSubtag.is_valid] also checks IANA registration. See
  [RFC 5646 §2.2.9](https://www.rfc-editor.org/rfc/rfc5646#section-2.2.9).
* [`reference`][ScriptSubtag.reference] looks up the original ISO 15924
  assignment independently of IANA registration.

For [canonical rendering](https://www.rfc-editor.org/rfc/rfc5646#section-4.5),
`str(record)` follows IANA preferred values and uses title case. Only the
enclosing tag can decide whether to omit the script. Its language may
specify a [Suppress-Script](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.9)
value, but a variant prefix can still require that script.

Attributes:
    SCRIPT_SYNTAX: Regular expression fragment for a lowercase script code.
    _SCRIPT_PATTERN: Case-insensitive ASCII matcher for one complete code.
    SCRIPTS: Mapping of ASCII script codes to bundled records. Lookup ignores
        case and raises `KeyError` for unknown codes. Iteration yields registry
        spellings in source order, expanding `Qaaa` through `Qabx` in place.
"""

import re

from rfc5646.common.codes import expand_alpha_range
from rfc5646.script import iso15924
from rfc5646.subtag._registry import BUNDLED_REGISTRY_PATH
from rfc5646.subtag._registry import Registry
from rfc5646.subtag._registry import RegistryCollection
from rfc5646.subtag._registry import RegistryRecord
from rfc5646.subtag._registry import _load_bundled_registry
from rfc5646.subtag._registry import _preferred_code
from rfc5646.subtag._registry import _Subtag

SCRIPT_SYNTAX = r'[a-z]{4}'
_SCRIPT_PATTERN = re.compile(SCRIPT_SYNTAX, re.ASCII | re.IGNORECASE)


class ScriptSubtag(_Subtag):
    """
    Represent an immutable IANA script record or a candidate script code.

    Look up a code in `SCRIPTS` to get its registry metadata. Direct
    construction preserves the supplied spelling and metadata. Registration
    and preferred-value lookup still use the bundled registry. As with other
    [`RegistryEntry`][rfc5646.subtag._registry.RegistryEntry] records, absent
    optional fields are `None` and missing repeated fields are empty tuples.

    Attributes:
        type: Registry record type, always `'script'`.
        code: Registry spelling for a shared record or the supplied spelling
            for a directly constructed record.
        subtag: Alias for `code`.
        descriptions: Script names or descriptions in registry order.
        added: Registration date, if known.
        deprecated: Deprecation date, if any. Deprecated codes remain registered.
        preferred_value: Immediate replacement code, if specified.
        prefixes: Recommended prefixes, empty for scripts.
        suppress_script: Default script for a language, unused for scripts.
        macrolanguage: Enclosing macrolanguage, unused for scripts.
        scope: Language classification, unused for scripts.
        comments: Additional registry notes in source order.
        is_well_formed: Whether the code consists of four ASCII letters.
        is_valid: Whether the code is well formed and registered.
        canonical_code: Title-case code after preferred-value substitution.
        reference: ISO 15924 record for the original code.

    Examples:
        >>> from rfc5646.subtag.script import SCRIPTS
        >>> from rfc5646.subtag.script import ScriptSubtag
        >>> record = SCRIPTS['cYRL']
        >>> record is SCRIPTS['Cyrl']
        True
        >>> record.code, record.descriptions, record.reference.name
        ('Cyrl', ('Cyrillic',), 'Cyrillic')

        A candidate can have the right syntax and still lack a registration.

        >>> candidate = ScriptSubtag('aBcD', (), None)
        >>> candidate.is_well_formed, candidate.is_valid
        (True, False)
        >>> str(candidate)
        Traceback (most recent call last):
            ...
        ValueError: Invalid script subtag 'aBcD'.
    """

    __slots__ = ()
    type = 'script'

    @classmethod
    def _from_code(cls, code: str) -> 'ScriptSubtag':
        """
        Resolve an explicit script without following preferred values.

        Args:
            code: Script in its original spelling, including invalid input.

        Returns:
            The shared registry record or a candidate without metadata.
                Malformed input skips the registry lookup.
        """
        if _SCRIPT_PATTERN.fullmatch(code):
            entry = SCRIPTS.get(code)
            if entry is not None:
                return entry
        return cls(code, (), None)

    @property
    def is_well_formed(self) -> bool:
        """
        Check script syntax without consulting the registry.

        Returns:
            True for exactly four ASCII letters in any case.

        Examples:
            >>> from rfc5646.subtag.script import ScriptSubtag
            >>> ScriptSubtag('kAnA', (), None).is_well_formed
            True
            >>> ScriptSubtag('Kana', (), None).is_well_formed
            False
        """
        return _SCRIPT_PATTERN.fullmatch(self.code) is not None

    @property
    def is_valid(self) -> bool:
        """
        Check script syntax and IANA registration.

        The 50 codes from `Qaaa` through `Qabx` are reserved for
        [private use](https://www.rfc-editor.org/rfc/rfc5646#section-4.6).
        They occupy the normal script position in a tag.

        Returns:
            True for well-formed registered scripts, including private-use codes.
                This check is independent of the surrounding language tag.

        Examples:
            >>> from rfc5646.subtag.script import SCRIPTS
            >>> SCRIPTS['Qaaa'].is_valid, SCRIPTS['Qabx'].is_valid
            (True, True)
            >>> 'Qaaa..Qabx' in SCRIPTS
            False
        """
        return self.is_well_formed and self.code in SCRIPTS

    @property
    def canonical_code(self) -> str:
        """
        Follow preferred values without requiring registration.

        This applies [`preferred_script_code`][preferred_script_code] and
        converts the result to title case. Use [`str(record)`][ScriptSubtag.__str__]
        to require a valid script.

        Returns:
            The final replacement or original code in title case.

        Raises:
            ValueError: The preferred values form a cycle.
        """
        return preferred_script_code(self.code).title()

    def __str__(self) -> str:
        """
        Render a valid script independently of the enclosing language tag.

        A tag's `canonicalize=False` setting applies only to the tag.
        Rendering its script separately always follows preferred values.

        Returns:
            The canonical script code, even if the tag suppresses it.

        Raises:
            ValueError: The script is invalid or preferred values form a cycle.
        """
        if not self.is_valid:
            raise ValueError(f'Invalid script subtag {self.code!r}.')
        return self.canonical_code

    @property
    def reference(self) -> iso15924.ISO15924Script:
        """
        Resolve the original script without following IANA preferred values.

        This lookup uses the alphabetic code in the bundled ISO 15924 table.
        For IANA registration, use [`is_valid`][ScriptSubtag.is_valid].

        Returns:
            The [`ISO15924Script`][rfc5646.script.iso15924.ISO15924Script]
                matching the code in any ASCII letter case.

        Raises:
            ValueError: The code is malformed or lacks an ISO 15924 record.

        Examples:
            >>> from rfc5646.script import iso15924
            >>> from rfc5646.subtag.script import SCRIPTS
            >>> SCRIPTS['latn'].reference is iso15924.SCRIPTS['Latn']
            True
        """
        if self.is_well_formed:
            record = iso15924.SCRIPTS.get(self.code)
            if record is not None:
                return record
        raise ValueError(f'script subtag {self.code} has no ISO 15924 record.')


def _load_scripts() -> Registry:
    """
    Expand private-use ranges and reject overlapping IANA script codes.

    Returns:
        A registry containing individual script codes and their metadata.

    Raises:
        ValueError: An identifier contains non-ASCII characters, a range is
            reversed or codes overlap.
    """
    scripts: dict[str, RegistryRecord] = {}
    seen: set[str] = set()
    for code, fields in _load_bundled_registry().get('script', {}).items():
        # Range expansion lowercases its input, which can hide Unicode lookalikes.
        if not code.isascii():
            raise ValueError(
                f'{BUNDLED_REGISTRY_PATH}: non-ASCII script identifier {code!r}.'
            )
        for expanded in expand_alpha_range(code, width=4):
            entry_code = expanded.title() if expanded != code else code
            key = entry_code.lower()
            if key in seen:
                raise ValueError(
                    f'{BUNDLED_REGISTRY_PATH}: duplicate script registry record '
                    f'{entry_code}.'
                )
            seen.add(key)
            entry = fields
            if entry_code != code:
                entry = dict(
                    fields,
                    Subtag=[
                        entry_code,
                    ],
                )
            scripts[entry_code] = entry
    return {
        'script': scripts,
    }


def _validate_script(entry: ScriptSubtag) -> None:
    """
    Verify the ISO 15924 link before caching a bundled script.

    Args:
        entry: Individual script record from the IANA snapshot.

    Raises:
        ValueError: The script cannot be resolved. The message includes
            the registry path and the script code.
    """
    try:
        entry.reference
    except ValueError as error:
        raise ValueError(f'{BUNDLED_REGISTRY_PATH}: {error}') from error


SCRIPTS = RegistryCollection(_load_scripts, ScriptSubtag, validate=_validate_script)


def preferred_script_code(code: str) -> str:
    """
    Follow IANA preferred values for a script.

    Each [Preferred-Value](https://www.rfc-editor.org/rfc/rfc5646#section-3.1.7)
    identifies the next code in the chain. Lookup ignores ASCII letter case.
    Use [`canonical_code`][ScriptSubtag.canonical_code] to apply title case.

    Args:
        code: Script code in any ASCII letter case.

    Returns:
        The final replacement in registry spelling, or the input unchanged
            when there is no replacement.

    Raises:
        ValueError: The preferred values form a cycle.

    Examples:
        >>> from rfc5646.subtag.script import preferred_script_code
        >>> preferred_script_code('lAtN')
        'lAtN'
        >>> preferred_script_code('aBcD')
        'aBcD'
    """
    return _preferred_code(code, SCRIPTS)
