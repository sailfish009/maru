define i64 @add1(i64 %x) {
entry:
  %r = add i64 %x, 1
  ret i64 %r
}
define i64 @main() {
entry:
  %r = call i64 @add1(i64 41)
  ret i64 %r
}
