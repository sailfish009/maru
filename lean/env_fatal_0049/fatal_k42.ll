@m_cstr130 = global i64 0
define ptr @"m_platform/flush-streams.code"() {
entry:
	%r1 = inttoptr i64 0 to ptr
	ret ptr %r1
}
define ptr @m_fatal-prologue.code() {
entry:
	%r1 = call ptr @"m_platform/flush-streams.code"()
	%r3 = inttoptr i64 1 to ptr
	%r4 = inttoptr i64 2 to ptr
	%r5 = getelementptr i8, ptr @m_cstr130, i64 0
	%r7 = inttoptr i64 8 to ptr
%r8 = call ptr @maru_inlineasm_21(ptr %r3, ptr %r4, ptr %r5, ptr %r7)
	ret ptr %r8
}
define ptr @maru_inlineasm_21(ptr %a, ptr %b, ptr %c, ptr %d) {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %r = call ptr @m_fatal-prologue.code()
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
