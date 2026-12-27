# Changelog

This file records notable changes to `rfc5646`.
It follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Verify that private-use validation and rendering leave IANA and CLDR
  registries unloaded and that inspecting a mixed tag’s suffix needs no lookup.
- Render language tags and extensions with `render(canonicalize=...)`
  without changing their independent defaults for `str()`.
- Verify private-use rendering alongside preferred values, script suppression
  and extension sorting in canonical and conventional language tags.
- Check private-use parsing in both language tag constructors, including
  repeated singletons, malformed sequences and explicit component boundaries.
- Test every ASCII character at each private-use code position for lengths
  one through eight. Check Unicode lookalikes and read-only sequence behavior.
- Expose original private-use codes through `LanguageTag.private_use` in
  input order, including duplicates. Private-use-only tags can be inspected,
  validated and rendered without loading the IANA registry.
- Add immutable `PrivateUseSubtag` and `PrivateUseCollection` types for
  checking and rendering private-use codes without registry lookups.

### Changed

- Reuse parsed component boundaries across tag inspection, validation and
  rendering. Validate private-use-only replacements like standalone tags.
- Move private-use grammar and component handling into
  `rfc5646.subtag.private_use`.

### Fixed

- Apply the tag's requested rendering mode to cached extensions and
  transformed sources even after `LanguageTag.canonicalize` changes.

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

[Unreleased]: https://github.com/asylumfunk/python-rfc5646/compare/v0.6.0...HEAD
[0.6.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/asylumfunk/python-rfc5646/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/asylumfunk/python-rfc5646/releases/tag/v0.1.0
