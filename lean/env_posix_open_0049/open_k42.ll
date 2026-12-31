define ptr @"m_posix/open.code"(ptr %path, ptr %flags, ptr %mode) {
entry:
	%r1 = inttoptr i64 257 to ptr
	%r2 = inttoptr i64 -100 to ptr
%r3 = call ptr @maru_inlineasm_64(ptr %r1, ptr %r2, ptr %path, ptr %flags, ptr %mode)
	ret ptr %r3
}
define ptr @maru_inlineasm_64(ptr %a, ptr %b, ptr %c, ptr %d, ptr %e) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @"m_posix/open.code"(ptr %z, ptr %z, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
