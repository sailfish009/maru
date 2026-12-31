define ptr @m_sock-send-p.code(ptr %fd, ptr %p, ptr %len) {
entry:
	%r1 = inttoptr i64 1 to ptr
%r2 = call ptr @maru_inlineasm_77(ptr %r1, ptr %fd, ptr %p, ptr %len)
	%r6 = ptrtoint ptr %r2 to i64
	%r4 = shl i64 %r6, 1
	%r8 = or i64 %r4, 1
	%r7 = inttoptr i64 %r8 to ptr
	ret ptr %r7
}

define ptr @maru_inlineasm_77(ptr %a, ptr %b, ptr %c, ptr %d) {
entry:
  %r = inttoptr i64 20 to ptr
  ret ptr %r
}

define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_sock-send-p.code(ptr %z, ptr %z, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
