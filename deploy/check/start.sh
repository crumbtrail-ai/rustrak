#!/bin/sh
# Starts Rustrak. In a check it says at the end which lines ran, in the folder the check names.
[ -n "$CRUMBTRAIL_FILES_RAN_DIR" ] || exec /app/rustrak
export LLVM_PROFILE_FILE=/tmp/ran-%p.profraw
/app/rustrak &
app=$!
trap 'kill -TERM $app' TERM INT
wait $app; wait $app 2>/dev/null
export LD_LIBRARY_PATH=/llvm/lib
/llvm/llvm-profdata merge -sparse -o /tmp/ran.profdata /tmp/ran-*.profraw &&
  /llvm/llvm-cov export /app/rustrak -instr-profile /tmp/ran.profdata -format lcov -skip-expansions -skip-functions > /tmp/ran.info &&
  mv /tmp/ran.info "$CRUMBTRAIL_FILES_RAN_DIR/coverage.info"
