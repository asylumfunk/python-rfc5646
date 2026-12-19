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

## Automated Releases

1. Update `[project].version` in `pyproject.toml` and run tests.
    - `make test`.
2. Commit the version change and create a matching tag.
    - `git tag -a v0.1.0 -m 'Release v0.1.0'`.
3. Build and check both distributions.
    - `make release.pypi RELEASE_TAG=v0.1.0`
    - To rehearse the upload, pass those files to `twine` using a
      TestPyPI token.
        - `python -m twine upload --repository testpypi`
4. Install each archive in a fresh virtual environment outside the
   checkout.
5. Push the release tag. The workflow uploads to PyPI
   and then creates a GitHub Release with generated notes.
    - `git push origin v0.1.0`

## Manual Releases

For a manual PyPI upload, run
`make release.pypi RELEASE_TAG=v0.1.0 PUBLISH_CHECK_ONLY=0` from the tagged
commit. Use `TWINE_USERNAME=__token__` and supply the PyPI token through
Twine's password prompt, keyring, or `TWINE_PASSWORD`. Coordinate manual
uploads with the tag workflow so only one publisher uploads the artifacts.

If PyPI accepts only one file, check the release's file list and upload
only the missing checked artifact with Twine. For a failed GitHub Release
job, rerun that job. After a manual or partial upload, create the GitHub
Release with `gh release create v0.1.0 --verify-tag --generate-notes`
once both files are on PyPI and the tag is on GitHub.

## Release candidate preparation

- Run `make release.candidate` from the repository root after committing the
  candidate's source changes.
    - Use `make release.candidate VERSION_BUMP=major` (or `minor` or `patch`) to
      override automatic calculation.
- Run `make release.number` to calculate the next version without
  modifying files.
    - Use `make release.number VERSION_BUMP=minor` (or `major` or
      `patch`) to select an explicit increment, and
      `VERSION_ARGS='--ref main'` to calculate from a different Git ref.

After `make venv.install`, individual operations are available through
`.venv/bin/python -B src/release.py` with the following subcommands:

- `bump [mode] [--ref REF]`
- `change VERSION`
- `log VERSION`
- `make [mode] [--minimum-version VERSION]`
- `publish` (uses `RELEASE_TAG` and `PUBLISH_CHECK_ONLY`)

Automatic calculation scans every reachable commit after the highest stable
release tag, using major for breaking changes, minor for features, and patch
for fixes. Other commits leave the version unchanged.

- The candidate preparation workflow runs daily and can be dispatched
  manually.
    - It maintains a pull request on `build/release-candidate`,
      preserving a higher pending version.
    - To use the same two steps locally, run:
        - `make release.candidate`, then
        - `make release.candidate.pr BASE_BRANCH=main GH_REPO=asylumfunk/python-rfc5646`.
- Enable Actions to create pull requests in repository settings.
- Review the candidate's changelog date before merging and tagging the
  release.
- Validated distributions are written under `var/release/`.
- If preparation fails, correct the error and rerun the command; version
  and changelog edits are restored.

## Rocket merges

Configure a repository Actions secret named `MERGE_TOKEN` with a personal
access token authorized to push to the default branch (including workflow
changes). A token other than the built-in Actions token allows the push to
trigger other workflows.

A maintainer with write access can post a comment containing only 🚀 or
`:rocket:`, with optional whitespace, on an open, non-draft PR targeting the default branch.
Matching successful or running test runs are reused. Otherwise, the full
test matrix runs against the proposed merge. Failed tests or changed
revisions prevent the merge. After resolving the problem, post a new rocket
comment. GitHub may create a skipped workflow run for other issue comments.

The merge commit author is the user who posted the rocket comment.
The committer is the owner of `MERGE_TOKEN`.
Both are identified by their GitHub usernames and ID-based noreply email
addresses.
