# Release

## Initial Release

Before the first automated release:
- configure the GitHub environment `pypi`
- register a PyPI Trusted Publisher for:
    - project: `rfc5646`
    - owner: `asylumfunk`
    - repository: `python-rfc5646`
    - workflow: `publish.yml`
    - environment: `pypi`

If the package name is available and the project is new,
[register a pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).

## Release branching

Initialize `release/stable` and `release/candidate` from the latest published tag.
Use `main` for development. The daily workflow prepares a frozen nomination
on `release/prepare` and opens a PR into `release/candidate`. Approve it with a
rocket comment, then approve the promotion PR into `release/stable`.
The production merge creates the annotated tag atomically. Its subject is
`build(release): vX.Y.Z`, followed by the matching changelog entry with
underlined category headings (for example, `Added` followed by `=====`).
PyPI publication triggers documentation deployment and GitHub Release creation.
The publication workflow runs reconciliation after GitHub Release creation
to open eligible integration PRs. Reconciliation PRs and candidate synchronization
require the current
production tag to match its commit and both non-yanked distributions to
be available on PyPI. Pending or failed verification defers integration;
subsequent reconciliation retries it. Reconciliation PRs retain development notes unless
production has published the complete entry under the same changelog category.
Candidate synchronization retains pending candidate notes. Both operations restore
a missing Unreleased section and comparison link above published release history,
and reject duplicate version sections before updating metadata.
Release preparation and integration validate stable versions and preserve
unrelated TOML metadata when updating the conventional project version assignment.

For hotfixes, branch from `release/stable` using `release/hotfix/NAME`, commit the
fixes, and dispatch the version workflow on that branch with a patch bump.
The workflow prepares metadata and opens the production PR. Production changes
are integrated into active candidates through an approved synchronization PR.
Run `make release.prs.submit GH_REPO=asylumfunk/python-rfc5646` to recover missing
integration or promotion PRs. Reconciliation requires a clean working tree.
Commit local changes or run `git stash -u` before starting locally. Staged,
unstaged, and untracked changes prevent reconciliation. Ignored development files
are allowed. Automation reuses `release/sync/current` and
`release/reconcile/current`, refreshing the same PR when revisions advance.
Manual conflict-resolution commits are preserved and must be refreshed by the
maintainer if outdated. Resolve conflicts using the current production and
destination revisions. Finish or close any legacy integration PR before
creating a reusable one.

If PR creation fails after a successful push, retry the workflow or local
submission command. Nomination and hotfix retries recover the prepared remote
commit and validate distributions again when no local preparation record exists.
Use `make release.candidate.submit GH_REPO=asylumfunk/python-rfc5646` for
nomination, adding `HOTFIX_BRANCH=release/hotfix/NAME` for a hotfix.
For reference data, retry
`make refresh.data.submit BASE_BRANCH=main GH_REPO=asylumfunk/python-rfc5646`.
Pending updates can be recovered even from a clean checkout, and closed refresh
PRs can be recreated until their changes are merged. All submission commands
check for an existing same-repository PR after an ambiguous creation failure.

The diagrams illustrate successful releases. Preparation freezes a source
revision and creates one metadata commit when a version bump is needed.
The prepared commit is validated before nomination or escalation.

### Standard release

![Standard release branching strategy showing a feature PR, candidate nomination, promotion and production reconciliation](branching-standard.svg)

A feature PR containing a `feat:` commit merges into `main`, causing the
minor version bump from `v0.2.0` to `v0.3.0`. The nominated candidate can
be promoted directly after approval and testing because production has
not advanced. Feature development continues on `main` for the next release.
The production merge creates the `v0.3.0` tag atomically. After PyPI
publication, documentation deployment and GitHub Release creation can proceed.
Reconciliation creates the reconciliation PR after GitHub Release creation and
verification that the published distributions are available.

Regenerate the SVG from its [Graphviz source](branching-standard.dot).

```sh
neato -n2 -Tsvg .github/workflows/branching-standard.dot -o .github/workflows/branching-standard.svg
```

<details>
<summary>Mermaid GitGraph representation</summary>

```mermaid
gitGraph
    commit id: "Published snapshot" tag: "v0.2.0"
    branch "release/stable"
    checkout main
    branch "release/candidate"
    checkout main
    commit id: "Development"
    branch "feature/locale"
    commit id: "feat: add locale support"
    checkout main
    merge "feature/locale" id: "Feature PR for v0.3.0"
    branch "release/prepare"
    commit id: "Prepare v0.3.0"
    checkout "release/candidate"
    merge "release/prepare" id: "Nominate PR"
    checkout main
    branch "feature/next-release"
    commit id: "Feature work"
    checkout main
    merge "feature/next-release" id: "Feature PR for next release"
    checkout "release/stable"
    merge "release/candidate" id: "Promote PR" tag: "v0.3.0"
    checkout main
    commit id: "Further development"
    branch "release/reconcile/current"
    merge "release/stable" id: "Integrate promoted release"
    checkout main
    merge "release/reconcile/current" id: "Release reconciliation PR"
```

</details>

### Release with an intervening hotfix

The Mermaid graph labels successive uses of `release/reconcile/current` with
their release stage to depict the two separate PRs.

![Release branching strategy showing a feature PR before nomination, subsequent development, an intervening hotfix, candidate synchronization, promotion and production reconciliation PRs](branching-hotfix.svg)

The example starts from `v0.2.0`. A feature PR containing a `feat:` commit
merges into `main` before nomination, causing the minor bump to `v0.3.0`.
Once the candidate is frozen, another feature PR contributes to the next
release. A hotfix `v0.2.1` is published during candidate testing and integrated
into the candidate before promotion. Each production tag triggers PyPI
publication, documentation deployment, and GitHub Release creation.
Reconciliation verifies publication and opens the reconciliation and, for the
hotfix, the active candidate synchronization PR. Those integration PRs can
be approved independently. Promotion requires the synchronized candidate.

The [Graphviz source](branching-hotfix.dot) can be regenerated from the repository
root using Graphviz.

```sh
neato -n2 -Tsvg .github/workflows/branching-hotfix.dot -o .github/workflows/branching-hotfix.svg
```

<details>
<summary>Mermaid GitGraph representation</summary>

```mermaid
gitGraph
    commit id: "Published snapshot" tag: "v0.2.0"
    branch "release/stable"
    checkout main
    branch "release/candidate"
    checkout main
    commit id: "Development"
    branch "feature/locale"
    commit id: "feat: add locale support"
    checkout main
    merge "feature/locale" id: "Feature PR for v0.3.0"
    branch "release/prepare"
    commit id: "Prepare v0.3.0"
    checkout "release/candidate"
    merge "release/prepare" id: "Nominate PR"
    checkout main
    branch "feature/next-release"
    commit id: "Feature work"
    checkout main
    merge "feature/next-release" id: "Feature PR for next release"
    checkout "release/stable"
    branch "release/hotfix/example"
    commit id: "Hotfix"
    commit id: "Prepare v0.2.1"
    checkout "release/stable"
    merge "release/hotfix/example" id: "Escalate PR" tag: "v0.2.1"
    checkout main
    commit id: "More development"
    branch "release/reconcile/current (hotfix)"
    merge "release/stable" id: "Integrate hotfix into main"
    checkout main
    merge "release/reconcile/current (hotfix)" id: "Hotfix reconciliation PR"
    checkout "release/candidate"
    branch "release/sync/current"
    merge "release/stable" id: "Integrate hotfix into candidate"
    checkout "release/candidate"
    merge "release/sync/current" id: "Synchronize PR"
    checkout "release/stable"
    merge "release/candidate" id: "Promote PR" tag: "v0.3.0"
    checkout main
    commit id: "Further development"
    branch "release/reconcile/current (promotion)"
    merge "release/stable" id: "Integrate promoted release"
    checkout main
    merge "release/reconcile/current (promotion)" id: "Release reconciliation PR"
```

</details>

## Repository rules

In GitHub Settings → Rules → Rulesets, protect `release/stable` and `release/candidate`
against deletion, non-fast-forward updates and unauthorized updates. Require
pull requests and permit merge commits. Grant the dedicated merge credential
owner an always-allow bypass for controlled tested pushes. Restrict creation
of `refs/tags/v*` to the release credential and retain the existing deletion
and non-fast-forward tag restrictions. Configure these rules manually after
initializing the branches and installing the workflows. Enable Actions to
create pull requests and grant `MERGE_TOKEN` repository contents and PR write
access. Keep PyPI Trusted Publishing configured for `publish.yml`.

## Local preparation

Use `make release.version.next VERSION_BUMP=auto` to calculate a version.
For nominations, start from a checkout of `main` with an empty staging area.
Git uses your configured credentials for `origin`, and the GitHub CLI uses
your local authentication. Release metadata commits use the GitHub Actions
bot identity.

Optionally run:

```sh
make release.preflight GH_REPO=asylumfunk/python-rfc5646
```

Preflight reports `ready`, `recover`, or `blocked`. CI checks automatically
and prepares ready candidates. Locally, when ready, run:

```sh
make release.candidate.prepare GH_REPO=asylumfunk/python-rfc5646
make release.candidate.submit GH_REPO=asylumfunk/python-rfc5646
```

The PR nominates `release/prepare` into `release/candidate`. Preparation creates
and validates an isolated commit, leaving the original checkout and index intact.
Submission rejects changed source or metadata and pushes the exact recorded commit.
If PR creation fails after a successful push, rerun submission to recover the
frozen nomination. Recovery reuses the local validation record when available
and rebuilds the exact remote commit on a fresh runner.
Submission checks the version against current production, requires matching
changelog notes without duplicate sections, and rejects existing release tags.
A preparation without a version increase skips submission. Production merge
approval repeats the release metadata checks.

For a hotfix, start from a checkout of `release/hotfix/NAME` with an empty
staging area. Optionally run preflight first, then prepare and escalate:

```sh
make release.preflight HOTFIX_BRANCH=release/hotfix/NAME GH_REPO=asylumfunk/python-rfc5646
make release.candidate.prepare VERSION_BUMP=patch HOTFIX_BRANCH=release/hotfix/NAME GH_REPO=asylumfunk/python-rfc5646
make release.candidate.submit HOTFIX_BRANCH=release/hotfix/NAME GH_REPO=asylumfunk/python-rfc5646
```

The hotfix PR targets `release/stable`. Supply `HOTFIX_BRANCH` to preflight, preparation, and escalation.

Candidate preparation, release merges, and post-publication reconciliation
share the repository-wide `release-production` concurrency group with
`queue: max` so these jobs run sequentially. CI pins the checkout, production tip,
destination tip, and target tip during preflight and rejects changes before
submission. Candidate pushes use Git leases. Reconciliation checks remote
revisions and uses Git leases to protect against concurrent local operations. Nomination and hotfix approval
rebuilds distributions from the pinned PR head, and the merge job checks that
the approved revisions have not changed. If hotfix PR creation fails after a
push, rerun submission using the same checkout or the updated remote hotfix
revision. To pin local revisions across commands, supply `EXPECTED_HEAD`,
`EXPECTED_PRODUCTION`, `EXPECTED_BASE`, and `EXPECTED_TARGET` from preflight output.
Use `make release.pypi.publish RELEASE_TAG=vX.Y.Z` to check tagged distributions.
If publication fails, rerun the failed GitHub Actions jobs or repeat
`make release.pypi.publish RELEASE_TAG=vX.Y.Z PUBLISH_CHECK_ONLY=0` locally.
Twine skips distributions already present on PyPI and uploads any missing
distributions. Other upload errors still fail publication.

## Test workflow

CI runs `make test` with `FORMAT_CHECK_ONLY=1`. The Python suites can also
be run together using `make test.python`, or individually using
`make test.python.distribution` and `make test.python.automation`.

## Rocket merges

Configure a repository Actions secret named `MERGE_TOKEN` with a personal
access token authorized to push to the default branch (including workflow
changes). A token other than the built-in Actions token allows the push to
trigger other workflows.

A maintainer with write access can post a comment containing only 🚀 or
`:rocket:`, with optional whitespace, on an open, non-draft PR targeting an eligible release or development branch.
The merge workflow uses `make pr.merge.prepare` to check eligibility and
`make pr.merge` to perform the approved merge.
Matching successful or running test runs are reused. Otherwise, the full
test matrix runs against the proposed merge. Failed tests or changed
revisions prevent the merge. After resolving the problem, post a new rocket
comment. GitHub may create a skipped workflow run for other issue comments.

The merge commit author is the user who posted the rocket comment.
The committer is the owner of `MERGE_TOKEN`.
Both are identified by their GitHub usernames and ID-based noreply email
addresses.
