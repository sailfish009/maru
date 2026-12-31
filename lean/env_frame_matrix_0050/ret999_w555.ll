define ptr @"m_platform/diag-print-char.code"(ptr %char) {
entry:
	%t0 = alloca ptr
	store ptr %char, ptr %t0
	%r1 = inttoptr i64 1 to ptr
	%r2 = inttoptr i64 2 to ptr
	%r3 = getelementptr i8, ptr %t0, i64 0
%r5 = call ptr @maru_inlineasm_0(ptr %r1, ptr %r2, ptr %r3, ptr %r1)
	%r6 = load ptr, ptr %t0
	ret ptr %r6
}

define ptr @maru_inlineasm_0(ptr %a, ptr %b, ptr %c, ptr %d) {
entry:
  %v = inttoptr i64 555 to ptr
  store ptr %v, ptr %c
  %r = inttoptr i64 999 to ptr
  ret ptr %r
}

define i64 @main() {
entry:
  %p = inttoptr i64 77 to ptr
  %r = call ptr @"m_platform/diag-print-char.code"(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
