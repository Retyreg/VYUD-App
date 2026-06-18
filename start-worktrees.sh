#!/usr/bin/env bash
# Bootstrap two parallel git worktrees for VYUD Publisher multi-agent dev.
# Lane A = backend (backend/, migrations/), Lane B = frontend (frontend~/).
# Run from the repo root (VYUD-AI-Scheduler). Idempotent: re-running is safe.
#
#   ./start-worktrees.sh          # create/refresh both worktrees
#   ./start-worktrees.sh clean    # remove both worktrees (branches kept)
set -euo pipefail

BASE_BRANCH="feature/automation"
BACKEND_BRANCH="feat/credits-backend"
FRONTEND_BRANCH="feat/credits-frontend"
BACKEND_DIR="../vyud-backend"
FRONTEND_DIR="../vyud-frontend"

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  echo "Run this from inside the VYUD-AI-Scheduler git repo." >&2
  exit 1
fi

if [[ "${1:-}" == "clean" ]]; then
  git worktree remove --force "$BACKEND_DIR"  2>/dev/null || true
  git worktree remove --force "$FRONTEND_DIR" 2>/dev/null || true
  git worktree prune
  echo "Removed worktrees (branches kept: $BACKEND_BRANCH, $FRONTEND_BRANCH)."
  exit 0
fi

echo "Updating $BASE_BRANCH ..."
git fetch origin "$BASE_BRANCH" --quiet || true

create_lane() {
  local dir="$1" branch="$2"
  if git worktree list --porcelain | grep -q "worktree $(cd "$(dirname "$dir")" && pwd)/$(basename "$dir")"; then
    echo "Worktree $dir already exists — skipping."
    return
  fi
  if git show-ref --verify --quiet "refs/heads/$branch"; then
    git worktree add "$dir" "$branch"
  else
    git worktree add "$dir" -b "$branch" "$BASE_BRANCH"
  fi
  echo "Ready: $dir  ($branch)"
}

create_lane "$BACKEND_DIR"  "$BACKEND_BRANCH"
create_lane "$FRONTEND_DIR" "$FRONTEND_BRANCH"

cat <<EOF

Done. Two lanes are ready (each inherits CLAUDE.md + .claude/agents from $BASE_BRANCH).

Open two terminals:

  # Lane A — backend  (use the backend-fastapi agent; Prompts 2 -> 3 -> 6)
  cd $BACKEND_DIR && claude

  # Lane B — frontend (use the frontend-svelte agent; Prompts 4 -> 5)
  cd $FRONTEND_DIR && claude

On Max 5x keep it to these two lanes at once. When a lane is done:
  git push -u origin <branch>   # open a PR, review, merge
  ./start-worktrees.sh clean    # tidy up worktrees

Reminder: run the Supabase migration and the Telegram setWebhook step yourself —
agents prepare them but never touch prod.
EOF
