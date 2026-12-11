#!/bin/sh
# local_actions.sh: GHA-PIN-06, every uses: ./PATH names code that git tracks. Observed 2026-12-11: red on a uses: ./missing, quiet on the committed action.
# Usage: sh local_actions.sh [FILE ...]   (no argument: every tracked workflow and action.yml; run it from the repository root)
#        sh local_actions.sh --self-test  (builds a throwaway git repository from the fixtures; needs git, no network)
# PATH counts as tracked when the index holds PATH/action.yml or PATH/action.yaml, or PATH itself when it ends in .yml or .yaml (a local reusable workflow).
# A bare uses: ./ names the root action. A PATH with $ or { in it is skipped: read it by hand.
# Prints FILE:LINE: uses ./PATH names no tracked action or workflow.
# Exit: 0 clean, 1 findings, 2 usage or no git work tree ("did not run: ..."). POSIX sh and awk.
set -f
case ${1:-} in -h|--help) sed -n '2,8p' "$0"; exit 0;; esac
here=$(cd "$(dirname "$0")" && pwd)

# refs FILE...: prints  FILE <tab> LINE <tab> PATH  for each uses: ./PATH
refs() {
  awk '/^[[:space:]]*#/ { next }
    match($0, /uses:[[:space:]]*["'"'"']?\.\/[^[:space:]"'"'"'@]*/) {
      m = substr($0, RSTART, RLENGTH); sub(/^uses:[[:space:]]*["'"'"']?\.\//, "", m)
      if (m !~ /[$({]/) printf "%s\t%d\t%s\n", FILENAME, FNR, m
    }' "$@"
}

# check_files FILE...: prints one line per finding; run it inside the work tree
check_files() {
  tab=$(printf '\t')
  refs "$@" | while IFS="$tab" read -r file line p; do
    p=${p%/}
    case $p in
      '') hit=$(GIT_LITERAL_PATHSPECS=1 git ls-files -- action.yml action.yaml) ;;
      *.yml | *.yaml) hit=$(GIT_LITERAL_PATHSPECS=1 git ls-files -- "$p") ;;
      *) hit=$(GIT_LITERAL_PATHSPECS=1 git ls-files -- "$p/action.yml" "$p/action.yaml") ;;
    esac
    [ -n "$hit" ] || echo "$file:$line: uses ./$p names no tracked action or workflow"
  done
}

in_tree() { git rev-parse --is-inside-work-tree >/dev/null 2>&1; }

if [ "${1:-}" = "--self-test" ]; then
  command -v git >/dev/null 2>&1 || { echo "did not run: git absent"; exit 2; }
  tmp=$(mktemp -d) || { echo "did not run: no temporary directory"; exit 2; }
  trap 'rm -rf "$tmp"' EXIT INT TERM
  for side in bad good; do
    mkdir "$tmp/$side"
    cp -R "$here/fixtures/local_actions/$side/." "$tmp/$side/"
    (cd "$tmp/$side" && git init -q . && git add -A) || { echo "did not run: git init failed"; exit 2; }
  done
  out=$(cd "$tmp/bad" && check_files workflow.yml)
  [ "$out" = "$(cat "$here/fixtures/local_actions/bad.expected")" ] || { echo "self-test FAIL: bad output differs from bad.expected"; printf '%s\n' "$out"; exit 1; }
  out=$(cd "$tmp/good" && check_files workflow.yml actions/setup/action.yml)
  [ -z "$out" ] || { echo "self-test FAIL: good is not silent"; printf '%s\n' "$out"; exit 1; }
  out=$(cd "$tmp/good" && check_files "$here/fixtures/local_actions/dynamic/workflow.yml")
  [ -z "$out" ] || { echo "self-test FAIL: a uses: path with \${{ }} is not skipped"; printf '%s\n' "$out"; exit 1; }
  echo "self-test ok: local_actions.sh"
  exit 0
fi

if ! { command -v git >/dev/null 2>&1 && in_tree; }; then echo "did not run: not inside a git work tree"; exit 2; fi
if [ "$#" -eq 0 ]; then
  files=$(git ls-files -z --cached --others --exclude-standard -- ':(glob).github/workflow[s]/*.yml' ':(glob).github/workflow[s]/*.yaml' ':(glob)**/action.yml' ':(glob)**/action.yaml' ':(exclude,glob)**/checks/fixtures/**' | tr '\0' '\n')
  [ -n "$files" ] || { echo "canary: no workflow or action.yml listed"; exit 0; }
  IFS='
'
  # shellcheck disable=SC2086
  set -- $files
fi
out=$(check_files "$@")
[ -z "$out" ] || { printf '%s\n' "$out"; exit 1; }
exit 0
