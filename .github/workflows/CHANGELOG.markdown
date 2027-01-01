# Changelog

This file records changes to development and delivery workflows for
`rfc5646`, including CI/CD, agent instructions, skills, development tools,
test infrastructure and code style.
It follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Include commits with type `ci` or scope `ci`, `agents`, `skill`, `dev`,
`test`, `style`, `make` or `venv` unless they trigger a version increment.
The [package changelog](../../CHANGELOG.markdown) covers all other commits,
including all breaking changes.

## [Unreleased]

### Added

- Inspect local stepwise issue and checkout context with the read-only
  `automation.stepwise context` command, optionally selecting an exact step ID.
- Document [stepwise workflow measurements and automation decisions](../../src/automation/stepwise-evaluation.markdown).
- Save planned checks, prerequisites, affected files and test selectors
  in stepwise progress records when known. Existing records remain usable.
- Add the checkout-only `automation` package for repository development tools.
- Run formatting checks, lint and Python tests without rewriting source
  with `make test.check`. Combine `TEST_FILES` and `TEST_TARGETS` or use
  either selector independently.
- Run selected unittest files, modules, classes or methods with
  `make test.python TEST_TARGETS=...`.
- Limit `make test.format` and `make test.lint` to selected files or
  directories with `TEST_FILES`. Paths are literal, including `@list`, `-`
  and names containing dollar signs.
- Add the [stepwise-development Codex skill](../../.agents/skills/stepwise-development/SKILL.md)
  to plan GitHub issues, verify one step at a time and pause for review.
  Local progress records, verification logs and commit drafts let contributors
  resume work in a new conversation.
- Add a Python style check that reports ternary expressions outside
  comprehensions and generator expressions by file, line, and column.

### Changed

- Check saved stepwise commit drafts against the initiating prompt,
  recorded attribution and intended version change before review.
- Use the read-only context report for routine stepwise continuation.
  Keep manual checks for older revisions and reuse equivalent observations.
- Check intervening commits and outstanding edits from the last confirmed
  checkout when resuming stepwise work. Keep the original issue baseline
  for final review.
- Reuse confirmed context when continuing a stepwise issue. Check the
  checkout and relevant records first, and recover interrupted work before
  advancing to a later step.
- Prepare candidates and integrate production on clean, named branches.
  Local developers select branches and handle recovery. Preparation keeps
  the generated commit checked out, and each local integration command
  handles one destination. CI sets up all eligible branches explicitly.
- Share GitHub API access and pull request publication across repository
  tools. Check all pages for same-repository matches and preserve existing
  descriptions when recovering a pull request.
- Use one Git push helper for data refreshes, release candidates, integration
  branches and merges. Keep candidate pushes pinned to the validated commit
  and publish release tags atomically with their branch.
- Share Git commands and repository queries across release and pull request
  automation. Preserve whitespace in Git output and redact credentials from
  remote diagnostics.
- Move automation tests from `src/tests/` to `src/automation/tests/`.
  Select them by their new paths or by dotted names under `automation.tests`.
- Run release and pull request commands as `automation.release` and
  `automation.pull_request` modules through the existing Make targets.
- Reuse successful stepwise checks when inputs, environment and required
  coverage match. Cite the original evidence and run final checks afresh.
- Group related edits and checks around one review decision in stepwise
  plans. Define shared checks once and reference them from each relevant step.
- Plan verification by affected paths, tests and consumers in the
  stepwise-development skill. Consult the [scope examples](../../.agents/skills/stepwise-development/references/examples.markdown#verification-scopes)
  when choosing selectors. Keep CI and final checks unfiltered.
- Group development and delivery changes here so package release notes
  focus on library users. Apply the same rules when generating entries
  from commit history.
- Load stepwise development guidance by action and stop after setup when
  leaving Plan Mode. Summarize check results at review checkpoints and
  keep complete sanitized output for each attempt in the local step log.
- Keep `make test.lint` from rewriting source when Ruff autofixes are enabled.
- Use explicit conditionals throughout the library, data refresh tools,
  release automation, and tests. Document the exceptions for comprehensions
  and generator expressions in `AGENTS.md`.

### Fixed

- Configure a commit identity in each temporary Git checkout so the checkout
  tests run on CI workers without a Git user name or email.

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
