func @bad(%x: i32) -> i64 {
^bb0:
  cf.br ^bb1(%x)
^bb1(%a: i64):
  func.return %a : i64
}
