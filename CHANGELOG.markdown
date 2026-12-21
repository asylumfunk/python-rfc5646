# Changelog

This file records notable changes to `rfc5646`.
It follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Support hotfix releases from the production branch, with synchronization of
  active release candidates and reconciliation PRs to development.

### Changed

- Classify reference-data refresh commits as fixes so they trigger patch
  releases.
- Standardize automated release and reference-data PR titles and update reused
  PR titles when necessary.
- Introduce dedicated release branches with validated candidate nominations,
  tested promotions, automatic annotated release tags, and production
  reconciliation PRs.
- Validate immutable release candidates before submission and approval,
  preserving the local checkout and protecting against concurrent release
  changes.
- Deploy published documentation after successful PyPI publication.
- Standardize release automation commands and Make targets, consolidate Python
  test targets, and check formatting without modifying files in CI.
- Reuse installed development dependencies between Make invocations,
  reinstalling them when dependency configuration changes.
- Validate absolute repository links in published documentation.
- Integrate the changelog with the README and published documentation.

### Fixed

- Validate pull request command configuration before side effects and reject
  approvals of pull requests from deleted forks.
- Recover reference-data refresh pull requests when branch publication
  succeeds but PR creation fails.
- Allow PyPI publication to resume after partial or completed uploads.

## [0.2.0] - 2026-12-19

### Added

- Support for the RFC 6497 transformed content extension (`t`), with bundled
  Unicode CLDR transform data.
- A published documentation site with an API reference and local copies of
  RFC 5646 and RFC 6497.
- A monthly reference-data refresh workflow that opens a pull request when
  snapshots change.
- Automated release candidate preparation based on Conventional Commits,
  with distribution validation and a daily workflow that opens or updates
  a release candidate pull request.
- This changelog.
- Rocket-triggered pull request merges with test gating and custom merge
  messages.

## [0.1.0] - 2026-12-13

### Added

- Initial public release with parsing, validation, and canonicalization of
  RFC 5646 language tags using the bundled IANA Language Subtag Registry.
- Bundled language reference data from ISO 639-1, ISO 639-2, ISO 639-3, and
  ISO 639-5.
- Bundled country and region reference data from ISO 3166-1, ISO 3166-2,
  ISO 3166-3, and UN M49.
- Bundled script reference data from ISO 15924 and Unicode CLDR.

[Unreleased]: https://github.com/asylumfunk/python-rfc5646/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/asylumfunk/python-rfc5646/releases/tag/v0.1.0
