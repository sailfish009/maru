#!/usr/bin/env bash
# maru_v0.0001 — self-host fixed point check using runtime/seed/maru-seed.
# image0 = seed 로 빌드, image1..3 = 직전 이미지로 self 빌드. .ll 이 고정점에 도달해야 한다.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SEED="${SEED:-$ROOT/runtime/seed/maru-seed}"
GENS="${GENS:-3}"
[[ -x "$SEED" ]] || { echo "missing seed: $SEED" >&2; exit 1; }
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
cp -a "$ROOT/src/maru" "$WORK/maru"
cd "$WORK/maru"
echo "[image0] from seed $(basename "$SEED")"
bash tools-for-build/build-compiler-image.sh "$SEED" "$WORK/image0" > "$WORK/log0.txt" 2>&1 || { echo "image0 build FAILED"; tail -5 "$WORK/log0.txt"; exit 1; }
prev=0
for n in $(seq 1 "$GENS"); do
  echo "[image$n] self"
  bash tools-for-build/build-compiler-image.sh --self "$WORK/image$prev" "$WORK/image$n" > "$WORK/log$n.txt" 2>&1 || { echo "image$n build FAILED"; tail -5 "$WORK/log$n.txt"; exit 1; }
  if cmp -s "$WORK/image$prev.ll" "$WORK/image$n.ll"; then
    echo "  fixed point reached at image$n (.ll identical to image$prev)"
    echo "PASS: self-host fixed point at generation $n"
    exit 0
  fi
  prev=$n
done
echo "FAIL: no fixed point within $GENS generations"
cmp "$WORK/image$((GENS-1)).ll" "$WORK/image$GENS.ll" | head -2
exit 1
