#!/usr/bin/env bash
# GitHub Actions <-> Claude AI Co-Production Orchestrator for psxmatch v35 (Blender Cycles CPU).
# Token: env GH_TOKEN only (fine-grained PAT: Contents + Actions + Workflows read/write). Never written to files/URLs.
# Repo:  env GH_REPO (default basedmaxs/render-release).
#
# Combined 1-Command Loops (Best Practice for Claude):
#   gh_support.sh cycle <project_dir> <branch> <castsheet|stills|anim_preview|timing|props_gallery> '<extra json>'
#       -> Local audit -> push branch -> dispatch support.yml -> wait -> pull small QA pack into qa_out/<task>_<run>/
#   gh_support.sh render-qa <project_dir> <branch> "<Title>" [samples=24] [chunk=90]
#       -> Local preflight -> push -> dispatch 20-chunk render.yml -> wait -> pull qa_<run>_sheet.jpg & qa_<run>_report.txt -> print direct MP4 link
#
# Atomic Commands:
#   gh_support.sh setup | push | dispatch | wait | get | videos | link | delete-branch
set -euo pipefail
: "${GH_TOKEN:?set GH_TOKEN in the environment}"; R="${GH_REPO:-basedmaxs/render-release}"
ghauth() { printf 'header = "Authorization: Bearer %s"\n' "$GH_TOKEN"; }
git_() { GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.extraheader GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$GH_TOKEN" | base64 -w0)" git "$@"; }
api() { curl -sS -m 60 -X "$1" -K <(ghauth) -H "Accept: application/vnd.github+json" -H "Content-Type: application/json" -H "X-GitHub-Api-Version: 2022-11-28" "https://api.github.com$2" ${3:+-d "$3"}; }

do_push() {
  local P="$(cd "$1" && pwd)" BR="$2" T="$(mktemp -d)"
  git_ clone -q --depth 1 "https://github.com/$R.git" "$T/r"
  (
    cd "$T/r"
    git config user.name psxmatch-qa; git config user.email psxmatch-qa@users.noreply.github.com
    git checkout -q -B "$BR"
    git ls-files -z | grep -zv '^\.github/' | xargs -0 -r git rm -q -f 2>/dev/null || true
    (cd "$P" && tar cf - --exclude=./frames --exclude=./frames_cap --exclude=./frames_clean --exclude=./stills --exclude=./stills_fill --exclude=./local_check --exclude=./qa_out --exclude=./out --exclude=./chunks --exclude=./.github --exclude=./.git --exclude=./music --exclude=./audio/_cache --exclude=./__pycache__ .) | tar xf -
    git add -A; git commit -q -m "project $BR" || echo "nothing to commit"
    git_ push -q --force origin "$BR"
    echo "pushed $BR ($(git ls-files | wc -l) files, $(du -sh --exclude=.git . | cut -f1))"
  )
  rm -rf "$T"
}

do_dispatch() {
  local W="$1.yml" BR="$2" IN="${3:-{}}"
  api POST "/repos/$R/actions/workflows/$W/dispatches" "{\"ref\":\"$BR\",\"inputs\":$IN}"
  echo "$BR" > "${TMPDIR:-/tmp}/last_branch"
  date -u +%Y-%m-%dT%H:%M:%SZ > "${TMPDIR:-/tmp}/last_dispatch"
  echo "dispatched $W on $BR"
}

do_wait() {
  sleep 10
  local BR="$(cat "${TMPDIR:-/tmp}/last_branch" 2>/dev/null || echo main)"
  local TS="$(cat "${TMPDIR:-/tmp}/last_dispatch" 2>/dev/null || echo 1970-01-01T00:00:00Z)"
  local RID="${1:-}"
  for _ in $(seq 1 12); do
    [ -n "$RID" ] && break
    RID="$(api GET "/repos/$R/actions/runs?branch=$BR&event=workflow_dispatch&per_page=5" | python3 -c 'import sys,json;ts=sys.argv[1];r=[x for x in json.load(sys.stdin).get("workflow_runs",[]) if x["created_at"]>=ts];print(r[0]["id"] if r else "")' "$TS")"
    [ -n "$RID" ] || sleep 10
  done
  [ -n "$RID" ] || { echo "no run of $BR started after $TS" >&2; return 1; }
  echo "run $RID"
  while :; do
    local S=$(api GET "/repos/$R/actions/runs/$RID" | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d["status"],d["conclusion"])') || S="error unknown"
    echo "$(date +%T) $S"
    case "$S" in completed*) break;; esac
    sleep 20
  done
  api GET "/repos/$R/actions/runs/$RID/jobs" | python3 -c '
import sys,json
for j in json.load(sys.stdin).get("jobs",[]):
    if j["conclusion"]=="skipped": continue
    print(j["name"], j["conclusion"])
    for s in j.get("steps",[]):
        if s["conclusion"] not in ("success","skipped"): print("   FAILED STEP:", s["name"])'
  echo "$RID" > "${TMPDIR:-/tmp}/last_run"
}

do_get() {
  local SUB="$1" OUT="$2"
  case "$SUB" in *final*|videos/*) echo "refused: finished videos stay in release videos; use link command" >&2; return 2;; esac
  mkdir -p "$OUT"
  api GET "/repos/$R/releases/tags/support-out" | python3 -c "
import sys,json
for a in json.load(sys.stdin).get('assets',[]):
    if '$SUB' in a['name'] and not a['name'].endswith('.mp4'): print(a['id'], a['name'])" | while read -r id name; do
      curl -sS -L -m 600 -o "$OUT/$name" -K <(ghauth) -H "Accept: application/octet-stream" "https://api.github.com/repos/$R/releases/assets/$id" && echo "got $OUT/$name"
  done
}

cmd="${1:?command}"; shift || true
case "$cmd" in
  cycle)
    P="${1:?project dir}"; BR="${2:?branch}"; TASK="${3:?castsheet|stills|anim_preview|timing}"; EXTRA="${4:-{}}"
    if [ "$TASK" != "timing" ]; then
      (cd "$P" && python3 audit_episode.py .)
    fi
    PAYLOAD="$(python3 -c 'import json,sys; d=json.loads(sys.argv[2]); d["task"]=sys.argv[1]; print(json.dumps(d))' "$TASK" "$EXTRA")"
    do_push "$P" "$BR"
    do_dispatch support "$BR" "$PAYLOAD"
    do_wait
    RID="$(cat "${TMPDIR:-/tmp}/last_run")"
    OUT="$P/qa_out/${TASK}_${RID}"
    do_get "${TASK}_${RID}" "$OUT"
    echo "=== CLAUDE QA PACK READY: $OUT ==="
    ls -lh "$OUT" 2>/dev/null || true
    [ -f "$OUT/${TASK}_${RID}_fill.txt" ] && { echo "--- REPORT ---"; head -n 40 "$OUT/${TASK}_${RID}_fill.txt"; }
    ;;
  render-qa)
    P="${1:?project dir}"; BR="${2:?branch}"; TITLE="${3:?title}"; SAMPLES="${4:-24}"; CHUNK="${5:-90}"
    (cd "$P" && bash preflight.sh)
    do_push "$P" "$BR"
    PAYLOAD="$(python3 -c 'import json,sys; print(json.dumps({"title":sys.argv[1],"samples":sys.argv[2],"chunk":sys.argv[3]}))' "$TITLE" "$SAMPLES" "$CHUNK")"
    do_dispatch render "$BR" "$PAYLOAD"
    do_wait
    RID="$(cat "${TMPDIR:-/tmp}/last_run")"
    echo "Waiting 25s for publish.yml to upload final video & QA files..."
    sleep 25
    OUT="$P/qa_out/final_${RID}"
    do_get "qa_${RID}" "$OUT"
    echo "=== FINAL QA PACK READY: $OUT ==="
    [ -f "$OUT/qa_${RID}_report.txt" ] && cat "$OUT/qa_${RID}_report.txt"
    SLUG="$(python3 -c 'import re,sys,unicodedata; s=unicodedata.normalize("NFKD",sys.argv[1]).encode("ascii","ignore").decode().lower(); print(re.sub(r"[^a-z0-9]+","-",s).strip("-")[:60] or "video")' "$TITLE")"
    echo "DIRECT DOWNLOAD LINK: https://github.com/$R/releases/download/videos/$SLUG.mp4"
    ;;
  push) do_push "$1" "$2" ;;
  dispatch) do_dispatch "$1" "$2" "${3:-{}}" ;;
  wait) do_wait "${1:-}" ;;
  get) do_get "$1" "$2" ;;
  setup)
    K="$(cd "$(dirname "$0")/.." && pwd)"; T="$(mktemp -d)"
    git_ clone -q --depth 1 "https://github.com/$R.git" "$T/r"; cd "$T/r"
    git config user.name psxmatch-qa; git config user.email psxmatch-qa@users.noreply.github.com
    mkdir -p .github/workflows ci tools
    for w in render support publish psx_assets ci_guard; do cp "$K/ci/$w.yml" ".github/workflows/$w.yml"; done
    cp "$K/ci/install_blender.sh" "$K/ci/install_mpfb.sh" "$K/ci/plan.py" "$K/ci/needs_assets.py" ci/
    cp "$K/tools/psx_assets.py" "$K/tools/fetch_cc0_library.py" "$K/tools/fetch_rocketbox.py" "$K/tools/dna_pick.py" "$K/tools/audit_episode.py" tools/
    git add -A; git commit -q -m "psxmatch v35 Blender CPU + Claude QA workflows" || echo "workflows already up to date"
    git_ push -q origin HEAD:"$(git rev-parse --abbrev-ref HEAD)"
    api GET "/repos/$R/releases/tags/videos" | python3 -c 'import sys,json;sys.exit(0 if json.load(sys.stdin).get("tag_name")=="videos" else 1)' && echo "release videos exists" || {
      api POST "/repos/$R/releases" '{"tag_name":"videos","name":"Final videos","body":"Finished videos, one file per video.","prerelease":true,"make_latest":"false"}' >/dev/null && echo "created release videos"
    }
    ;;
  videos)
    api GET "/repos/$R/releases/tags/videos" | python3 -c "
import sys,json
d=json.load(sys.stdin)
for a in sorted(d.get('assets',[]), key=lambda a:a['created_at'], reverse=True): print(f\"{a['name']:<40} {a['size']/1e6:7.1f} MB  {a['created_at'][:10]}  https://github.com/$R/releases/download/videos/{a['name']}\")"
    ;;
  link)
    S="$(python3 -c 'import re,sys,unicodedata; s=unicodedata.normalize("NFKD",sys.argv[1]).encode("ascii","ignore").decode().lower(); print(re.sub(r"[^a-z0-9]+","-",s).strip("-")[:60] or "video")' "${1:?title}")"
    echo "https://github.com/$R/releases/download/videos/$S.mp4"
    ;;
  delete-branch) api DELETE "/repos/$R/git/refs/heads/${1:?branch}"; echo "deleted ${1}" ;;
  *) sed -n 2,14p "$0"; exit 2 ;;
esac
