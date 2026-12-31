declare void @ext_void(ptr)
@alias_void = alias void (ptr), ptr @ext_void
@alias_void2 = alias void (ptr), ptr @alias_void
define void @ext_void(ptr %p) {
entry:
  %v = inttoptr i64 77 to ptr
  store ptr %v, ptr %p
  ret void
}
define i64 @main() {
entry:
  %slot = alloca ptr
  %z = inttoptr i64 0 to ptr
  store ptr %z, ptr %slot
  call void @alias_void2(ptr %slot)
  %r = load ptr, ptr %slot
  %o = ptrtoint ptr %r to i64
  ret i64 %o
}
