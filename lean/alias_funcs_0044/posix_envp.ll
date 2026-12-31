@"m_%envp" = global i64 42
define ptr @"m_posix/envp.code"() {
entry:
	%r1 = load ptr, ptr @"m_%envp"
	ret ptr %r1
}

define i64 @main() {
entry:
  %r = call ptr @"m_posix/envp.code"()
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
