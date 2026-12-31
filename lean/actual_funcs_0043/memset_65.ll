define weak dso_local ptr @memset(ptr %dst, i32 %val, i64 %len) {
entry:
  %end = getelementptr i8, ptr %dst, i64 %len
  %val8 = trunc i32 %val to i8
  br label %loop

loop:
  %cur = phi ptr [ %dst, %entry ], [ %next, %store ]
  %done = icmp eq ptr %cur, %end
  br i1 %done, label %exit, label %store

store:
  store i8 %val8, ptr %cur
  %next = getelementptr i8, ptr %cur, i64 1
  br label %loop

exit:
  ret ptr %dst
}

define i64 @main() {
entry:
  %buf = alloca [16 x i8]
  %r = call ptr @memset(ptr %buf, i32 65, i64 16)
  %p = getelementptr i8, ptr %buf, i64 15
  %b = load i8, ptr %p
  %v = zext i8 %b to i64
  ret i64 %v
}
