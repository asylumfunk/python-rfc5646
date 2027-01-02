# Release Branching

## Setup

- Initialize both release branches from the latest published tag, substituting
  the actual tag for `v0.2.0`.

    ```sh
    git fetch origin --tags
    git branch release/stable v0.2.0
    git branch release/candidate v0.2.0
    git push origin release/stable release/candidate
    ```

- Configure the GitHub environment `pypi` and register a PyPI Trusted Publisher:
    - Project: `rfc5646`
    - Owner: `asylumfunk`
    - Repository: `python-rfc5646`
    - Workflow: `publish.yml`
    - Environment: `pypi`
    - For a new project with an available name,
      [register a pending publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/).
- Enable the Actions setting **Allow GitHub Actions to create and approve pull requests**.
- Configure the Actions secret `MERGE_TOKEN` with a personal access token
  authorized to write repository contents (including workflow changes) and PRs.
  The workflows use it for merges, release PR submission, GitHub release
  creation, and reference-data pushes and PR creation or updates.
  Its pushes and pull requests can trigger subsequent workflows.

### Repository Rules

- In GitHub Settings → Rules → Rulesets, after initializing branches and
  installing workflows:
    - Protect `release/stable` and `release/candidate` against deletion,
      non-fast-forward updates and unauthorized updates.
    - Require PRs and permit merge commits.
    - Grant the dedicated merge credential owner an always-allow bypass for
      controlled tested pushes.
    - Restrict creation of `refs/tags/v*` to the release credential and retain
      deletion and non-fast-forward tag restrictions.

## Feature Development

- Branch from `main` (for example, `feat/example`), commit changes and changelog
  entries, and submit a PR into `main`.
- Automatic version calculation examines commits since the latest reachable
  stable tag and uses the highest applicable increment:
    - Major for a conventional commit with `!:` or a `BREAKING CHANGE:` or
      `BREAKING-CHANGE:` footer.
    - Minor for `feat:` (including scoped forms).
    - Patch for `fix:` (including scoped forms).
    - No increment otherwise. Explicit bump modes are also available.
- Development continues on `main` while a frozen candidate is tested.

## Standard Release

![Standard release branching strategy](branching-standard.svg)

- Starting at `v0.2.0`, merge a feature PR into `main`.
- The daily version workflow prepares and nominates `v0.3.0`.
- Approve nomination, then promotion into unchanged production.
- Publish `v0.3.0` and approve reconciliation into `main`.
- Continue development on `main` throughout the release.

## Release with an Intervening Hotfix

![Release branching strategy with an intervening hotfix](branching-hotfix.svg)

- Nominate `v0.3.0` from `main` while production is at `v0.2.0`.
- Branch from `release/stable` as `release/hotfix/example`, commit fixes, and
  dispatch the version workflow on that branch with a patch bump.
- Approve escalation and publish `v0.2.1`.
- Approve the reconciliation into `main` and synchronization into
  `release/candidate` independently.
- Approve promotion of the synchronized `v0.3.0` candidate, publish it,
  and approve its reconciliation into `main`.

## Release Stages

| Stage | Branch Source | Branch Destination | PR Title | Merge Commit Subject |
|---|---|---|---|---|
| Development | `feat/example` | `main` | Contributor-defined | `merge(#123): feat/example` |
| Nomination | `release/prepare` | `release/candidate` | `chore(release): nominate release candidate, v0.3.0` | `merge(#124): nominate release candidate, v0.3.0` |
| Escalation | `release/hotfix/example` | `release/stable` | `chore(release): escalate release candidate, v0.2.1` | `merge(#125): escalate release candidate, v0.2.1` |
| Synchronization | `release/sync/current` | `release/candidate` | `chore(release): synchronize release candidate, v0.3.0 with v0.2.1` | `merge(#126): synchronize release candidate, v0.3.0` |
| Promotion | `release/candidate` | `release/stable` | `chore(release): promote release candidate, v0.3.0` | `merge(#127): promote release candidate, v0.3.0` |
| Reconciliation | `release/reconcile/current` | `main` | `chore(release): reconcile release candidate, v0.3.0` | `merge(#128): reconcile release candidate, v0.3.0` |

- All stages require an open, non-draft PR with an eligible branch transition.
  Release PRs must originate in the same repository.
    - A maintainer with write or admin access approves by posting only 🚀 or
      `:rocket:`, with optional surrounding whitespace.
    - CI reuses matching successful or running tests, or runs the full test
      matrix against the proposed merge. Conflicts, failed tests, changed
      revisions or a mismatch with the tested tree prevent merging. Resolve
      the problem and post a new rocket comment.
    - In CI, the merge author is the owner of `MERGE_TOKEN` and the committer
      is the approving user, using GitHub usernames and ID-based noreply addresses.
- Development merges approved changes into `main`.
- Nomination starts on `release/prepare` at the current `origin/main` revision.
  Preparation commits the version and both changelogs directly on that branch
  when a version increase is needed. It leaves `main` unchanged.
    - Preparation commits for nominations and hotfixes use
      `chore(release): prepare release candidate, vX.Y.Z`.
    - Preflight blocks while an active candidate or nomination PR exists,
      or current production has yet to be reconciled into the source.
    - Preparation validates distributions and submission checks the recorded
      source and metadata, rejects stale revisions, and pushes the exact
      prepared commit. CI rebuilds distributions from the approved PR head.
    - Release metadata must contain a stable version greater than production,
      matching entries in both changelogs without duplicate version sections, and no
      existing release tag. Preparation skips submission if no bump is needed.
- Release preparation omits empty note categories from newly dated entries
  in both changelogs.
- Escalation prepares a hotfix independently of the active candidate using
  the same preparation, validation and submission checks.
    - The hotfix must include current production and existing remote hotfix
      changes (or recover an existing generated preparation).
    - Production merge approval repeats release metadata checks.
- Synchronization and reconciliation integrate published production into an
  active candidate and `main`, respectively.
    - The production tag must match its commit, and both non-yanked
      distributions must be available on PyPI. Pending or failed verification
      defers integration.
    - The integration head must contain current production and destination
      revisions. Automation reuses the integration branches in the table
      and refreshes their PRs as revisions advance.
    - Reconciliation retains development notes unless production published
      the complete entry under the same category. Synchronization retains
      pending candidate notes. Both restore a missing Unreleased section and
      comparison link, reject duplicate version sections, and preserve
      unrelated TOML metadata.
    - Application conflicts and non-version metadata conflicts require manual
      resolution using current production and destination revisions. Automation
      preserves manual commits and requires maintainers to refresh outdated
      manual integrations. Finish or close legacy integration PRs before
      creating reusable ones.
- Promotion requires an active candidate containing current production.
  Approval validates the resulting release metadata again.
- Escalation and promotion atomically push the production merge and annotated
  version tag. The tag subject is `chore(release): vX.Y.Z`, followed by the
  matching changelog entry with underlined category headings.
    - The tag triggers PyPI publication. Successful publication enables
      documentation deployment and GitHub Release creation.
    - The GitHub Release uses the version tag (`vX.Y.Z`) as its title.
    - After GitHub Release creation, automation submits eligible integration PRs.

Candidate preparation, merge and post-publication integration jobs share the
repository-wide `release-production` concurrency group with `queue: max`.
Preflight pins revisions, and pushes use Git leases to protect against
concurrent changes.

In GitHub Actions, the preparation, merge and post-publication jobs set
`CI_RELEASE_BRANCHES=true` when submitting release PRs. This allows a fresh
runner to create the required integration branches at pinned destination
commits and process each eligible transition. For a scheduled nomination
the runner then creates `release/prepare` from the triggering main commit.
A hotfix dispatch uses the selected hotfix branch.

### Errors

- Failed API requests propagate as errors.
- Pull requests from deleted forks are ineligible for approval.

#### Required Environment Variables

| Command Type       | Required Variables |
|:-------------------|:-------------------|
| PR, all            | `GH_REPO`          |
| PR, Reference-data | `BASE_BRANCH`      |
| Merge preparation  | `GITHUB_EVENT_PATH`, `GITHUB_OUTPUT` |
| Merge publication  | `GITHUB_EVENT_PATH`, `TESTED_BASE`, `TESTED_HEAD`, `TESTED_MERGE` |
| Preflight          | `GITHUB_OUTPUT`    |

## Local Workflows

Start with the [development guide](../../README.markdown#development)
for issue review and check selection. The [verification report](verification.markdown)
compares local timings and agent guidance and records the outcomes of
[the development workflow project](https://github.com/asylumfunk/python-rfc5646/issues/114).

- Authenticate the GitHub CLI, configure Git credentials for `origin`, and
  use a full checkout with tags. Local commits use your configured Git
  identity. CI-generated commits use the MERGE_TOKEN owner. Rocket-triggered
  merges use the approving user as committer.

    ```sh
    gh auth login
    export GH_REPO=asylumfunk/python-rfc5646
    git fetch origin --tags
    make venv.install
    ```

- **Repository automation**

    The `src/automation/` package is available from the checkout and excluded
    from the published distributions. The Make targets below run the release
    and pull request modules. From the repository root, you can also calculate
    the next version or list the available pull request commands directly.

    ```sh
    PYTHONPATH=src .venv/bin/python -B -m automation.release next-version auto
    PYTHONPATH=src .venv/bin/python -B -m automation.pull_request --help
    ```

    Repository tools can import `automation.git` independently of the release
    and pull request commands. Use `run_bytes` for binary data, `read_text` for
    exact file and message contents, and `read_revision` for trimmed revision
    output. Predicate queries distinguish a negative result from a Git error.
    Pass `remote=True` for operations against `origin` to enable the CI
    credential helper in GitHub Actions and redact credentials in diagnostics.

    Use `automation.git.push_branch` to publish a branch to `origin`. Pass
    the observed remote tip as `previous` to protect against concurrent
    changes. An empty string requires the branch to be absent. Omitting
    `previous` leaves the push without a lease. The source defaults to
    `HEAD`. Candidate submission passes the validated commit as `source`.
    Supplying a tag publishes it atomically with the branch. A rejected
    push stops publication without retrying.

    Use `automation.github` for GitHub API reads and pull request publishing.
    Both branch-pair lookups and integration searches read all pages of open
    requests and exclude forks and deleted source repositories. A failed
    lookup stops publication. If creation fails, the publisher checks for
    a matching request again before reporting failure. Reusing a request
    updates its title only when necessary and preserves its description.
    Release automation decides which requests qualify for each transition.

- Develop and submit a feature PR.

    ```sh
    git switch main
    git pull --ff-only
    git switch -c feat/example
    # Edit code and changelog, then stage changes.
    git commit -m 'feat: add locale support'
    git push -u origin feat/example
    gh pr create --base main --head feat/example --fill
    ```

- Before preparation or integration, finish any pending Git operation.
  Commit your changes or stash them yourself with `git stash -u`. Staged,
  unstaged and untracked files block execution. Ignored files are allowed.
  Keep this checkout dedicated to the command while it runs.

- Create and switch branches yourself. If a branch already exists, inspect
  it with `git log` and `git diff` before deciding whether to reuse it.
  Preserve old work under a different name with `git branch -m` if you need
  to create a fresh branch. Local release commands stay on the selected branch.

- Calculate the next version, check eligibility and prepare a nomination.

    ```sh
    git switch main
    git pull --ff-only
    git switch -c release/prepare
    make release.version.next VERSION_BUMP=auto
    make release.preflight
    make release.candidate.prepare
    git log main..HEAD
    git diff main...HEAD
    make release.candidate.submit
    ```

    - Preflight reports `ready`, `recover` or `blocked`. Prepare when ready,
      submit directly when recovering, and resolve blockers before retrying.
    - To pin revisions locally, supply `EXPECTED_HEAD`, `EXPECTED_PRODUCTION`,
      `EXPECTED_BASE` and `EXPECTED_TARGET` from preflight output to both
      preparation and submission. `EXPECTED_HEAD` identifies the original
      source, even after preparation advances the local branch.
    - A failed build leaves the commit available for inspection. Retry
      preparation on the same commit to validate it without another bump.
      Submission checks the branch, prepared HEAD and remote tips against
      `var/release/prepared.json`. Re-run preparation for a stale record.
    - If PR creation fails after a push, retry submission. Recovery reuses
      the local validation record when available and rebuilds the exact
      remote commit when no record exists.

- Prepare and escalate a committed hotfix on the exact `HOTFIX_BRANCH`.

    ```sh
    git fetch origin
    git switch -c release/hotfix/example origin/release/stable
    # Edit code and changelog, then stage changes.
    git commit -m 'fix: correct locale handling'
    make release.preflight HOTFIX_BRANCH=release/hotfix/example
    make release.candidate.prepare VERSION_BUMP=patch HOTFIX_BRANCH=release/hotfix/example
    make release.candidate.submit HOTFIX_BRANCH=release/hotfix/example
    ```

    - Retry the submission command after a successful push if PR creation
      fails, using the same checkout or updated remote hotfix revision.

- Approve any eligible PR by commenting with a rocket so CI performs the
  tested merge. Substitute the actual PR number.

    ```sh
    gh pr comment 124 --body '🚀'
    ```

- Submit one eligible release PR per invocation. Fetch first and choose
  **one** branch for the transition you need.

    | Transition | Local branch setup after `git fetch origin` |
    |---|---|
    | Reconcile production into main | `git switch --no-track -c release/reconcile/current origin/main` |
    | Synchronize the candidate | `git switch --no-track -c release/sync/current origin/release/candidate` |
    | Promote a current candidate | `git switch release/candidate` and fast-forward to `origin/release/candidate` |

    ```sh
    make release.prs.submit
    ```

    - Reconciliation and synchronization merge production, commit the
      reconciled metadata and publish under the observed branch lease.
      Promotion opens a PR without a local merge.
    - After a conflict, inspect `git status`. Resolve and commit the merge
      manually, then publish the resolved branch and retry submission.
      To abandon an in-progress merge yourself, use `git merge --abort`.
      The command preserves manual commits and refuses stale inputs.
    - If PR creation failed after a push, retry from the published integration
      commit or the pinned destination. A current integration is reused.

- Validate distributions from a specific prepared revision and check tagged
  distributions from a checkout of the release tag.

    ```sh
    make release.candidate.validate RELEASE_REVISION=origin/release/prepare
    git switch --detach v0.3.0
    make release.pypi.publish RELEASE_TAG=v0.3.0
    ```

    - If publication fails, rerun the failed Actions jobs or, with valid
      PyPI credentials, retry locally from the tagged checkout.

        ```sh
        make release.pypi.publish RELEASE_TAG=v0.3.0 PUBLISH_CHECK_ONLY=0
        ```

    - Twine skips existing distributions and uploads missing ones. Other
      upload errors fail publication.

- Refresh reference data from `main` and submit the update.

    ```sh
    git switch main
    git pull --ff-only
    make refresh.data
    make refresh.data.submit BASE_BRANCH=main
    make refresh.corpus
    ```

    - Retry data submission after PR creation failures, even from a clean
      checkout. Closed refresh PRs can be recreated until changes are merged.
      Submission commands check for an existing same-repository PR after an
      ambiguous creation failure.

- Run the full test workflow or individual Python suites. CI uses
  `FORMAT_CHECK_ONLY=1`.

    ```sh
    make test
    make test FORMAT_CHECK_ONLY=1
    make test.python
    make test.python.distribution
    make test.python.automation
    ```

- Regenerate diagrams from the repository root using Graphviz.

    ```sh
    neato -n2 -Tsvg .github/workflows/branching-standard.dot -o .github/workflows/branching-standard.svg
    neato -n2 -Tsvg .github/workflows/branching-hotfix.dot -o .github/workflows/branching-hotfix.svg
    ```

## Footnotes

- [Standard release Graphviz source](branching-standard.dot).

<details>
<summary>Standard release Mermaid graph</summary>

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

- [Release with an intervening hotfix Graphviz source](branching-hotfix.dot).
  The Mermaid graph labels successive uses of `release/reconcile/current`
  with their release stage to depict the separate PRs.

<details>
<summary>Release with an intervening hotfix Mermaid graph</summary>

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

Release preparation and reconciliation maintain the root changelog and
`.github/workflows/CHANGELOG.markdown` with synchronized versions, dates and
comparison links. Release notes and tag annotations use the root changelog
exclusively. Each changelog preserves its own manually authored notes and
falls back to commit history only when its Unreleased section is empty.

Version-bumping commits always go in the root changelog, including breaking
changes declared in subjects or footers. Among the remaining commits, the
[workflows changelog](CHANGELOG.markdown) covers development and delivery
work with type `ci` or scope `ci`, `agents`, `skill`, `dev`, `test`, `style`,
`make` or `venv`. Matching is exact. All other commits go in the root
changelog, including component tests such as `test(whole-tag)`.
