define ptr @m_string-length.code(ptr %obj) {
entry:
	%r4 = getelementptr i8, ptr %obj, i64 0
	%r3 = load ptr, ptr %r4
	%r9 = ptrtoint ptr %r3 to i64
	%r7 = ashr i64 %r9, 1
	%r6 = inttoptr i64 %r7 to ptr
	ret ptr %r6
}

define i64 @main() {
entry:
  %slot = alloca ptr
  %val = inttoptr i64 85 to ptr
  store ptr %val, ptr %slot
  %r = call ptr @m_string-length.code(ptr %slot)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
