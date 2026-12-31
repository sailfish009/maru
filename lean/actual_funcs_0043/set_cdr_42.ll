define ptr @m_set-cdr.code(ptr %pair, ptr %value) {
entry:
	%r2 = getelementptr i8, ptr %pair, i64 8
	store ptr %value, ptr %r2
	ret ptr %value
}

define i64 @main() {
entry:
  %base = alloca [2 x ptr]
  %p = getelementptr i8, ptr %base, i64 8
  %z = inttoptr i64 0 to ptr
  store ptr %z, ptr %p
  %val = inttoptr i64 42 to ptr
  %r = call ptr @m_set-cdr.code(ptr %base, ptr %val)
  %v = ptrtoint ptr %r to i64
  %loaded = load ptr, ptr %p
  %lv = ptrtoint ptr %loaded to i64
  %sum = add i64 %v, %lv
  %half = sdiv i64 %sum, 2
  ret i64 %half
}
