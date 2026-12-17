#!/bin/sh
set -eu

snapshot_dir=src/rfc5646/data/
license_table=LICENSES/README.markdown
branch=chore/data/refresh
ref="refs/heads/$branch"
commit_message='chore(data): refresh reference data'
pr_title="${commit_message}"
# shellcheck disable=SC2016
pr_body='Update tracked reference snapshots and licensing metadata using `make refresh.data`.'

if ! git diff --cached --quiet; then
    echo 'The snapshot publisher requires an empty staging area.' >&2
    exit 1
fi

git add -u -- "$snapshot_dir" "$license_table"
if git diff --cached --quiet; then
    echo 'Tracked snapshots and licensing metadata are unchanged.'
    exit 0
fi

: "${BASE_BRANCH:?Set BASE_BRANCH to the repository default branch}"
: "${GH_REPO:?Set GH_REPO to the target repository}"

# Use the job token for remote Git operations without persisting credentials.
remote_git() {
    if [ "${GITHUB_ACTIONS:-}" = true ]; then
        git -c credential.helper= -c 'credential.helper=!gh auth git-credential' "$@"
    else
        git "$@"
    fi
}
remote_ref=$(remote_git ls-remote --refs origin "$ref")
tab=$(printf '\t')
previous_commit=${remote_ref%%"$tab"*}
open_pr=$(gh pr list --repo "$GH_REPO" --base "$BASE_BRANCH" --head "$branch" \
    --state open --json url,isCrossRepository \
    --jq '.[] | select(.isCrossRepository == false) | .url')

if [ -n "$open_pr" ] && [ -n "$previous_commit" ]; then
    remote_git fetch --no-tags --depth=1 origin "$previous_commit"
    if git diff --cached --quiet "$previous_commit" -- "$snapshot_dir" "$license_table"; then
        git restore --staged -- "$snapshot_dir" "$license_table"
        echo "The open refresh pull request already contains these changes: $open_pr"
        exit 0
    fi
fi

if [ "${GITHUB_ACTIONS:-}" = true ]; then
    set -- -c user.name='github-actions[bot]' \
        -c user.email='41898282+github-actions[bot]@users.noreply.github.com'
else
    set --
fi
git "$@" commit -m "${commit_message}"
remote_git push --force-with-lease="$ref:$previous_commit" origin "HEAD:$ref"

if [ -z "$open_pr" ]; then
    gh pr create --repo "$GH_REPO" --base "$BASE_BRANCH" --head "$branch" \
        --title "${pr_title}" \
        --body "${pr_body}"
else
    echo "Updated $open_pr"
fi
