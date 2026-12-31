@"m_symbol/true" = global i64 777
define ptr @m_file-close.code(ptr %fd) {
entry:
	%r1 = inttoptr i64 3 to ptr
%r2 = call ptr @maru_inlineasm_68(ptr %r1, ptr %fd)
	%r6 = ptrtoint ptr %r2 to i64
	%r5 = icmp eq i64 0, %r6
	%r4 = inttoptr i1 %r5 to ptr
	br i1 %r5, label %L2, label %L1
L2:
	%r9 = load ptr, ptr @"m_symbol/true"
	br label %L1
L1:
	%r10 = phi ptr [ %r9, %L2 ], [ %r4, %entry ]
	ret ptr %r10
}

define ptr @maru_inlineasm_68(ptr %a, ptr %b) {
entry:
  %r = inttoptr i64 7 to ptr
  ret ptr %r
}

define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @m_file-close.code(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
