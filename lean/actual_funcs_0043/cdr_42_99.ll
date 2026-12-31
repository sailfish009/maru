define ptr @m_cdr.code(ptr %list) {
entry:
	%r1 = icmp ne ptr %list, null
	br i1 %r1, label %L1, label %L2
L1:
	%r5 = getelementptr i8, ptr %list, i64 8
	%r4 = load ptr, ptr %r5
	br label %L3
L2:
	%r7 = inttoptr i64 0 to ptr
	br label %L3
L3:
	%r8 = phi ptr [ %r4, %L1 ], [ %r7, %L2 ]
	ret ptr %r8
}

define i64 @main() {
entry:
  %base = alloca [2 x ptr]
  %p0 = getelementptr i8, ptr %base, i64 0
  %p1 = getelementptr i8, ptr %base, i64 8
  %v0 = inttoptr i64 42 to ptr
  %v1 = inttoptr i64 99 to ptr
  store ptr %v0, ptr %p0
  store ptr %v1, ptr %p1
  %r = call ptr @m_cdr.code(ptr %base)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
