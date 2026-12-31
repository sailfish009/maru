declare ptr @ext_diag(ptr)
@alias_diag = alias ptr (ptr), ptr @ext_diag
define i64 @main() {
entry:
  %p = inttoptr i64 77 to ptr
  %r = call ptr @alias_diag(ptr %p)
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
