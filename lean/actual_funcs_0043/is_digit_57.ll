define ptr @m_is_digit10.code(ptr %c) {
entry:
	%r4 = ptrtoint ptr %c to i64
	%r3 = icmp sle i64 48, %r4
	%r2 = inttoptr i1 %r3 to ptr
	br i1 %r3, label %L2, label %L1
L2:
	%r11 = ptrtoint ptr %c to i64
	%r9 = icmp sle i64 %r11, 57
	%r8 = inttoptr i1 %r9 to ptr
	br label %L1
L1:
	%r12 = phi ptr [ %r8, %L2 ], [ %r2, %entry ]
	ret ptr %r12
}

define i64 @main() {
entry:
  %p = inttoptr i64 57 to ptr
  %r = call ptr @m_is_digit10.code(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
