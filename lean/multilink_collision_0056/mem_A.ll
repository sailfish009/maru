declare ptr @ext_write(ptr)
@alias_write = alias ptr (ptr), ptr @ext_write
define i64 @main() {
entry:
  %slot = alloca ptr
  %z = inttoptr i64 0 to ptr
  store ptr %z, ptr %slot
  %r = call ptr @alias_write(ptr %slot)
  %v = load ptr, ptr %slot
  %o = ptrtoint ptr %v to i64
  ret i64 %o
}
