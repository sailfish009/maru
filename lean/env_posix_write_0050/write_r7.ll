define ptr @"m_posix/write.code"(ptr %fd, ptr %buf, ptr %length) {
entry:
	%t0 = alloca ptr
	%r1 = inttoptr i64 0 to ptr
	store ptr %r1, ptr %t0
	br label %L2
L1:
	br label %L2
L2:
	%r2 = inttoptr i64 1 to ptr
%r3 = call ptr @maru_inlineasm_67(ptr %r2, ptr %fd, ptr %buf, ptr %length)
	store ptr %r3, ptr %t0
	%r6 = sub nsw i64 0, 4
	%r10 = ptrtoint ptr %r3 to i64
	%r9 = icmp eq i64 %r6, %r10
	br i1 %r9, label %L1, label %L3
L3:
	%r13 = load ptr, ptr %t0
	ret ptr %r13
}
define ptr @maru_inlineasm_67(ptr %a0, ptr %a1, ptr %a2, ptr %a3) {
entry:
  %r = inttoptr i64 7 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @"m_posix/write.code"(ptr %z, ptr %z, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
