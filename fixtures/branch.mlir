func @branch(%x: i32) -> i32 {
^bb0:
  %c = arith.constant 0 : i32
  %p = arith.cmpi eq, %c, %c : i32
  cf.cond_br %p, ^bb1, ^bb2
^bb1:
  %t = arith.constant 10 : i32
  func.return %t : i32
^bb2:
  %f = arith.constant 20 : i32
  func.return %f : i32
}
