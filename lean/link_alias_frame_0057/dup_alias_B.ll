declare ptr @ext(ptr)
@a = alias ptr (ptr), ptr @ext
define ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 9 to ptr
  ret ptr %r
}
