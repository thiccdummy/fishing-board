#!/usr/bin/env bash
# Backstop for GitHub's best-effort scheduler: refresh the board from this
# machine and push it. Safe to run by hand; skips instead of clobbering work.
#
#   bash scripts/local_refresh.sh
#
set -euo pipefail

cd "$(dirname "$0")/.."

# Never touch a working tree with unsaved work.
if [ -n "$(git status --porcelain)" ]; then
  echo "working tree has changes — skipping so nothing is overwritten"
  exit 0
fi

git fetch --quiet origin main

if [ -n "$(git log origin/main..HEAD --oneline)" ]; then
  echo "local commits are not pushed — skipping"
  exit 0
fi

git reset --hard --quiet origin/main

python3 scripts/refresh.py
python3 scripts/build_single.py

git add assets/data.js data/latest.json data/history.jsonl dist/
if git diff --cached --quiet; then
  echo "no price change"
  exit 0
fi

git -c user.name="Hench 4 Life refresh" \
    -c user.email="thiccdummy@users.noreply.github.com" \
    commit -m "chore: refresh prices $(date -u +%Y-%m-%dT%H:%MZ) (local)"

# A scheduled run may land in the same minute; rebase once or twice before giving up.
for _ in 1 2 3; do
  if git push --quiet origin main; then
    echo "pushed"
    exit 0
  fi
  git pull --rebase --quiet origin main || { git rebase --abort 2>/dev/null || true; exit 1; }
done

echo "could not push after 3 attempts" >&2
exit 1
