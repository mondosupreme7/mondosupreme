#!/usr/bin/env bash
# Commit staged job outputs and push them to origin/main.
#
# Usage:
#   scripts/commit_and_push.sh "commit message" ["unchanged log line"]
#
# The caller stages this job's files first. This script commits those staged
# paths, stashes any leftover working-tree changes, then rebases onto the
# remote branch. A rebase conflict is aborted, the tree is reset to the
# remote branch, this job's output files are restored, and the push is
# retried once. A second failure exits 1 with a log line. Nothing staged
# exits 0.
set -euo pipefail

MESSAGE="${1:-}"
UNCHANGED="${2:-Nothing to commit.}"
REMOTE="${COMMIT_PUSH_REMOTE:-origin}"
BRANCH="${COMMIT_PUSH_BRANCH:-main}"
IDENTITY_NAME="mondosupreme-data-bot[bot]"
IDENTITY_EMAIL="367684800+mondosupreme-data-bot[bot]@users.noreply.github.com"

if [ -z "$MESSAGE" ]; then
  echo "commit_and_push: missing commit message." >&2
  exit 2
fi

git config user.name "$IDENTITY_NAME"
git config user.email "$IDENTITY_EMAIL"

mark_changed() {
  if [ -n "${GITHUB_OUTPUT:-}" ]; then
    echo "changed=$1" >> "$GITHUB_OUTPUT"
  fi
}

if git diff --cached --quiet; then
  echo "$UNCHANGED"
  mark_changed false
  exit 0
fi

SAVE="$(mktemp -d)"
PATHS_FILE="$SAVE/.paths"
DELETED_FILE="$SAVE/.deleted"
STASHED=0
trap 'rm -rf "$SAVE"' EXIT

save_outputs() {
  : > "$PATHS_FILE"
  : > "$DELETED_FILE"
  local path
  while IFS= read -r -d '' path; do
    printf '%s\0' "$path" >> "$PATHS_FILE"
    if [ -e "$path" ] || [ -L "$path" ]; then
      mkdir -p "$SAVE/$(dirname "$path")"
      cp -a "$path" "$SAVE/$path"
    else
      printf '%s\0' "$path" >> "$DELETED_FILE"
    fi
  done < <(git diff --cached --name-only -z)
}

restore_outputs() {
  local path
  if [ -s "$DELETED_FILE" ]; then
    while IFS= read -r -d '' path; do
      rm -f "$path"
      git add -u -- "$path" || true
    done < "$DELETED_FILE"
  fi
  if [ -s "$PATHS_FILE" ]; then
    while IFS= read -r -d '' path; do
      if [ -e "$SAVE/$path" ] || [ -L "$SAVE/$path" ]; then
        mkdir -p "$(dirname "$path")"
        cp -a "$SAVE/$path" "$path"
        git add -- "$path"
      fi
    done < "$PATHS_FILE"
  fi
}

stash_unrelated() {
  if git diff --quiet && git diff --cached --quiet && [ -z "$(git ls-files --others --exclude-standard)" ]; then
    return 0
  fi
  git stash push -u -m "commit_and_push unrelated" >/dev/null
  STASHED=1
}

restore_stash() {
  if [ "$STASHED" -eq 1 ]; then
    git stash pop >/dev/null || echo "commit_and_push: stash pop failed; unrelated files were left in the stash."
    STASHED=0
  fi
}

abort_rebase() {
  if [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]; then
    git rebase --abort || true
  fi
}

commit_staged() {
  if git diff --cached --quiet; then
    return 1
  fi
  git commit -m "$MESSAGE"
}

rebase_onto_remote() {
  git fetch "$REMOTE" "$BRANCH"
  git pull --rebase "$REMOTE" "$BRANCH"
}

push_head() {
  git push "$REMOTE" "HEAD:$BRANCH"
}

recover_and_retry() {
  echo "commit_and_push: rebase or push failed; resetting to ${REMOTE}/${BRANCH} and re-applying this job's outputs."
  abort_rebase
  git fetch "$REMOTE" "$BRANCH"
  git reset --hard "${REMOTE}/${BRANCH}"
  restore_outputs
  if git diff --cached --quiet && git diff --quiet; then
    echo "commit_and_push: remote already has this job's outputs."
    return 0
  fi
  if git diff --cached --quiet; then
    echo "commit_and_push: retry produced nothing to commit."
    return 1
  fi
  git commit -m "$MESSAGE"
  if ! rebase_onto_remote; then
    abort_rebase
    echo "commit_and_push: retry rebase failed."
    return 1
  fi
  if ! push_head; then
    echo "commit_and_push: retry push failed."
    return 1
  fi
  return 0
}

save_outputs
commit_staged
stash_unrelated

if rebase_onto_remote && push_head; then
  restore_stash
  mark_changed true
  exit 0
fi

if recover_and_retry; then
  restore_stash
  mark_changed true
  exit 0
fi

abort_rebase
echo "commit_and_push: failed after one retry."
exit 1
