# Release 0073 - video control in Maru

Adds a hosted Maru media runtime and Lisp FFI for video decoding and frame
control. `mb-video-open` decodes a container to fixed-size gray/RGB frames;
`mb-video-copy/byte/frame-checksum/write-raw/close` control and inspect
frames. Verified by native MP4 decode whose raw gray dump is byte-identical
to the independent FFmpeg shim oracle. The official freestanding runtime is
unchanged; this is an additional hosted media image.
