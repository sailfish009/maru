define ptr @ext_write(ptr %p) {
entry:
  %v = inttoptr i64 123 to ptr
  store ptr %v, ptr %p
  ret ptr %v
}
