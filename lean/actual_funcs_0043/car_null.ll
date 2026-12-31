define ptr @m_car.code(ptr %list) {
entry:
	%r1 = icmp ne ptr %list, null
	br i1 %r1, label %L1, label %L2
L1:
	%r4 = getelementptr i8, ptr %list, i64 0
	%r3 = load ptr, ptr %r4
	br label %L3
L2:
	%r6 = inttoptr i64 0 to ptr
	br label %L3
L3:
	%r7 = phi ptr [ %r3, %L1 ], [ %r6, %L2 ]
	ret ptr %r7
}

define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_car.code(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
