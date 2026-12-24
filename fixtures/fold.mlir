func @fold(%x: i32) -> i32 {
^bb0:
  %a = arith.constant 3 : i32
  %b = arith.constant 4 : i32
  %s = arith.addi %a, %b : i32
  %t = arith.constant 5 : i32
  %u = arith.muli %s, %t : i32
  %v = arith.addi %u, %a : i32
  %w = arith.muli %v, %x : i32
  func.return %w : i32
}
