import LeanNanoLlvm.Tactic.Refine
import LeanNanoLlvm.Tactic.Disprove
import LeanNanoLlvm.AST.Syntax

open LeanNanoLlvm LeanNanoLlvm.Refinement
open scoped LeanNanoLlvm.AST.Syntax

theorem add_zero_i64 :
  [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      %r = add i64 %x, 0
      ret i64 %r
    }
  ] ⊒ [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      ret i64 %x
    }
  ] := by llvm_refine

theorem sub_zero_i64 :
  [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      %r = sub i64 %x, 0
      ret i64 %r
    }
  ] ⊒ [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      ret i64 %x
    }
  ] := by llvm_refine

theorem mul_one_i64 :
  [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      %r = mul i64 %x, 1
      ret i64 %r
    }
  ] ⊒ [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      ret i64 %x
    }
  ] := by llvm_refine

theorem xor_zero_i64 :
  [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      %r = xor i64 %x, 0
      ret i64 %r
    }
  ] ⊒ [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      ret i64 %x
    }
  ] := by llvm_refine

theorem or_zero_i64 :
  [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      %r = or i64 %x, 0
      ret i64 %r
    }
  ] ⊒ [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      ret i64 %x
    }
  ] := by llvm_refine

theorem shl_zero_i64 :
  [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      %r = shl i64 %x, 0
      ret i64 %r
    }
  ] ⊒ [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      ret i64 %x
    }
  ] := by llvm_refine

theorem ashr_zero_i64 :
  [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      %r = ashr i64 %x, 0
      ret i64 %r
    }
  ] ⊒ [llvm-definition|
    define i64 @f(i64 %x) {
    entry:
      ret i64 %x
    }
  ] := by llvm_refine

theorem icmp_self_eq_true :
  [llvm-definition|
    define i1 @f(i64 %x) {
    entry:
      %c = icmp eq i64 %x, %x
      ret i1 %c
    }
  ] ⊒ [llvm-definition|
    define i1 @f(i64 %x) {
    entry:
      ret i1 true
    }
  ] := by llvm_refine

theorem gep_zero_identity :
  [llvm-definition|
    define ptr @f(ptr %p) {
    entry:
      %q = getelementptr i64, ptr %p, i64 0
      ret ptr %q
    }
  ] ⊒ [llvm-definition|
    define ptr @f(ptr %p) {
    entry:
      ret ptr %p
    }
  ] := by llvm_refine

theorem trunc_identity :
  [llvm-definition|
    define i8 @f(i32 %x) {
    entry:
      %r = trunc i32 %x to i8
      ret i8 %r
    }
  ] ⊒ [llvm-definition|
    define i8 @f(i32 %x) {
    entry:
      %r = trunc i32 %x to i8
      ret i8 %r
    }
  ] := by llvm_refine

theorem phi_same_value :
  [llvm-definition|
    define i64 @f(i1 %c) {
    entry:
      br i1 %c, label %a, label %b
    a:
      br label %join
    b:
      br label %join
    join:
      %r = phi i64 [ 7, %a ], [ 7, %b ]
      ret i64 %r
    }
  ] ⊒ [llvm-definition|
    define i64 @f(i1 %c) {
    entry:
      ret i64 7
    }
  ] := by llvm_refine

def extVoidEnv : RefinementEnv :=
  RefinementEnv.ofTopLevel ⟨[.declaration [llvm-declaration| declare void @ext(i32)]]⟩ .alive2

theorem call_env_refine :
  [llvm-definition|
    define i32 @f(i32 %x) {
    entry:
      %y = add i32 %x, 0
      call void @ext(i32 %y)
      ret i32 %x
    }
  ] ⊒⟨extVoidEnv⟩ [llvm-definition|
    define i32 @f(i32 %x) {
    entry:
      call void @ext(i32 %x)
      ret i32 %x
    }
  ] := by
  llvm_refine

theorem unsound_nsw_counterexample :
  ¬ ([llvm-definition|
    define i8 @f(i8 %x, i8 %y) {
    entry:
      %r = add i8 %x, %y
      ret i8 %r
    }
  ] ⊒ [llvm-definition|
    define i8 @f(i8 %x, i8 %y) {
    entry:
      %r = add nsw i8 %x, %y
      ret i8 %r
    }
  ]) := by llvm_disprove

#print axioms add_zero_i64
#print axioms sub_zero_i64
#print axioms mul_one_i64
#print axioms xor_zero_i64
#print axioms or_zero_i64
#print axioms shl_zero_i64
#print axioms ashr_zero_i64
#print axioms icmp_self_eq_true
#print axioms gep_zero_identity
#print axioms trunc_identity
#print axioms phi_same_value
#print axioms call_env_refine
#print axioms unsound_nsw_counterexample
