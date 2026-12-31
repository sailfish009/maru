declare ptr @ext()
define i64 @main() {
entry:
  %r = call ptr @ext()
  %v = ptrtoint ptr %r to i64
  ret i64 %v
}
