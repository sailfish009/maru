define ptr @m_max.code(ptr %a, ptr %b) {
entry:
	%r4 = ptrtoint ptr %a to i64
	%r3 = ptrtoint ptr %b to i64
	%r2 = icmp sgt i64 %r4, %r3
	br i1 %r2, label %L1, label %L2
L1:
	br label %L3
L2:
	br label %L3
L3:
	%r6 = phi ptr [ %a, %L1 ], [ %b, %L2 ]
	ret ptr %r6
}

define i64 @main() {
entry:
  %a = inttoptr i64 5 to ptr
  %b = inttoptr i64 9 to ptr
  %r = call ptr @m_max.code(ptr %a, ptr %b)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
