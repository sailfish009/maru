define i64 @main() {
entry:
  %p = alloca [2 x i64]
  %q = getelementptr [2 x i64], ptr %p, i64 0, i64 1
  store i64 42, ptr %q
  %v = load i64, ptr %q
  ret i64 %v
}
