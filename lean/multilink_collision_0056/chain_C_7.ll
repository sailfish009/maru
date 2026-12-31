define ptr @ext2(ptr %x) {
entry:
  %r = inttoptr i64 7 to ptr
  ret ptr %r
}
