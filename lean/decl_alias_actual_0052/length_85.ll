declare ptr @ext_length(ptr)
@alias_length = alias ptr (ptr), ptr @ext_length
define ptr @ext_length(ptr %obj) {
entry:
	%r4 = getelementptr i8, ptr %obj, i64 0
	%r3 = load ptr, ptr %r4
	%r9 = ptrtoint ptr %r3 to i64
	%r7 = ashr i64 %r9, 1
	%r6 = inttoptr i64 %r7 to ptr
	ret ptr %r6
}
define ptr @alias_length(ptr %a0) {
entry:
  %r = call ptr @ext_length(ptr %a0)
  ret ptr %r
}
define i64 @main() {
entry:
  %slot = alloca ptr
  %val = inttoptr i64 85 to ptr
  store ptr %val, ptr %slot
  %r = call ptr @alias_length(ptr %slot)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
