inductive ExtFrameAction
  | noWrite
  | write (value : Nat)

def diagFrameModel (input extReturn : Nat) : ExtFrameAction → Nat
  | .noWrite => input
  | .write w => w

theorem diag_no_write_ignores_ext_return (input extReturn : Nat) :
    diagFrameModel input extReturn .noWrite = input := rfl

theorem diag_write_returns_written_value (input extReturn w : Nat) :
    diagFrameModel input extReturn (.write w) = w := rfl

theorem diag_result_independent_of_ext_return (input extReturn1 extReturn2 : Nat)
    (act : ExtFrameAction) :
    diagFrameModel input extReturn1 act = diagFrameModel input extReturn2 act := by
  cases act <;> rfl

#print axioms diag_no_write_ignores_ext_return
#print axioms diag_write_returns_written_value
#print axioms diag_result_independent_of_ext_return
