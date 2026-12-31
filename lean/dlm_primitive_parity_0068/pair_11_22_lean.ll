define ptr @m_set-car.code(ptr %pair, ptr %value) {
entry:
	%r2 = getelementptr i8, ptr %pair, i64 0
	store ptr %value, ptr %r2
	ret ptr %value
}
define ptr @m_set-cdr.code(ptr %pair, ptr %value) {
entry:
	%r2 = getelementptr i8, ptr %pair, i64 8
	store ptr %value, ptr %r2
	ret ptr %value
}
define i64 @main() {
entry:
  %base = alloca [2 x ptr]
  %p0 = getelementptr i8, ptr %base, i64 0
  %p1 = getelementptr i8, ptr %base, i64 8
  %z = inttoptr i64 0 to ptr
  store ptr %z, ptr %p0
  store ptr %z, ptr %p1
  %va = inttoptr i64 11 to ptr
  %r1 = call ptr @m_set-car.code(ptr %base, ptr %va)
  %vb = inttoptr i64 22 to ptr
  %r2 = call ptr @m_set-cdr.code(ptr %base, ptr %vb)
  %l0 = load ptr, ptr %p0
  %l1 = load ptr, ptr %p1
  %x0 = ptrtoint ptr %l0 to i64
  %x1 = ptrtoint ptr %l1 to i64
  %m = mul i64 %x0, 1000
  %s = add i64 %m, %x1
  ret i64 %s
}
