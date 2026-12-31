declare i64 @ext_var(i64, ...)
@alias_var = alias i64 (i64, ...), ptr @ext_var
define i64 @main() {
entry:
  %r = call i64 (i64, ...) @alias_var(i64 5)
  ret i64 %r
}
