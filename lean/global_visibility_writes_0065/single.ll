define ptr @pub(ptr %x) {
entry:
  ret ptr %x
}
@a_pub = alias ptr (ptr), ptr @pub
@g_hid = hidden global i64 0
@g_prot = protected global i64 0
@g_int = internal global i64 0
@g_priv = private global i64 0
@g_pub = global i64 0
