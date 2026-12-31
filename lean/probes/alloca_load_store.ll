define i64 @main() {
entry:
  %p = alloca i64
  store i64 42, ptr %p
  %v = load i64, ptr %p
  ret i64 %v
}
