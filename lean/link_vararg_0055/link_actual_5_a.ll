declare ptr @ext_lower(ptr)
@alias_lower = alias ptr (ptr), ptr @ext_lower
@alias_lower2 = alias ptr (ptr), ptr @alias_lower
define i64 @main() {
entry:
  %p = inttoptr i64 5 to ptr
  %r = call ptr @alias_lower2(ptr %p)
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
