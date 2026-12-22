#!/usr/bin/env bash
# Build a profiling variant (feature profiler/build true) with native PC sampler.
# Writes out/maru-socket-nprof and .ll; used by maru_v0.0016 track-2 diagnostic.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
cp -a "$ROOT/src/maru" "$WORK/maru"
cp "$ROOT/tools/native_profiler.c" "$WORK/maru/source/platforms/linux/profiler.c"
cp "$WORK/maru/tools-for-build/build-compiler-image.sh" "$WORK/maru/tools-for-build/build-profiler-image.sh"
python3 - "$WORK/maru/tools-for-build/build-profiler-image.sh" <<'PY'
import sys
p=sys.argv[1]; s=open(p).read()
s=s.replace('--define feature/profiler/build false','--define feature/profiler/build true')
old='OBJS="$WORK/array_view_join.o $WORK/maru_crypto_shim.o $WORK/maru_packed.o $WORK/maru_bearssl.o"'
new='clang -O2 -ffreestanding -fno-stack-protector -fno-builtin -mstackrealign -c "$ROOT/source/platforms/linux/profiler.c" -o "$WORK/profiler.o"\nOBJS="$WORK/array_view_join.o $WORK/maru_crypto_shim.o $WORK/maru_packed.o $WORK/maru_bearssl.o $WORK/profiler.o"'
assert old in s; open(p,'w').write(s.replace(old,new))
PY
mkdir -p "$ROOT/out"
cd "$WORK/maru"
bash tools-for-build/build-profiler-image.sh "$ROOT/runtime/seed/maru-seed" "$ROOT/out/maru-socket-nprof"
