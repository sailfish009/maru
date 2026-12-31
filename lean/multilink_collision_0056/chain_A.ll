declare ptr @ext1(ptr)
@alias1 = alias ptr (ptr), ptr @ext1
declare ptr @ext2(ptr)
@alias2 = alias ptr (ptr), ptr @ext2
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r1 = call ptr @alias1(ptr %z)
  %v1 = ptrtoint ptr %r1 to i64
  %r2 = call ptr @alias2(ptr %z)
  %v2 = ptrtoint ptr %r2 to i64
  %s = add i64 %v1, %v2
  ret i64 %s
}
