define internal ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @ext(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
