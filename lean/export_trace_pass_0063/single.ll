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
