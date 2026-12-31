define ptr @"m_zero?.code"(ptr %x) {
entry:
	%r4 = ptrtoint ptr %x to i64
	%r3 = icmp eq i64 0, %r4
	%r2 = inttoptr i1 %r3 to ptr
	ret ptr %r2
}

define i64 @main() {
entry:
  %p = inttoptr i64 0 to ptr
  %r = call ptr @"m_zero?.code"(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
