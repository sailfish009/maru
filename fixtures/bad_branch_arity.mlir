func @bad(%x: i32) -> i32 {
^bb0:
  cf.br ^bb1(%x)
^bb1(%a: i32, %b: i32):
  func.return %a : i32
}
