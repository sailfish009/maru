declare ptr @ext_b(ptr)
define i64 @main() {
entry:
  %z = inttoptr i64 0 to ptr
  %r = call ptr @alias_b(ptr %z)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
