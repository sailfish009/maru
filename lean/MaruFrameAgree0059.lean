structure FrameMem where
  localMem : Nat
  outside : Nat

inductive ExtFrameAction
  | noWrite
  | write (value : Nat)

def frameWrite (m : FrameMem) (w : Nat) : FrameMem :=
  { m with localMem := w }

def frameDiag (input extReturn : Nat) (m : FrameMem) : ExtFrameAction → FrameMem × Nat
  | .noWrite => (m, input)
  | .write w => (frameWrite m w, w)

theorem frameWrite_agrees_outside (m : FrameMem) (w : Nat) :
    (frameWrite m w).outside = m.outside := rfl

theorem frameDiag_noWrite_local_preserved (input extReturn : Nat) (m : FrameMem) :
    (frameDiag input extReturn m .noWrite).1.localMem = m.localMem := rfl

theorem frameDiag_write_local_equals_w (input extReturn : Nat) (m : FrameMem) (w : Nat) :
    (frameDiag input extReturn m (.write w)).1.localMem = w := rfl

theorem frameDiag_outside_preserved (input extReturn : Nat) (m : FrameMem)
    (act : ExtFrameAction) :
    (frameDiag input extReturn m act).1.outside = m.outside := by
  cases act <;> rfl

theorem frameDiag_result_noWrite (input extReturn : Nat) (m : FrameMem) :
    (frameDiag input extReturn m .noWrite).2 = input := rfl

theorem frameDiag_result_write (input extReturn : Nat) (m : FrameMem) (w : Nat) :
    (frameDiag input extReturn m (.write w)).2 = w := rfl

#print axioms frameWrite_agrees_outside
#print axioms frameDiag_noWrite_local_preserved
#print axioms frameDiag_write_local_equals_w
#print axioms frameDiag_outside_preserved
#print axioms frameDiag_result_noWrite
#print axioms frameDiag_result_write
