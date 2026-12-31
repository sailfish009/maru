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
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_cdr.code(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
