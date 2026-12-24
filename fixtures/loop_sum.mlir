func @sum(%n: i32) -> i32 {
^bb0:
  %z = arith.constant 0 : i32
  cf.br ^bb1(%n, %z)
^bb1(%i: i32, %acc: i32):
  %zero = arith.constant 0 : i32
  %p = arith.cmpi sgt, %i, %zero : i32
  cf.cond_br %p, ^bb2, ^bb3
^bb2:
  %one = arith.constant 1 : i32
  %ni = arith.subi %i, %one : i32
  %nacc = arith.addi %acc, %i : i32
  cf.br ^bb1(%ni, %nacc)
^bb3:
  func.return %acc : i32
}
