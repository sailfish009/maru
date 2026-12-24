func @add(%a: i32, %b: i32) -> i32 {
^bb0:
  %c = arith.constant 7 : i32
  %x = arith.addi %a, %b : i32
  %y = arith.muli %x, %c : i32
  func.return %y : i32
}
