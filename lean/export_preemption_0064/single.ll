define hidden ptr @hid(ptr %x) {
entry:
  ret ptr %x
}
define protected ptr @prot(ptr %x) {
entry:
  ret ptr %x
}
define internal ptr @intl(ptr %x) {
entry:
  ret ptr %x
}
define private ptr @priv(ptr %x) {
entry:
  ret ptr %x
}
define ptr @pub(ptr %x) {
entry:
  ret ptr %x
}
@a_hid = hidden alias ptr (ptr), ptr @hid
@a_prot = protected alias ptr (ptr), ptr @prot
@a_int = internal alias ptr (ptr), ptr @intl
@a_pub = alias ptr (ptr), ptr @pub
@g = global i64 0
