@a = alias ptr (ptr), ptr @ext1
define ptr @ext1(ptr %x) {
entry:
  %r = inttoptr i64 1 to ptr
  ret ptr %r
}
