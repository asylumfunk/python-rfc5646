#!/bin/sh
set -eu

branch=build/release-candidate
ref="refs/heads/$branch"
commit_message='build(release): prepare release candidate'
pr_title="${commit_message}"
pr_body='Nominate a release candidate.'

: "${BASE_BRANCH:?Set BASE_BRANCH to the repository default branch}"
: "${GH_REPO:?Set GH_REPO to the target repository}"

# Use the job token without persisting credentials in the checkout.
remote_git() {
    if [ "${GITHUB_ACTIONS:-}" = true ]; then
        git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"
    else
        git "$@"
    fi
}

candidate_ref() {
    remote_ref=$(remote_git ls-remote --refs origin "$ref")
    tab=$(printf '\t')
    printf '%s\n' "${remote_ref%%"$tab"*}"
}

candidate_pr() {
    gh pr list --repo "$GH_REPO" --base "$BASE_BRANCH" --head "$branch" \
        --state open --json url,isCrossRepository \
        --jq '.[] | select(.isCrossRepository == false) | .url'
}

# Preserve a higher version from an open candidate when preparing changes.
prepare() {
    previous_commit=$(candidate_ref)
    open_pr=$(candidate_pr)
    minimum_args=
    if [ -n "$open_pr" ] && [ -n "$previous_commit" ]; then
        remote_git fetch --no-tags origin "$previous_commit"
        minimum=$(git show "$previous_commit:pyproject.toml" | \
            "$PYTHON" -B -c 'import sys,tomllib; print(tomllib.loads(sys.stdin.read())["project"]["version"])')
        minimum_args="--minimum-version $minimum"
    fi
    "${MAKE:-make}" release VERSION_BUMP="${VERSION_BUMP:-auto}" VERSION_ARGS="$minimum_args"
    if [ -n "${GITHUB_OUTPUT:-}" ]; then
        printf 'previous_commit=%s\n' "$previous_commit" >> "$GITHUB_OUTPUT"
    fi
}

# Commit only the prepared release metadata, then open or update the PR.
publish() {
    if ! git diff --cached --quiet; then
        echo 'The release publisher requires an empty staging area.' >&2
        exit 1
    fi
    if git diff --quiet -- pyproject.toml CHANGELOG.markdown; then
        echo 'Release metadata is unchanged.'
        exit 0
    fi
    previous_commit=$(candidate_ref)
    if [ "${EXPECTED_RELEASE_COMMIT-$previous_commit}" != "$previous_commit" ]; then
        echo 'The candidate branch changed during preparation. Retry the workflow.' >&2
        exit 1
    fi
    open_pr=$(candidate_pr)
    git add -- pyproject.toml CHANGELOG.markdown
    if [ "${GITHUB_ACTIONS:-}" = true ]; then
        set -- -c user.name='github-actions[bot]' \
            -c user.email='41898282+github-actions[bot]@users.noreply.github.com'
    else
        set --
    fi
    git "$@" commit -m "$commit_message"
    remote_git push --force-with-lease="$ref:$previous_commit" origin "HEAD:$ref"
    if [ -z "$open_pr" ]; then
        gh pr create --repo "$GH_REPO" --base "$BASE_BRANCH" --head "$branch" \
            --title "${pr_title}" \
            --body "${pr_body}"
    else
        echo "Updated $open_pr"
    fi
}

case "${1:-}" in
    prepare) prepare ;;
    publish) publish ;;
    *) echo 'Usage: version_pr.sh prepare|publish' >&2; exit 1 ;;
esac
