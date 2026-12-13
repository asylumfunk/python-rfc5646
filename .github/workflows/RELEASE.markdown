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
    - `make publish.pypi RELEASE_TAG=v0.1.0`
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
`make publish.pypi RELEASE_TAG=v0.1.0 PUBLISH_CHECK_ONLY=0` from the tagged
commit. Use `TWINE_USERNAME=__token__` and supply the PyPI token through
Twine's password prompt, keyring, or `TWINE_PASSWORD`. Coordinate manual
uploads with the tag workflow so only one publisher uploads the artifacts.

If PyPI accepts only one file, check the release's file list and upload
only the missing checked artifact with Twine. For a failed GitHub Release
job, rerun that job. After a manual or partial upload, create the GitHub
Release with `gh release create v0.1.0 --verify-tag --generate-notes`
once both files are on PyPI and the tag is on GitHub.
