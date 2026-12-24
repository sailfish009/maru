func @ba(%x: i32) -> i32 {
^bb0:
  %z = arith.constant 0 : i32
  %p = arith.cmpi eq, %x, %z : i32
  cf.cond_br %p, ^bb1(%x), ^bb2(%x)
^bb1(%v: i32):
  func.return %v : i32
^bb2(%w: i32):
  %k = arith.constant 5 : i32
  %r = arith.addi %w, %k : i32
  func.return %r : i32
}
