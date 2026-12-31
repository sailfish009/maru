declare ptr @ext0()
@alias0 = alias ptr (), ptr @ext0
define ptr @ext0() {
entry:
  %r = inttoptr i64 42 to ptr
  ret ptr %r
}
define i64 @main() {
entry:
  %r = call ptr @alias0()
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
