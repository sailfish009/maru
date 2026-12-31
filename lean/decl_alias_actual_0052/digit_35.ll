declare ptr @ext_digit(ptr)
@alias_digit = alias ptr (ptr), ptr @ext_digit
define ptr @ext_digit(ptr %digit) {
entry:
	%r5 = ptrtoint ptr %digit to i64
	%r3 = icmp sle i64 %r5, 9
	br i1 %r3, label %L1, label %L2
L1:
	%r10 = ptrtoint ptr %digit to i64
	%r9 = add i64 48, %r10
	%r8 = inttoptr i64 %r9 to ptr
	br label %L3
L2:
	%r16 = ptrtoint ptr %digit to i64
	%r14 = sub i64 %r16, 10
	%r19 = add i64 97, %r14
	%r18 = inttoptr i64 %r19 to ptr
	br label %L3
L3:
	%r22 = phi ptr [ %r8, %L1 ], [ %r18, %L2 ]
	ret ptr %r22
}
define ptr @alias_digit(ptr %a0) {
entry:
  %r = call ptr @ext_digit(ptr %a0)
  ret ptr %r
}
define i64 @main() {
entry:
  %p = inttoptr i64 35 to ptr
  %r = call ptr @alias_digit(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
