define ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 0 to ptr
  ret ptr %r
}
