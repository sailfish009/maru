#!/usr/bin/env bash
# maru_v0.0001 — rebuild socket-enabled Maru compiler-source image.
# 필수: 일반 시드(runtime/seed/maru-seed). 현재 maru-compiler를 시드로 쓰면 자체 임베디드
# 소스가 디스크 패치를 가려 IR이 바뀌지 않는다(0.0069 build.sh 주석이 같은 이유를 적고 있다).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SEED="${SEED:-$ROOT/runtime/seed/maru-seed}"
OUT="${1:-$ROOT/runtime/maru-socket}"
[[ -x "$SEED" ]] || { echo "missing seed: $SEED" >&2; exit 1; }
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
cp -a "$ROOT/src/maru" "$WORK/maru"
cd "$WORK/maru"
bash tools-for-build/build-compiler-image.sh "$SEED" "$OUT"
echo "BUILT $OUT"
