define ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 2 to ptr
  ret ptr %r
}
