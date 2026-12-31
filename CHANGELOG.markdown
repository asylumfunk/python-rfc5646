# Changelog

This file records notable changes to `rfc5646`.
It follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Run formatting checks, lint and Python tests without rewriting source
  with `make test.check`. Combine `TEST_FILES` and `TEST_TARGETS` or use
  either selector independently.
- Run selected unittest files, modules, classes or methods with
  `make test.python TEST_TARGETS=...`.
- Limit `make test.format` and `make test.lint` to selected files or
  directories with `TEST_FILES`. Paths are literal, including `@list`, `-`
  and names containing dollar signs.
- Inspect the original registration through `LanguageTag.whole_tag`,
  `is_grandfathered` and `is_redundant`. The [whole tags API](docs/api/subtag-whole-tag.markdown)
  also supports exact lookup, independent validation and canonical rendering.
- Add the [stepwise-development Codex skill](.agents/skills/stepwise-development/SKILL.md)
  to plan GitHub issues, verify one step at a time and pause for review.
  Local progress records, verification logs and commit drafts let contributors
  resume work in a new conversation.
- Add a Python style check that reports ternary expressions outside
  comprehensions and generator expressions by file, line, and column.

### Changed

- Load stepwise development guidance by action and stop after setup when
  leaving Plan Mode. Summarize check results at review checkpoints and
  keep complete sanitized output for each attempt in the local step log.
- Keep `make test.lint` from rewriting source when Ruff autofixes are enabled.
- Use explicit conditionals throughout the library, data refresh tools,
  release automation, and tests. Document the exceptions for comprehensions
  and generator expressions in `AGENTS.md`.

### Fixed

- Treat complete grandfathered tags as a unit, even when they resemble
  ordinary subtags. Validate explicitly supplied components in their
  declared roles so they cannot acquire grandfathered status.

## [0.8.0] - 2026-12-28

### Added

- Document the [primary language API](docs/api/subtag-language.markdown)
  with [examples](src/rfc5646/subtag/README.markdown#primary-language-subtags)
  of registry casing, shared records and missing languages.
- Verify that primary language records load on demand and are shared across
  registry instances and input casing. Check that ISO lookups are independent
  of IANA and private-use-only tags consult neither registry.
- Verify that Unicode locale attributes, keys and values cannot supply or
  replace a primary language. Cover script and region preferences alongside
  transformed sources and private use.
- Verify that transformed sources and enclosing tags retain their original
  primary languages across independent rendering preferences. Cover source
  grammar restrictions, preferred values and script suppression.
- Verify primary language extraction across every registered variant prefix.
  Cover incompatible combinations, preferred values and script suppression.
- Verify that extended language replacements preserve the original primary
  language for every registered prefix. Cover chained replacements,
  incompatible prefixes and unregistered extended languages.
- Verify primary language canonicalization against IANA preferred values and
  default scripts. Cover deprecated identifiers, replacement cycles and
  variant prefixes that require a script.
- Verify primary language extraction for every registered language,
  grandfathered tag and redundant tag. Cover malformed input and explicit
  component boundaries.
- Verify every IANA language scope and macrolanguage link, including the
  four special-purpose codes and all 520 private-use language identifiers.
- Verify the original ISO 639 reference for every registered primary language,
  including lookup precedence, retirements and the supplemental `asw` record.
  Test that alternate codes never substitute for exact matches.
- Check all 18,252 two- and three-letter primary language codes against the
  bundled IANA snapshot. Test every ASCII character at each permitted position
  and reject Unicode lookalikes.
- Inspect primary language candidates with `LanguageSubtag(code)`. Check syntax,
  IANA registration and scope, follow macrolanguage links, match default
  scripts and render canonical language codes.
- Preserve the spelling of unregistered candidates in `LanguageTag.language`
  and expose the initial language of grandfathered tags except those starting
  with `i-`.

### Changed

- Share primary language syntax checks across IANA and ISO lookups. Reuse
  parsed language codes for transformed source validation and the original
  language record when rendering tags without a language replacement.
- Replace `LanguageTag.components` and `TagComponents` with
  `LanguageTag.language`.
- Share the lazy IANA language collection across registry instances.
  Rename `LanguageSubtag.language` to `.reference` and defer ISO 639 lookup
  until that property is accessed.
- Move primary language records and ISO 639 reference validation to
  `rfc5646.subtag.language`. Both record classes remain available from
  `rfc5646.subtag.iana`.

### Fixed

- Reject malformed alphabetic range endpoints before case conversion so
  Unicode lookalikes cannot expand into valid ASCII identifiers.

## [0.7.0] - 2026-12-27

### Added

- Expose `LanguageTag.private_use` as a read-only `PrivateUseCollection` of
  `PrivateUseSubtag` objects. It excludes the introducing `x` and preserves
  original spelling, order and duplicates.
- Document private-use validation, construction and rendering in the
  Private use API reference and language tag guides.
- Test every ASCII character at each private-use code position for lengths
  one through eight. Verify that both constructors expose an empty variant
  collection for the grandfathered tag `art-lojban`.

### Changed

- Nested extensions and transformed sources now default to canonical
  rendering independently of their parent. Rendering the parent applies
  its requested mode to the entire result.
- Move private-use handling into `rfc5646.subtag.private_use` and reuse parsed
  component boundaries across inspection, validation and rendering.
  Private-use-only tags no longer load the IANA registry.

### Fixed

- Honor changes to `LanguageTag.canonicalize` after extensions have been
  cached. For example, enabling canonicalization now shortens `en-u-kn-true`
  to `en-u-kn` even after conventional rendering.

## [0.6.0] - 2026-12-27

### Added

- Document script validation, canonical rendering and ISO 15924 lookups
  in the Script subtag API reference linked from the subtag and script guides.
- Check all 456,976 four-letter script codes against the bundled IANA
  registry and every ASCII casing of each registered script. Test shared
  ISO references, lazy loading, component boundaries and canonicalization.
- Expose the original script through `LanguageTag.script`. Script records
  support syntax checks, registration checks and canonical rendering.

### Changed

- Reuse script syntax in Unicode locale extensions and avoid validating
  the same tag twice after omitting a default script.
- Remove `TagComponents.script`. Use `tag.script.code` when a script is present.
- Move `ScriptSubtag` from `rfc5646.subtag.iana` to `rfc5646.subtag.script`
  and rename `ScriptSubtag.iso_script` to `ScriptSubtag.reference`.
  All default registries and `iana.SCRIPTS` now share `script.SCRIPTS`.

### Fixed

- Reject non-ASCII script ranges before case conversion can turn
  Unicode lookalikes into registered script codes.

## [0.5.0] - 2026-12-26

### Added

- Document region validation, canonical rendering and geographic lookups
  in a dedicated Region API reference linked from the subtag and geography guides.
- Test all 676 two-letter and 1,000 three-digit region codes against
  the bundled IANA, ISO 3166 and UN M49 records and through both
  `LanguageTag` construction forms.
- Expose the original region through `LanguageTag.region`. Region records
  support syntax checks, registration checks and canonical rendering.

### Changed

- Skip region registry loading for malformed component codes and check
  region syntax once per geographic lookup.
- Replace `TagComponents.region` with `LanguageTag.region` and rename the
  geographic lookup from `RegionSubtag.region` to `RegionSubtag.reference`.
- Move `RegionSubtag` from `rfc5646.subtag.iana` to `rfc5646.subtag.region`.
  All default registries and `iana.REGIONS` now share `region.REGIONS`.

### Fixed

- Prevent malformed region codes such as `ſS` from matching countries
  through Unicode case conversion.
- Prevent `LanguageTag.region` from treating malformed values in other
  constructor arguments as region subtags.

## [0.4.0] - 2026-12-25

### Added

- Document IANA registry snapshots, typed records and read-only collections
  in a dedicated Registry API reference.
- Document variant lookup, prefix validation and canonical rendering with
  examples in the API reference.
- Expose language-tag variants as an ordered, read-only mapping with validation
  and canonical rendering.

### Changed

- `IanaSubtagRegistry()` now uses only the bundled IANA snapshot.
  Remove the path argument when constructing a registry and replace
  `iana.DEFAULT_PATH` with `iana.BUNDLED_REGISTRY_PATH`.
- Share variant syntax and duplicate checks between language tags and
  transformed content extensions.
- Move variant handling into `rfc5646.subtag.variant` and retain the existing
  IANA imports.

### Fixed

- Reject language tags and variant collections with duplicate variant codes
  after resolving IANA preferred values.
- Reject case-insensitive duplicate identifiers within each IANA record type.
- Reject non-ASCII lookup keys in IANA registry collections.

## [0.3.1] - 2026-12-24

### Changed

- Refactor extension access into read-only mappings, replacing extension fields
  and dedicated LanguageTag extension properties.

## [0.3.0] - 2026-12-22

### Added

- Unicode locale extension (`u`) validation and canonicalization with bundled CLDR data.

### Changed

- Classify reference-data refresh commits as fixes so they trigger patch
  releases.
- Deploy published documentation after successful PyPI publication.
- Validate absolute repository links in published documentation.
- Integrate the changelog with the README and published documentation.

### Fixed

- Allow PyPI publication to resume after partial or completed uploads.

## [0.2.0] - 2026-12-19

### Added

- Support for the RFC 6497 transformed content extension (`t`), with bundled
  Unicode CLDR transform data.
- A published documentation site with an API reference and local copies of
  RFC 5646 and RFC 6497.
- A monthly reference-data refresh workflow that opens a pull request when
  snapshots change.
- This changelog.

## [0.1.0] - 2026-12-13

### Added

- Initial public release with parsing, validation, and canonicalization of
  RFC 5646 language tags using the bundled IANA Language Subtag Registry.
- Bundled language reference data from ISO 639-1, ISO 639-2, ISO 639-3, and
  ISO 639-5.
- Bundled country and region reference data from ISO 3166-1, ISO 3166-2,
  ISO 3166-3, and UN M49.
- Bundled script reference data from ISO 15924 and Unicode CLDR.

[Unreleased]: https://github.com/asylumfunk/python-rfc5646/compare/v0.8.0...HEAD
[0.8.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/asylumfunk/python-rfc5646/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/asylumfunk/python-rfc5646/releases/tag/v0.1.0
