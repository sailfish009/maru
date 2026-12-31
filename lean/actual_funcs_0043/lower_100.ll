define ptr @"m_lower-cell->long.code"(ptr %value) {
entry:
	%r5 = ptrtoint ptr %value to i64
	%r3 = shl i64 %r5, 1
	%r7 = or i64 %r3, 1
	%r6 = inttoptr i64 %r7 to ptr
	ret ptr %r6
}

define i64 @main() {
entry:
  %p = inttoptr i64 100 to ptr
  %r = call ptr @"m_lower-cell->long.code"(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
