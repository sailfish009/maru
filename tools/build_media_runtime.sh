#!/usr/bin/env bash
# Build glibc-hosted Maru media runtime with FFmpeg static libs and video control FFI.
set -euo pipefail
V="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$V/src/maru"
SEED="$V/runtime/seed/maru-seed"
MEDIA="${MEDIA_BUILD:-/research/build/media_ir_0001}"
FF="$MEDIA/ffmpeg-build"
OUT="$V/runtime/maru-media"
[[ -x "$SEED" ]] || { echo "missing seed $SEED" >&2; exit 1; }
for lib in "$FF/libavformat/libavformat.a" "$FF/libavcodec/libavcodec.a" "$FF/libswscale/libswscale.a" "$FF/libavutil/libavutil.a"; do
  [[ -f "$lib" ]] || { echo "missing $lib" >&2; exit 1; }
done
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
cp -a "$SRC/source" "$WORK/source"; cp "$SRC/boot.l" "$WORK/boot.l"
python3 "$SRC/tools-for-build/embed-compiler-sources.py" "$SRC" "$WORK" >/dev/null
(
 cd "$WORK"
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
  source/platforms/run-compiler.l "$WORK/compiler.ll" >/dev/null
)
sed -i 's/^@main = external alias/@maru_main = external alias/' "$WORK/compiler.ll"
sed -i 's/^@_start = external alias/@maru_start = external alias/' "$WORK/compiler.ll"
cat > "$WORK/main.c" <<'CEOF'
extern long maru_main(long argc, char **argv);
int main(int argc, char **argv) { return (int)maru_main((long)argc, (char **)argv); }
CEOF
# Minimal network/TLS stubs for the media-only hosted image; core Lisp/media are real.
cat > "$WORK/net_stubs.c" <<'CEOF'
long maru_hmac_init(long a,long b){return -1;} long maru_hmac_update(long a,long b){return -1;}
long maru_hmac_finish(long a,long b){return -1;} long maru_hmac_byte(long a,long b){return -1;}
long maru_aes_init(long a,long b){return -1;} long maru_aes_setup(long a,long b){return -1;}
long maru_aes_run(long a,long b){return -1;} long maru_aes_byte(long a,long b){return -1;}
long maru_aes_probe(long a,long b){return -1;} long maru_bsha_byte(long a,long b,long c){return -1;}
long maru_rng_seed(long a,long b){return -1;} long maru_rng_generate(long a,long b){return -1;}
long maru_rng_byte(long a,long b){return -1;} long maru_dns_port(long a){return -1;}
long maru_dns_resolve(long a,long b){return -1;} long maru_dns_server(long a,long b){return -1;}
long maru_epoch(long a,long b){return -1;} long maru_tls_byte(long a,long b){return -1;}
long maru_tls_error(long a,long b){return -1;} long maru_tls_fetch(long a,long b){return -1;}
long maru_tls_host(long a,long b){return -1;} long maru_tls_path(long a,long b){return -1;}
long maru_tls_seed(long a,long b){return -1;} long maru_tls_stat(long a,long b){return -1;}
long maru_tls_state(long a,long b){return -1;} long maru_tls_step(long a,long b){return -1;}
long maru_tls_time(long a,long b){return -1;} long maru_tls_x509(long a,long b){return -1;}
CEOF
CF="-O2 -fno-stack-protector -fno-builtin"
clang $CF -Wno-override-module -c "$WORK/compiler.ll" -o "$WORK/compiler.o"
clang $CF -c "$SRC/source/c/array_view_join.c" -o "$WORK/array_view_join.o"
clang $CF -c "$SRC/source/c/maru_packed.c" -o "$WORK/maru_packed.o"
clang $CF -c "$SRC/source/c/maru_media_kernels.c" -o "$WORK/maru_media_kernels.o"
clang $CF -DMARU_LIBC_HOSTED -c "$SRC/source/c/maru_crypto_shim.c" -o "$WORK/maru_crypto_shim.o"
clang $CF -c "$WORK/net_stubs.c" -o "$WORK/net_stubs.o"
clang -O2 -fno-stack-protector -I "$MEDIA/src/ffmpeg-9.1" -I "$FF" -c "$SRC/source/c/maru_media.c" -o "$WORK/maru_media.o"
clang -O2 -c "$WORK/main.c" -o "$WORK/main.o"
clang -O2 -no-pie "$WORK/main.o" "$WORK/compiler.o" "$WORK/array_view_join.o" "$WORK/maru_packed.o" \
 "$WORK/maru_media_kernels.o" "$WORK/maru_crypto_shim.o" "$WORK/net_stubs.o" "$WORK/maru_media.o" \
 "$FF/libavformat/libavformat.a" "$FF/libavcodec/libavcodec.a" "$FF/libswscale/libswscale.a" \
 "$FF/libswresample/libswresample.a" "$FF/libavutil/libavutil.a" \
 -lm -lpthread -latomic -o "$OUT.new"
mv "$OUT.new" "$OUT"
echo "Built hosted media runtime: $OUT"
