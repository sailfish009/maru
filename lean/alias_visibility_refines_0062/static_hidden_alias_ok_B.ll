define hidden ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
@ah = hidden alias ptr (ptr), ptr @ext
