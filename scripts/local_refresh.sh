#!/usr/bin/env bash
# Self-managing refresh for the Hench 4 Life board.
#
# Usually started by fishing-board-refresh.timer every 30 minutes, and safe to run
# by hand. It does the whole loop and then checks its own work:
#
#   scrape → build → commit → push → watch the Actions run → confirm the live
#   page actually serves the new snapshot, re-triggering the deploy if it failed.
#
# No tokens anywhere: it pushes over the existing SSH key and reads the public
# Actions API. It refuses to touch a working tree with unsaved or unpushed work.
#
#   bash scripts/local_refresh.sh
#
set -uo pipefail

REPO="thiccdummy/guild-profit-board"
SITE="https://thiccdummy.github.io/guild-profit-board"
STATE="${XDG_STATE_HOME:-$HOME/.local/state}/hench4life"
LOG="$STATE/refresh.log"
MAX_LOG=$((1024 * 1024))

cd "$(dirname "$0")/.." || exit 1
mkdir -p "$STATE"

# Don't run two copies at once (timer + a curious human, say).
exec 9>"$STATE/lock"
if ! flock -n 9; then
  echo "another refresh is already running — skipping"
  exit 0
fi

# Keep the log bounded, then send the full transcript there while the one-line
# summaries still reach the journal (fd 3 is the original stdout).
if [ -f "$LOG" ] && [ "$(stat -c%s "$LOG" 2>/dev/null || echo 0)" -gt "$MAX_LOG" ]; then
  tail -c 200000 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"
fi
exec 3>&1
exec >>"$LOG" 2>&1

say() {
  local line
  line=$(printf '[%s] %s' "$(date -u +%H:%M:%SZ)" "$*")
  printf '%s\n' "$line" >&3    # journal / terminal
  printf '%s\n' "$line"         # log file
}

say "=== refresh start ==="

# Never overwrite edits or rewrite history. Skipping is the safe answer; the
# next cycle (or a push from the owner) picks it up.
if [ -n "$(git status --porcelain)" ]; then
  say "working tree has changes — skipping so nothing is overwritten"
  exit 0
fi
if ! git fetch --quiet origin main; then
  say "could not reach GitHub — will try again next cycle"
  exit 1
fi
if [ -n "$(git log origin/main..HEAD --oneline)" ]; then
  say "unpushed local commits — skipping"
  exit 0
fi
base=$(git rev-parse origin/main)
git reset --hard --quiet origin/main

# 1. Scrape. A source hiccup is worth retrying before giving up for this cycle.
#    --min-age 14: the full ~1,239-page scan takes several minutes, so the other
#    path's mid-window check is only ~6 minutes after the fresh snapshot and
#    skips, while this timer's next slot is ~21 minutes after it and runs. That
#    keeps the 30-minute cadence without both paths scraping the same window.
attempt=1
while ! python3 scripts/refresh.py --min-age 14; do
  if [ "$attempt" -ge 3 ]; then
    say "refresh failed on 3 attempts — keeping the last good snapshot live"
    exit 1
  fi
  attempt=$((attempt + 1))
  say "refresh failed; attempt $attempt in $((attempt * 60))s"
  sleep $((attempt * 60))
done

python3 scripts/build_single.py || { say "build failed — nothing pushed"; exit 1; }

git add -A assets/data.js data dist
if git diff --cached --quiet; then
  say "snapshot unchanged — nothing to publish"
else
  git -c user.name="Hench 4 Life refresh" \
      -c user.email="thiccdummy@users.noreply.github.com" \
      commit -q -m "chore: refresh prices $(date -u +%Y-%m-%dT%H:%MZ) (local)"

  pushed=no
  for _ in 1 2 3; do
    if git push --quiet origin main; then pushed=yes; break; fi

    say "push rejected; reconciling with origin"
    git fetch --quiet origin main || continue

    # Absorb only data/dist moves. If the owner changed code while we were
    # scraping, leave their work alone and try again next cycle.
    others=$(git diff --name-only "$base" origin/main | grep -vE '^(assets/data\.js|data/|dist/)' || true)
    if [ -n "$others" ]; then
      say "origin has new code ($(echo "$others" | tr '\n' ' ')) — deferring this snapshot"
      git reset --hard --quiet origin/main
      exit 0
    fi

    # Rebase by rebuilding: our snapshot replaces theirs wholesale, and the
    # shareable files are regenerated from the sources we just scraped.
    git reset --soft --quiet origin/main
    python3 scripts/build_single.py >/dev/null
    git add -A assets/data.js data dist
    git -c user.name="Hench 4 Life refresh" \
        -c user.email="thiccdummy@users.noreply.github.com" \
        commit -q -m "chore: refresh prices $(date -u +%Y-%m-%dT%H:%MZ) (local)"
    base=$(git rev-parse origin/main)
  done

  if [ "$pushed" != yes ]; then
    say "could not push after 3 attempts — will try again next cycle"
    exit 1
  fi
  say "pushed $(git rev-parse --short HEAD)"
fi

sha=$(git rev-parse HEAD)
expected=$(python3 -c 'import json; print(json.load(open("data/latest.json"))["generated"])')

# 2. Watch the run for our commit. GitHub's Pages step fails now and then even
#    when the scrape worked; the workflow retries once, this is the second net.
run_state() {
  curl -fsS --max-time 20 \
    "https://api.github.com/repos/$REPO/actions/runs?head_sha=$1&per_page=20" 2>/dev/null \
  | python3 -c '
import json, sys
try:
    runs = json.load(sys.stdin).get("workflow_runs", [])
except Exception:
    print("unknown - -"); raise SystemExit
sha = sys.argv[1]
runs = [r for r in runs if r.get("head_sha") == sha]
if not runs:
    print("none - -")
else:
    r = max(runs, key=lambda r: r["created_at"])
    print(r["status"], r.get("conclusion") or "-", r["id"])
' "$1"
}

wait_for_run() {   # wait_for_run <sha> <seconds> -> echoes "status conclusion id"
  local sha=$1 limit=$2 waited=0 status conclusion id
  while :; do
    read -r status conclusion id <<<"$(run_state "$sha")"
    if [ "$status" = completed ] || [ "$waited" -ge "$limit" ]; then
      echo "$status $conclusion $id"
      return 0
    fi
    sleep 20
    waited=$((waited + 20))
  done
}

read -r run_status run_conclusion run_id <<<"$(wait_for_run "$sha" 240)"
case "$run_status" in
  completed) say "actions run $run_id: $run_conclusion" ;;
  none)      say "GitHub has not created a run for $sha yet" ;;
  *)         say "actions run $run_id still $run_status after 4 min" ;;
esac

# 3. If the deploy failed (or GitHub never created the run), push one empty
#    commit to re-run it. Not when the API itself was unreachable — that says
#    nothing about the deploy. Rate-limited so a broken workflow cannot loop.
marker="$STATE/last-retrigger"
now=$(date +%s)
last=$(cat "$marker" 2>/dev/null || echo 0)
needs_retry=no
if [ "$run_status" = none ]; then
  needs_retry=yes
elif [ "$run_status" = completed ] && [ "$run_conclusion" != success ]; then
  needs_retry=yes
fi
if [ "$needs_retry" = yes ] && [ $((now - last)) -gt 2700 ]; then
  say "deploy did not succeed — re-triggering once"
  echo "$now" >"$marker"
  git -c user.name="Hench 4 Life refresh" \
      -c user.email="thiccdummy@users.noreply.github.com" \
      commit -q --allow-empty -m "chore: retry the Pages deploy"
  if git push --quiet origin main; then
    sha=$(git rev-parse HEAD)
    read -r run_status run_conclusion run_id <<<"$(wait_for_run "$sha" 180)"
    say "retry run $run_id: $run_status $run_conclusion"
  else
    say "retry push failed — next cycle will pick it up"
  fi
fi

# 4. Confirm the live page really moved. Pages caches for 10 minutes, so this
#    is a warning, not a failure — the next cycle still runs regardless.
live_stamp() {
  curl -fsS --max-time 20 "$SITE/assets/data.js?cb=$(date +%s)$RANDOM" 2>/dev/null \
  | python3 -c '
import json, re, sys
s = sys.stdin.read()
m = re.search(r"window\.FOREVER_DATA\s*=\s*(\{.*\});\s*$", s, re.S)
try:
    print(json.loads(m.group(1)).get("generated", ""))
except Exception:
    print("")
'
}

live=""
for _ in $(seq 1 9); do
  live=$(live_stamp)
  [ "$live" = "$expected" ] && break
  sleep 30
done
if [ "$live" = "$expected" ]; then
  say "live site is serving the new snapshot ($expected)"
else
  say "live site still at '${live:-unreachable}' (expected $expected) — next cycle will re-check"
fi

say "=== refresh done ==="
exit 0
