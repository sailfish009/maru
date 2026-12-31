define i64 @main() {
entry:
  br i1 true, label %a, label %b
a:
  br label %join
b:
  br label %join
join:
  %r = phi i64 [ 42, %a ], [ 7, %b ]
  ret i64 %r
}
