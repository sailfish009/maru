define ptr @"m_mb-index-free/evaluator-stub.code"(ptr %-args-, ptr %-ctx-) {
entry:
	call void @maru_index_free()
	%r3 = inttoptr i64 0 to ptr
	ret ptr %r3
}

define void @maru_index_free() {
entry:
  ret void
}

define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @"m_mb-index-free/evaluator-stub.code"(ptr %z, ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
