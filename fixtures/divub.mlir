func @div(%a: i32, %b: i32) -> i32 {
^bb0:
  %q = arith.divsi %a, %b : i32
  func.return %q : i32
}
