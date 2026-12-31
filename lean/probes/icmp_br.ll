define i64 @main() {
entry:
  %c = icmp eq i64 42, 42
  br i1 %c, label %t, label %f
t:
  ret i64 42
f:
  ret i64 7
}
