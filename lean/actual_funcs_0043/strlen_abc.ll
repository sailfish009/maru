define weak dso_local i64 @strlen(ptr %str) {
entry:
  br label %loop

loop:
  ; %cur starts as %str, then advances by 1 each iteration
  %cur = phi ptr [ %str, %entry ], [ %next, %loop ]

  %ch = load i8, ptr %cur
  %zero = icmp eq i8 %ch, 0
  %next = getelementptr i8, ptr %cur, i64 1
  br i1 %zero, label %exit, label %loop

exit:
  %endptr = phi ptr [ %cur, %loop ]
  %start = ptrtoint ptr %str to i64
  %end   = ptrtoint ptr %endptr to i64
  %len   = sub i64 %end, %start
  ret i64 %len
}

define i64 @main() {
entry:
  %buf = alloca [8 x i8]
  %p0 = getelementptr i8, ptr %buf, i64 0
  %p1 = getelementptr i8, ptr %buf, i64 1
  %p2 = getelementptr i8, ptr %buf, i64 2
  %p3 = getelementptr i8, ptr %buf, i64 3
  store i8 97, ptr %p0
  store i8 98, ptr %p1
  store i8 99, ptr %p2
  store i8 0, ptr %p3
  %len = call i64 @strlen(ptr %buf)
  ret i64 %len
}
