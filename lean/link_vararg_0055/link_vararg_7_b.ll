define i64 @ext_var(i64 %x, ...) {
entry:
  %r = add i64 %x, 100
  ret i64 %r
}
