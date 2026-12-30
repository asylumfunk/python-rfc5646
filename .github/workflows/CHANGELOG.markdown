# Changelog

This file records notable changes to CI/CD workflows within `rfc5646`.
It follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Changes here generally relate to commits with the following conventional
commit prefixes:

- `ci`
- `ci(*)`
- `build(ci)`
- `*(ci)`

but _exclude_ changes that would require a package version increment:

- `fix(ci)`
- `feat(ci)`
- `*!(ci)`
- `ci!`
- `ci!(*)`

## [Unreleased]

## [0.9.0] - 2026-12-30

## [0.8.0] - 2026-12-28

## [0.7.0] - 2026-12-27

## [0.6.0] - 2026-12-27

## [0.5.0] - 2026-12-26

## [0.4.0] - 2026-12-25

### Changed

- Include the package version in release candidate preparation commit subjects.

## [0.3.1] - 2026-12-24

### Changed

- Use the version tag as the GitHub Release title.
- Use `MERGE_TOKEN` for GitHub release creation and reference-data submission
  with read-only built-in workflow token permissions.

### Fixed

- Omit empty note categories from newly dated entries in both changelogs.
- Attribute rocket-triggered merge authorship to the MERGE_TOKEN owner and
  committer identity to the approving user.
- Attribute CI-generated release metadata and reference-data commits to the
  authenticated MERGE_TOKEN owner and use the configured Git identity locally.
- Correct integration PR descriptions and preserve changelog category spacing
  during release reconciliation.

## [0.3.0] - 2026-12-22

### Added

- Maintain synchronized package and CI changelogs throughout release automation.
- Support hotfix releases from the production branch, with synchronization of
  active release candidates and reconciliation PRs to development.

### Changed

- Classify automated release titles, commits and tag annotations as
  `chore(release)`.
- Standardize automated release and reference-data PR titles and update reused
  PR titles when necessary.
- Introduce dedicated release branches with validated candidate nominations,
  tested promotions, automatic annotated release tags, and production
  reconciliation PRs.
- Validate immutable release candidates before submission and approval,
  preserving the local checkout and protecting against concurrent release
  changes.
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

- Automated release candidate preparation based on Conventional Commits,
  with distribution validation and a daily workflow that opens or updates
  a release candidate pull request.
- Rocket-triggered pull request merges with test gating and custom merge
  messages.

## [0.1.0] - 2026-12-13

[Unreleased]: https://github.com/asylumfunk/python-rfc5646/compare/v0.9.0...HEAD
[0.9.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/asylumfunk/python-rfc5646/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/asylumfunk/python-rfc5646/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/asylumfunk/python-rfc5646/releases/tag/v0.1.0
