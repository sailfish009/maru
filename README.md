# Maru v0.0073 - hosted video control runtime

v0.0073 extends the Maru v0.0072 source line with a glibc-hosted media
runtime and native Lisp video control API.

## Added

- `src/maru/source/c/maru_media.c`: FFmpeg 9.1 static-lib C ABI shim
  (open/frames/width/height/channels/byte/copy/checksum/frame-checksum/
  write-raw/close).
- `src/maru/source/c/maru_media_kernels.c`: freestanding raw-frame kernels
  from the media_ir_0001 experiment.
- `src/maru/source/evaluator/media_kernels_0910.l`: shared media wrappers
  plus hosted `mb-video-*` Lisp commands.
- `src/maru/source/c/maru_crypto_shim.c`: libc symbol definitions are gated
  by `MARU_LIBC_HOSTED` so the hosted build uses real glibc allocation/I/O.
- `tools/build_media_runtime.sh`: builds `runtime/maru-media` as a
  dynamically linked glibc-hosted Maru compiler image linked with FFmpeg
  static libs. Network/TLS symbols are explicit stubs in this media-only
  build; core Lisp, Q16 kernels, and video control are real.

## Verification

- `bash verify.sh`
- Decodes `testsrc_64x64_10fps_1s.mp4` inside Maru Lisp to 16x16 gray8,
  checks 10 frames, metadata, frame copy, byte access, per-frame checksum,
  raw dump, and close.
- Raw output SHA-256 matches the independent native FFmpeg shim
  `media_probe_driver` (`1fa7cff2...`).

## Limits

The runtime relies on prebuilt FFmpeg 9.1 static libraries under
`/research/build/media_ir_0001`; this tree ships source and build script,
not the FFmpeg objects. Media codecs available are those configured in
that build (H.264/VP8/VP9 demux/decode subset, MOV/Matroska). Network/TLS
is intentionally stubbed in the media-only hosted image.
