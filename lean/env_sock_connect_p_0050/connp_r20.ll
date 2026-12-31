define ptr @m_sock-connect-p.code(ptr %fd, ptr %p, ptr %len) {
entry:
	%r2 = inttoptr i64 42 to ptr
%r3 = call ptr @maru_inlineasm_76(ptr %r2, ptr %fd, ptr %p, ptr %len)
	%r7 = ptrtoint ptr %r3 to i64
	%r5 = shl i64 %r7, 1
	%r9 = or i64 %r5, 1
	%r8 = inttoptr i64 %r9 to ptr
	ret ptr %r8
}
define ptr @maru_inlineasm_76(ptr %a0, ptr %a1, ptr %a2, ptr %a3) {
entry:
  %r = inttoptr i64 20 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_sock-connect-p.code(ptr %z, ptr %z, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
