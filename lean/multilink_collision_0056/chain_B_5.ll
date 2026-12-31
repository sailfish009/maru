define ptr @ext1(ptr %x) {
entry:
  %r = inttoptr i64 5 to ptr
  ret ptr %r
}
