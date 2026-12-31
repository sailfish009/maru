import LeanNanoLlvm.Tactic.Refine
open LeanNanoLlvm

theorem tag_lowbit (x : BitVec 64) :
    (((x <<< 1) ||| 1#64) &&& 1#64) = 1#64 := by
  llvm_refine

theorem tag_nonzero (x : BitVec 64) :
    ((x <<< 1) ||| 1#64) ≠ 0#64 := by
  llvm_refine

theorem tag_toNat_odd (x : BitVec 64) :
    (((x <<< 1) ||| 1#64).toNat % 2) = 1 := by
  llvm_refine

theorem tag_or_xor (x : BitVec 64) :
    ((x <<< 1) ||| 1#64) = ((x <<< 1) ^^^ 1#64) := by
  llvm_refine

#print axioms tag_lowbit
#print axioms tag_nonzero
#print axioms tag_toNat_odd
#print axioms tag_or_xor
