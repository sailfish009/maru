@"m_*throw*" = global i64 0
define ptr @"m_error-throw/evaluator-stub.code"(ptr %-args-, ptr %-ctx-) {
entry:
	%r1 = inttoptr i64 1 to ptr
	store ptr %r1, ptr @"m_*throw*"
	%r2 = inttoptr i64 0 to ptr
	ret ptr %r2
}

define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @"m_error-throw/evaluator-stub.code"(ptr %z, ptr %z)
  %g = load ptr, ptr @"m_*throw*"
  %v = ptrtoint ptr %g to i64
  ret i64 %v
}
