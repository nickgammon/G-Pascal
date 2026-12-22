#!/bin/bash
#
#  Run the Pascal and editor tests in the PC emulator.
#
#  Assembles an EMULATOR = 1 build of src/ into a temporary folder (the repo
#  is not changed), then feeds each test's keystrokes to the emulator.
#
#  Needs:
#    VASM      path to vasm6502_oldstyle   (default: vasm6502_oldstyle on PATH)
#    EMULATOR  path to the built emulator  (default: emulator on PATH)
#
#  Example:
#    VASM=~/vasm/vasm6502_oldstyle EMULATOR=~/emu/emulator tests/run_emulator_tests.sh
#
#  Test files are keystrokes typed at the G-Pascal prompt. Source entered
#  with Insert ends with a backtick (the EMULATOR build's end-of-input key).
#
#  Pascal tests (*_test.txt): compile and run a program; output lines of the
#   form "... = <value>   (expect <value>)" are checked.
#
#  Editor tests (editor_*.txt): end with a line "zzz" (an unknown command, used
#   to mark the end of the output). Every line of editor_*.expected (except
#   blank lines and # comments) must appear as a whole line of the output,
#   after any leading ": " prompts are removed.
#

set -u
VASM=${VASM:-vasm6502_oldstyle}
EMULATOR=${EMULATOR:-emulator}
TESTS=$(cd "$(dirname "$0")" && pwd)
SRC="$TESTS/../src"

EMULATOR=$(realpath "$(command -v "$EMULATOR")") || { echo "emulator not found"; exit 2; }
VASM=$(realpath "$(command -v "$VASM")") || { echo "vasm not found"; exit 2; }

BUILD=$(mktemp -d)
trap 'rm -rf "$BUILD"' EXIT

cp "$SRC"/*.asm "$SRC"/*.inc "$BUILD"/
sed -i 's/^EMULATOR = 0 /EMULATOR = 1 /' "$BUILD/gpascal.asm"
grep -q '^EMULATOR = 1 ' "$BUILD/gpascal.asm" || { echo "could not set EMULATOR = 1"; exit 2; }
( cd "$BUILD" && "$VASM" gpascal.asm -wdc02 -esc -dotdir -Fbin -o gpascal.bin > vasm.out 2>&1 ) \
  || { cat "$BUILD/vasm.out"; echo "assembly failed"; exit 2; }

failed=0

#  run one keystroke file; the emulator repeats the last input line (run) at
#  end of input until its cycle limit, so keep only the output up to the end
#  of the first run, and stop it after a short time
run_test() {
  ( cd "$BUILD" && timeout 30 "$EMULATOR" < "$1" 2>&1 | grep -v '^: Available' | sed '/Run finished/q' )
}

#  tests that print "(expect value)" lines
for t in "$TESTS"/*_test.txt; do
  out=$(run_test "$t")
  results=$(echo "$out" | grep '(expect ')
  if [ -z "$results" ]; then
    echo "FAIL $(basename "$t"): no results (compile error?)"
    echo "$out" | head -20
    failed=1
    continue
  fi
  while IFS= read -r line; do
    got=$(echo "$line" | sed -E 's/.*= *(-?[0-9]+) +\(expect.*/\1/')
    want=$(echo "$line" | sed -E 's/.*\(expect (-?[0-9]+)\).*/\1/')
    if [ "$got" = "$want" ]; then
      echo "ok   $line"
    else
      echo "FAIL $line"
      failed=1
    fi
  done <<< "$results"
done

#  mod by zero must give a run-time error, not a crash or a wrong answer
out=$(run_test "$TESTS/mod_by_zero.txt")
if echo "$out" | grep -q 'Divide by zero'; then
  echo "ok   mod by zero gives 'Divide by zero'"
else
  echo "FAIL mod by zero did not give 'Divide by zero'"
  failed=1
fi

#  editor tests: keep output up to the "zzz" unknown-command marker, remove
#   leading prompts, then look for each expected line
for t in "$TESTS"/editor_*.txt; do
  name=$(basename "$t" .txt)
  expected="$TESTS/$name.expected"
  if [ ! -f "$expected" ]; then
    echo "FAIL $name: no $name.expected file"
    failed=1
    continue
  fi
  out=$( cd "$BUILD" && timeout 30 "$EMULATOR" < "$t" 2>&1 \
         | sed '/Unknown command/q' | sed -E 's/^(: )+//' )
  ok=1
  while IFS= read -r want; do
    case "$want" in ''|'#'*) continue ;; esac
    if ! grep -qxF -- "$want" <<< "$out"; then
      echo "FAIL $name: missing line: '$want'"
      ok=0
    fi
  done < "$expected"
  if [ $ok -eq 1 ]; then
    echo "ok   $name"
  else
    failed=1
  fi
done

if [ $failed -ne 0 ]; then
  echo "FAILED"
  exit 1
fi
echo "All emulator tests passed"
