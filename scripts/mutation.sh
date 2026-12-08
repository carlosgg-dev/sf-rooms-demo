#!/bin/sh
# Mutation gate. mutmut exits 0 even when mutants survive, so this reads its results.
# Usage: mutation.sh changed   the modules of src/ in CHANGED_FILES
#        mutation.sh all       the whole project
set -u

rm -rf mutants

if [ "${1:-}" = changed ]; then
  modules=$(printf '%s\n' "${CHANGED_FILES:-}" |
    sed -n 's#^src/\(rooms_api/.*\)\.py$#\1#p' | sed 's#/__init__$##; s#/#.#g')
  if [ -z "$modules" ]; then
    echo "no source file changed"
    exit 0
  fi
  set -- $(printf '%s.*\n' $modules)
elif [ "${1:-}" = all ]; then
  set --
else
  echo "usage: mutation.sh changed|all" >&2
  exit 2
fi

uv run mutmut run "$@" >/dev/null 2>mutmut-run.log || { cat mutmut-run.log; exit 1; }
rm -f mutmut-run.log

# Every selected mutant must be killed; a timeout counts as killed.
not_killed=$(uv run mutmut results --all true 2>/dev/null | awk -v selected="$*" '
  {
    name = $1; sub(/:$/, "", name); status = $2
    if (selected != "") {
      wanted = 0
      n = split(selected, patterns, " ")
      for (i = 1; i <= n; i++) {
        prefix = substr(patterns[i], 1, length(patterns[i]) - 1)
        if (index(name, prefix) == 1) wanted = 1
      }
      if (!wanted) next
    }
    if (status != "killed" && status != "timeout") print
  }')

if [ -n "$not_killed" ]; then
  printf '%s\n' "$not_killed"
  echo "inspect one with: uv run mutmut show <name>"
  exit 1
fi
