define ptr @m_cddr.code(ptr %x) {
entry:
	%r1 = call ptr @m_cdr.code(ptr %x)
	%r3 = tail call ptr @m_cdr.code(ptr %r1)
	ret ptr %r3
}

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
  %p2 = alloca [2 x ptr]
  %p20 = getelementptr i8, ptr %p2, i64 0
  %p21 = getelementptr i8, ptr %p2, i64 8
  %p2v = inttoptr i64 0 to ptr
  %p2w = inttoptr i64 77 to ptr
  store ptr %p2v, ptr %p20
  store ptr %p2w, ptr %p21
  %p1 = alloca [2 x ptr]
  %p10 = getelementptr i8, ptr %p1, i64 0
  %p11 = getelementptr i8, ptr %p1, i64 8
  %p1v = inttoptr i64 0 to ptr
  store ptr %p1v, ptr %p10
  store ptr %p2, ptr %p11
  %r = call ptr @m_cddr.code(ptr %p1)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
