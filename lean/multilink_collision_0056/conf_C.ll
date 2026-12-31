@a = alias ptr (ptr), ptr @ext2
define ptr @ext2(ptr %x) {
entry:
  %r = inttoptr i64 2 to ptr
  ret ptr %r
}
