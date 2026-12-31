define ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
@ap = protected alias ptr (ptr), ptr @ext
