define ptr @m_sock-connect.code(ptr %fd, ptr %addr, ptr %len) {
entry:
	%r2 = inttoptr i64 42 to ptr
	%r4 = getelementptr i8, ptr %addr, i64 8
	%r3 = load ptr, ptr %r4
%r6 = call ptr @maru_inlineasm_74(ptr %r2, ptr %fd, ptr %r3, ptr %len)
	%r10 = ptrtoint ptr %r6 to i64
	%r8 = shl i64 %r10, 1
	%r12 = or i64 %r8, 1
	%r11 = inttoptr i64 %r12 to ptr
	ret ptr %r11
}
define ptr @maru_inlineasm_74(ptr %a0, ptr %a1, ptr %a2, ptr %a3) {
entry:
  %r = inttoptr i64 0 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %base = alloca [2 x ptr]
  %p1 = getelementptr i8, ptr %base, i64 8
  %pv = inttoptr i64 777 to ptr
  store ptr %pv, ptr %p1
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_sock-connect.code(ptr %z, ptr %base, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
