declare ptr @ext(ptr)
@alias_ext = alias ptr (ptr), ptr @ext
@alias_ext2 = alias ptr (ptr), ptr @alias_ext
define ptr @ext(ptr %x) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
define ptr @alias_ext(ptr %a0) {
entry:
  %r = call ptr @ext(ptr %a0)
  ret ptr %r
}
define ptr @alias_ext2(ptr %a0) {
entry:
  %r = call ptr @alias_ext(ptr %a0)
  ret ptr %r
}
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_ext2(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
