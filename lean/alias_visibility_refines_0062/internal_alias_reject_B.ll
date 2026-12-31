define internal ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
@ai = internal alias ptr (ptr), ptr @ext
