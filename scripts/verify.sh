#!/bin/sh
# Runs every quality gate of this project. Agents, CI and people run this same script.
# A gate is a command that exits non-zero when its objective is not met.
#
# Usage: verify.sh            every gate, on the changes against the main branch where a gate is
#                             incremental
#        verify.sh --final    the final verification: the gates of final_gates, on the whole project

set -u

# --- project configuration (written by init) ---

MAIN_BRANCH="main"

# Extended regexes of skipped or focused tests and of coverage or linter exclusions, one per line.
TEST_EVASION_PATTERNS='pytest\.mark\.(skip|skipif|xfail)
pytest\.(skip|xfail|importorskip)\(
unittest\.(skip|expectedFailure)
@(skip|skipif|xfail|wip)([^[:alnum:]_]|$)
pragma: no (cover|branch|mutate)
noqa
fmt: (off|skip)
type: ignore
mypy: ignore-errors
(omit|exclude|exclude_lines|exclude_also|extend-exclude|per-file-ignores|extend-ignore|ignore|ignore_errors|do_not_mutate|disable_mutation_types|mutate_only_covered_lines|collect_ignore)[[:space:]]+=
--(deselect|ignore)'

# Gates run in order: a gate may read what an earlier one produced, such as a coverage report.
# CHANGED_FILES holds the files added or modified against the main branch, one per line, for the
# incremental gates.
project_gates() {
  run_gate format 'uv run ruff format --check .'
  run_gate lint 'uv run ruff check .'
  run_gate complexity 'uv run ruff check --select C901 .'
  run_gate size 'uv run python scripts/check_size.py src'
  run_gate types 'uv run mypy'
  run_gate architecture 'uv run lint-imports'
  # unit starts the coverage data; the next test gates append to it and coverage reads it.
  run_gate unit 'rm -f .coverage .coverage.* && uv run coverage run -m pytest tests/unit'
  run_gate integration 'uv run coverage run --append -m pytest tests/integration'
  run_gate internal-errors 'uv run coverage run --append -m pytest tests/internal_errors'
  run_gate no-server-errors 'uv run coverage run --append -m pytest tests/no_server_errors'
  # Exit code 5 is "no test collected": the project has no scenario until its first issue.
  run_gate acceptance 'uv run coverage run --append -m pytest tests/acceptance; code=$?; [ $code -eq 0 ] || [ $code -eq 5 ]'
  run_gate coverage 'uv run coverage report'
  run_gate mutation './scripts/mutation.sh changed'
}

final_gates() {
  # The whole project, once per job, before the owner decides (gates.md).
  run_gate mutation './scripts/mutation.sh all'
}

# --- end project configuration ---

REQUIRED_GATES="acceptance unit"
SECRET_PATTERNS='sk-ant-[A-Za-z0-9_-]{20,}
sk-proj-[A-Za-z0-9_-]{20,}
sk_live_[A-Za-z0-9]{20,}
AKIA[0-9A-Z]{16}
gh[pousr]_[A-Za-z0-9]{30,}
github_pat_[A-Za-z0-9_]{30,}
xox[baprs]-[A-Za-z0-9-]{12,}
-----BEGIN [A-Z ]*PRIVATE KEY-----'

FAILED=0
RAN=""

pass() {
  printf 'PASS %s\n' "$1"
}

fail() {
  printf 'FAIL %s\n' "$1"
  [ -n "${2:-}" ] && printf '%s\n' "$2" | sed 's/^/     /'
  FAILED=$((FAILED + 1))
}

run_gate() {
  RAN="$RAN $1"
  output=$(sh -c "$2" 2>&1)
  if [ $? -eq 0 ]; then
    pass "$1"
  else
    fail "$1" "$(printf '%s\n' "$output" | tail -n 20)"
  fi
}

check_required_gates() {
  for gate in $REQUIRED_GATES; do
    case " $RAN " in
      *" $gate "*) ;;
      *) fail "$gate" "required gate is not configured" ;;
    esac
  done
}

# Prints "<file><TAB><text>" for each line added since the main branch, new untracked files included.
added_lines() {
  git diff -U0 --no-color "$1" | awk '
    /^\+\+\+ / { file = substr($0, 7); next }
    /^\+/ { print file "\t" substr($0, 2) }
  '
  git ls-files --others --exclude-standard | while IFS= read -r file; do
    awk -v file="$file" '{ print file "\t" $0 }' "$file"
  done
}

# Prints the files with an added line matching a pattern of $2.
files_matching() {
  tab=$(printf '\t')
  printf '%s\n' "$2" | while IFS= read -r pattern; do
    [ -n "$pattern" ] || continue
    printf '%s\n' "$1" | grep -E "$tab.*($pattern)" | cut -f 1
  done | sort -u
}

check_added_lines() {
  if ! git rev-parse --verify -q "origin/$MAIN_BRANCH" >/dev/null 2>&1; then
    printf 'SKIP no-test-evasion and no-secrets: there is no remote main branch yet\n'
    return
  fi
  lines=$(added_lines "$(git merge-base "origin/$MAIN_BRANCH" HEAD)")

  if [ -z "$TEST_EVASION_PATTERNS" ]; then
    fail no-test-evasion "TEST_EVASION_PATTERNS is empty"
  else
    # Markdown is prose, such as a decision that names a forbidden comment: it evades nothing.
    code_lines=$(printf '%s\n' "$lines" | awk -F '\t' '$1 !~ /\.md$/')
    files=$(files_matching "$code_lines" "$TEST_EVASION_PATTERNS")
    if [ -n "$files" ]; then fail no-test-evasion "$files"; else pass no-test-evasion; fi
  fi

  # Only the files are reported: printing the match would leak the secret.
  files=$(files_matching "$lines" "$SECRET_PATTERNS")
  if [ -n "$files" ]; then fail no-secrets "$files"; else pass no-secrets; fi
}

# Files added or modified against the main branch, committed or not. Empty without a remote main.
changed_files() {
  git rev-parse --verify -q "origin/$MAIN_BRANCH" >/dev/null 2>&1 || return 0
  base=$(git merge-base "origin/$MAIN_BRANCH" HEAD)
  { git diff --name-only --diff-filter=AMR "$base"; git ls-files --others --exclude-standard; } |
    sort -u
}

finish() {
  if [ "$FAILED" -gt 0 ]; then
    printf 'verify: %s gate(s) failed\n' "$FAILED"
    exit 1
  fi
  printf 'verify: OK\n'
}

CHANGED_FILES=$(changed_files)
export CHANGED_FILES

case "${1:-}" in
  --final)
    final_gates
    [ -n "$RAN" ] || printf 'SKIP final: no final gates configured\n'
    ;;
  '')
    project_gates
    check_required_gates
    check_added_lines
    ;;
  *)
    printf 'usage: verify.sh [--final]\n' >&2
    exit 2
    ;;
esac
finish
