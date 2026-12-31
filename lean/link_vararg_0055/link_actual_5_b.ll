define ptr @ext_lower(ptr %value) {
entry:
	%r5 = ptrtoint ptr %value to i64
	%r3 = shl i64 %r5, 1
	%r7 = or i64 %r3, 1
	%r6 = inttoptr i64 %r7 to ptr
	ret ptr %r6
}
