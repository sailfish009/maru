#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SELF=false
if [[ "${1:-}" == --self ]]; then SELF=true; shift; fi
SEED="${1:-$ROOT/build/llvm-linux/x86_64-unknown-linux-gnu/eval1}"
OUT="${2:-$ROOT/build/compiler-image/maru-compiler}"
SEED="$(realpath "$SEED")"
OUT="$(realpath -m "$OUT")"
[[ -x "$SEED" ]] || { echo "Missing executable seed: $SEED" >&2; exit 1; }
command -v clang >/dev/null
if [[ "$SELF" == false ]]; then command -v python3 >/dev/null; fi
mkdir -p "$(dirname "$OUT")"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
if [[ "$SELF" == false ]]; then
  cp -a "$ROOT/source" "$WORK/source"
  cp "$ROOT/boot.l" "$WORK/boot.l"
  python3 "$ROOT/tools-for-build/embed-compiler-sources.py" "$ROOT" "$WORK"
fi
cd "$WORK"
if [[ "$SELF" == true ]]; then
  "$SEED" boot.l image/generate.l
fi
"$SEED" -O \
 --define '*host-directory*' "$WORK" --define '*slave-directory*' "$WORK" \
 --define '*compiler-backend*' llvm \
 --define target/arch x86_64 --define target/vendor unknown \
 --define target/os linux --define target/abi gnu --define target/platform linux \
 --define feature/profiler/build false \
 --define '+ld.so-path+' /lib64/ld-linux-x86-64.so.2 --define elf-emission-type '' \
 source/bootstrapping/prepare.l boot.l source/veir-ir.l source/veir-meta.l source/veir-lang.l source/peqc.l source/bootstrapping/host-ready.l \
 source/bootstrapping/early.l boot.l source/bootstrapping/late.l \
 source/platforms/load-platform.l image/eval.l \
 source/platforms/run-compiler.l "$WORK/compiler.ll"
clang -O3 -c "$ROOT/source/c/array_view_join.c" -I"$ROOT/source/c" -o "$WORK/array_view_join.o"
# dlm 0.0455: freestanding C 셔틀 + mbedtls crypto (SHA-256) 를 링크한다.
clang -O2 -fno-builtin -fno-stack-protector -c "$ROOT/source/c/maru_crypto_shim.c" -I"$ROOT/source/c" -o "$WORK/maru_crypto_shim.o"
# maru v0.0002: packed arena / hash / bitset / checkpoint primitives
clang -O2 -mstackrealign -fno-builtin -fno-stack-protector -c "$ROOT/source/c/maru_packed.c" -I"$ROOT/source/c" -o "$WORK/maru_packed.o" || exit 1
CRYPTO_LIB=""
# dlm 0.0456: BearSSL freestanding 서브셋을 링크한다 (소스에서 빌드, distro 아카이브 아님).
BRSSL="${BEARSSL_DIR:-/research/BearSSL}"
OBJS="$WORK/array_view_join.o $WORK/maru_crypto_shim.o $WORK/maru_packed.o $WORK/maru_bearssl.o"
if [[ -d "$BRSSL/src" ]]; then
  mkdir -p "$WORK/br"
  BRFLAGS="-O2 -ffreestanding -fno-stack-protector -fno-builtin -mstackrealign -I$BRSSL/inc -I$BRSSL/src"
  # (0.0458) 서브셋 대신 BearSSL 전체를 아래에서 한 번에 빌드한다.
  clang $BRFLAGS -c "$ROOT/source/c/maru_bearssl.c" -o "$WORK/maru_bearssl.o" || exit 1
  # 0.0458: TLS 클라이언트 + 신뢰 앵커. BearSSL 전체(src/*)를 같은 freestanding 조건으로 빌드한다.
  for f in $(find "$BRSSL/src" -name "*.c" | sort); do
    case "$f" in */rand/sysrng.c) continue ;; esac   # libc(getentropy/open/read) 의존 -> 제외
    clang $BRFLAGS -c "$f" -o "$WORK/br/all_$(basename $f .c).o" || exit 1
  done
  clang $BRFLAGS -c "$ROOT/source/c/maru_tls.c" -o "$WORK/maru_tls.o" || exit 1
  clang $BRFLAGS -c "$ROOT/source/c/maru_ta.c" -o "$WORK/maru_ta.o" || exit 1
  clang $BRFLAGS -c "$ROOT/source/c/maru_dns.c" -o "$WORK/maru_dns.o" || exit 1
  OBJS="$OBJS $WORK/maru_tls.o $WORK/maru_ta.o $WORK/maru_dns.o"
  FULLSRC=1
  OBJS="$OBJS $WORK/br/*.o"
else
  echo "warning: BearSSL not found at $BRSSL (skipping 0.0456 crypto)" >&2
fi
clang -O3 -fPIE -nostdlib -nostartfiles -ffreestanding \
 -Wl,-Bstatic,-no-pie -Qunused-arguments "$WORK/compiler.ll" $OBJS -o "$WORK/compiler"
cp "$WORK/compiler" "$OUT.new"
mv "$OUT.new" "$OUT"
cp "$WORK/compiler.ll" "$OUT.ll"
if [[ -f "$WORK/payload-manifest.json" ]]; then
  cp "$WORK/payload-manifest.json" "$OUT.payloads.json"
fi
echo "Built compiler-source image: $OUT"
echo 'Self-reproducing compiler-source image; compiler Lisp executes through the evaluator.'
