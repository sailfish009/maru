declare ptr @ext_lower(ptr)
@alias_lower = alias ptr (ptr), ptr @ext_lower
@alias_lower2 = alias ptr (ptr), ptr @alias_lower
define ptr @ext_lower(ptr %value) {
entry:
	%r5 = ptrtoint ptr %value to i64
	%r3 = shl i64 %r5, 1
	%r7 = or i64 %r3, 1
	%r6 = inttoptr i64 %r7 to ptr
	ret ptr %r6
}
define ptr @alias_lower(ptr %a0) {
entry:
  %r = call ptr @ext_lower(ptr %a0)
  ret ptr %r
}
define ptr @alias_lower2(ptr %a0) {
entry:
  %r = call ptr @alias_lower(ptr %a0)
  ret ptr %r
}
define i64 @main() {
entry:
  %p = inttoptr i64 100 to ptr
  %r = call ptr @alias_lower2(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
