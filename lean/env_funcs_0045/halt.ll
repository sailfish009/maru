define ptr @"m_platform/halt.code"(ptr %exit-code) {
entry:
	%r1 = inttoptr i64 60 to ptr
%r2 = call ptr @maru_inlineasm_1(ptr %r1, ptr %exit-code)
	ret ptr %r2
}

define ptr @maru_inlineasm_1(ptr %a, ptr %b) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}

define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @"m_platform/halt.code"(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
