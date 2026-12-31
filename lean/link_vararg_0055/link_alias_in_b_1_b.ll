@alias_b = alias ptr (ptr), ptr @ext_b
define ptr @ext_b(ptr %x) {
entry:
  %r = inttoptr i64 1 to ptr
  ret ptr %r
}
