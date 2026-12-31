define i64 @main() {
entry:
  %a = trunc i64 300 to i8
  %b = zext i8 %a to i64
  ret i64 %b
}
