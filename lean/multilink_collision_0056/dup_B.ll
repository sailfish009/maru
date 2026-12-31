define ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 1 to ptr
  ret ptr %r
}
