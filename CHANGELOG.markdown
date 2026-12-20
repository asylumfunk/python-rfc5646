# Changelog

This file records notable changes to `rfc5646`.
It follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- Clarify internal release and pull request automation identifier names.

- Organize Make targets, run both Python suites through `make test.python`,
  and standardize release and merge workflows on Make entry points with Python 3.14.

- Use typed enums and pinned eligibility results in release and pull request automation.

- Rename release automation commands and Make targets for clearer operation names.

- Introduce isolated release branches, tested promotions, and production backports.

- Validate absolute repository links in published documentation.
- Integrate the changelog with the README and published documentation.

### Fixed

- Recover automated pull requests after interrupted creation, preserving pushed
  commits and revalidating release candidates on fresh runners.

- Serialize post-publication reconciliation with candidate preparation and release
  merges in the shared release concurrency group.

- Require a clean working tree before release reconciliation to protect local changes.

- Bind candidate submission and approval to the exact distribution-validated
  commit using isolated preparation and revalidation during recovery and approval.

- Require an increasing, untagged release version with matching changelog notes
  before nomination, escalation, and production merge approval.

- Restore missing Unreleased sections and comparison links during reconciliation,
  preserving pending notes and rejecting duplicate version sections.

- Validate project version updates consistently during release preparation and
  production reconciliation, preserving unrelated metadata.

- Preserve distinct development changelog entries during production backports
  by matching complete entries within their categories.

- Protect hotfix preparation and escalation against concurrent release changes,
  and recover escalation after pull request creation fails.

- Allow retrying PyPI publication after a partial or completed upload.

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
