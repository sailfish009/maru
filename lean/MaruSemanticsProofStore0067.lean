import LeanNanoLlvm.Semantics
import LeanNanoLlvm.Refinement.Memory
import LeanNanoLlvm.Refinement.Refinement
import LeanNanoLlvm.Refinement.Trace
open LeanNanoLlvm
open LeanNanoLlvm.Semantics
open LeanNanoLlvm.Refinement

def applyWrites (mem : MemoryState) : List (AllocId × Nat × Array MemByte) → MemoryState
  | [] => mem
  | (aid, off, bs) :: rest => applyWrites (mem.writeObjectBytes aid off bs) rest

theorem writeObjectBytes_outside_lookup (mem : MemoryState) (aid offset : Nat)
    (bs : Array MemByte) {id : AllocId} (hne : aid ≠ id) :
    (mem.writeObjectBytes aid offset bs).objects.get? id = mem.objects.get? id :=
  MemoryState.objects_get?_writeObjectBytes_ne mem aid offset bs hne

theorem writeObjectBytes_preserves_allocator_meta (mem : MemoryState) (aid offset : Nat)
    (bs : Array MemByte) :
    (mem.writeObjectBytes aid offset bs).nextAllocId = mem.nextAllocId ∧
    (mem.writeObjectBytes aid offset bs).nextAddr = mem.nextAddr ∧
    (mem.writeObjectBytes aid offset bs).usedMem = mem.usedMem := by
  cases mem with
  | mk nA nAd uM objs eG eP gA fA aF =>
    simp only [MemoryState.writeObjectBytes]
    split <;> simp

theorem writeObjectBytes_wf {mem : MemoryState} (hwf : MemoryState.WellFormed mem)
    (aid offset : Nat) (bs : Array MemByte) :
    MemoryState.WellFormed (mem.writeObjectBytes aid offset bs) :=
  MemoryState.writeObjectBytes_preserves_wf hwf aid offset bs

theorem writeObjectBytes_refines_outside (mem : MemoryState) (aid offset : Nat)
    (bs : Array MemByte) (callerIds : List AllocId) (hnot : aid ∉ callerIds) :
    MemoryState.IsRefinedBy MemoryInjection.id callerIds mem
      (mem.writeObjectBytes aid offset bs) := by
  intro id hid
  have hne : aid ≠ id := fun h => hnot (h ▸ hid)
  rw [MemoryState.objects_get?_writeObjectBytes_ne mem aid offset bs hne]
  exact MemoryState.IsRefinedBy.refl callerIds mem id hid

theorem halted_write_outside_refines (callerIds : List AllocId)
    (retX retY : RegisterValue) (mem : MemoryState) (aid offset : Nat)
    (bs : Array MemByte) (hnot : aid ∉ callerIds)
    (hret : RegisterValue.IsRefinedBy MemoryInjection.id retX retY) :
    Config.IsRefinedBy callerIds
      (.halted retX mem)
      (.halted retY (mem.writeObjectBytes aid offset bs)) :=
  Config.IsRefinedBy.of_halted hret
    (writeObjectBytes_refines_outside mem aid offset bs callerIds hnot)

theorem trace_pass_write_outside_refines (callerIds : List AllocId)
    (tr : List TraceEvent) (retX retY : RegisterValue) (mem : MemoryState)
    (aid offset : Nat) (bs : Array MemByte) (hnot : aid ∉ callerIds)
    (hret : RegisterValue.IsRefinedBy MemoryInjection.id retX retY) :
    Trace.IsRefinedBy MemoryInjection.id tr tr ∧
    Config.IsRefinedBy callerIds (.halted retX mem)
      (.halted retY (mem.writeObjectBytes aid offset bs)) :=
  ⟨Trace.IsRefinedBy.refl tr,
    halted_write_outside_refines callerIds retX retY mem aid offset bs hnot hret⟩

theorem two_writes_outside_refines (mem : MemoryState)
    (aid1 off1 : Nat) (bs1 : Array MemByte) (aid2 off2 : Nat) (bs2 : Array MemByte)
    (callerIds : List AllocId) (h1 : aid1 ∉ callerIds) (h2 : aid2 ∉ callerIds) :
    MemoryState.IsRefinedBy MemoryInjection.id callerIds mem
      ((mem.writeObjectBytes aid1 off1 bs1).writeObjectBytes aid2 off2 bs2) := by
  have hA := writeObjectBytes_refines_outside mem aid1 off1 bs1 callerIds h1
  have hB := writeObjectBytes_refines_outside (mem.writeObjectBytes aid1 off1 bs1)
    aid2 off2 bs2 callerIds h2
  have h := MemoryState.IsRefinedBy.trans hA hB
  simpa [MemoryInjection.comp] using h

theorem halted_two_writes_outside_refines (callerIds : List AllocId)
    (retX retY : RegisterValue) (mem : MemoryState)
    (aid1 off1 : Nat) (bs1 : Array MemByte) (aid2 off2 : Nat) (bs2 : Array MemByte)
    (h1 : aid1 ∉ callerIds) (h2 : aid2 ∉ callerIds)
    (hret : RegisterValue.IsRefinedBy MemoryInjection.id retX retY) :
    Config.IsRefinedBy callerIds (.halted retX mem)
      (.halted retY ((mem.writeObjectBytes aid1 off1 bs1).writeObjectBytes aid2 off2 bs2)) :=
  Config.IsRefinedBy.of_halted hret
    (two_writes_outside_refines mem aid1 off1 bs1 aid2 off2 bs2 callerIds h1 h2)

theorem writes_outside_refines (mem : MemoryState)
    (writes : List (AllocId × Nat × Array MemByte)) (callerIds : List AllocId)
    (h : ∀ w ∈ writes, w.1 ∉ callerIds) :
    MemoryState.IsRefinedBy MemoryInjection.id callerIds mem (applyWrites mem writes) := by
  induction writes generalizing mem with
  | nil => exact MemoryState.IsRefinedBy.refl callerIds mem
  | cons w ws ih =>
    rcases w with ⟨aid, off, bs⟩
    have h1 : aid ∉ callerIds := h (aid, off, bs) (by simp)
    have hrest : ∀ x ∈ ws, x.1 ∉ callerIds := fun x hx => h x (by simp [hx])
    have hA := writeObjectBytes_refines_outside mem aid off bs callerIds h1
    have hB := ih (mem.writeObjectBytes aid off bs) hrest
    have hT := MemoryState.IsRefinedBy.trans hA hB
    simpa [MemoryInjection.comp, applyWrites] using hT

theorem halted_writes_outside_refines (callerIds : List AllocId)
    (retX retY : RegisterValue) (mem : MemoryState)
    (writes : List (AllocId × Nat × Array MemByte))
    (h : ∀ w ∈ writes, w.1 ∉ callerIds)
    (hret : RegisterValue.IsRefinedBy MemoryInjection.id retX retY) :
    Config.IsRefinedBy callerIds (.halted retX mem)
      (.halted retY (applyWrites mem writes)) :=
  Config.IsRefinedBy.of_halted hret (writes_outside_refines mem writes callerIds h)

theorem trace_pass_writes_outside_refines (callerIds : List AllocId)
    (tr : List TraceEvent) (retX retY : RegisterValue) (mem : MemoryState)
    (writes : List (AllocId × Nat × Array MemByte))
    (h : ∀ w ∈ writes, w.1 ∉ callerIds)
    (hret : RegisterValue.IsRefinedBy MemoryInjection.id retX retY) :
    Trace.IsRefinedBy MemoryInjection.id tr tr ∧
    Config.IsRefinedBy callerIds (.halted retX mem)
      (.halted retY (applyWrites mem writes)) :=
  ⟨Trace.IsRefinedBy.refl tr,
    halted_writes_outside_refines callerIds retX retY mem writes h hret⟩

theorem volatile_store_trace_writes_refines (callerIds : List AllocId)
    (as_ addr : Nat) (bs : Array MemByte) (tr : List TraceEvent)
    (retX retY : RegisterValue) (mem : MemoryState)
    (writes : List (AllocId × Nat × Array MemByte))
    (h : ∀ w ∈ writes, w.1 ∉ callerIds)
    (hret : RegisterValue.IsRefinedBy MemoryInjection.id retX retY) :
    Trace.IsRefinedBy MemoryInjection.id
      (TraceEvent.volatileStore as_ addr bs :: tr)
      (TraceEvent.volatileStore as_ addr bs :: tr) ∧
    Config.IsRefinedBy callerIds (.halted retX mem)
      (.halted retY (applyWrites mem writes)) :=
  ⟨Trace.IsRefinedBy.refl (TraceEvent.volatileStore as_ addr bs :: tr),
    halted_writes_outside_refines callerIds retX retY mem writes h hret⟩

theorem applyWrites_outside_lookup (mem : MemoryState)
    (writes : List (AllocId × Nat × Array MemByte)) (callerIds : List AllocId)
    (h : ∀ w ∈ writes, w.1 ∉ callerIds) {id : AllocId} (hid : id ∈ callerIds) :
    (applyWrites mem writes).objects.get? id = mem.objects.get? id := by
  induction writes generalizing mem with
  | nil => rfl
  | cons w ws ih =>
    rcases w with ⟨aid, off, bs⟩
    have h1 : aid ≠ id := fun heq => h (aid, off, bs) (by simp) (heq ▸ hid)
    have hrest : ∀ x ∈ ws, x.1 ∉ callerIds := fun x hx => h x (by simp [hx])
    have hm := ih (mem.writeObjectBytes aid off bs) hrest
    show (applyWrites (mem.writeObjectBytes aid off bs) ws).objects.get? id = mem.objects.get? id
    rw [hm, MemoryState.objects_get?_writeObjectBytes_ne mem aid off bs h1]

/-- Caller-visible store view, e.g. DLM proof/answer-store allocations identified
by `callerIds`. Each entry is the allocation id and its current object lookup. -/
def CallerStoreView (mem : MemoryState) (ids : List AllocId) :
    List (AllocId × Option MemoryObject) :=
  ids.map fun id => (id, mem.objects.get? id)

theorem callerStoreView_writes_outside_eq (mem : MemoryState)
    (writes : List (AllocId × Nat × Array MemByte)) (callerIds : List AllocId)
    (h : ∀ w ∈ writes, w.1 ∉ callerIds) :
    CallerStoreView (applyWrites mem writes) callerIds =
      CallerStoreView mem callerIds := by
  unfold CallerStoreView
  apply List.map_congr_left
  intro id hid
  rw [applyWrites_outside_lookup mem writes callerIds h hid]

theorem dlm_proof_store_writes_preserve_answers (mem : MemoryState)
    (writes : List (AllocId × Nat × Array MemByte)) (callerIds : List AllocId)
    (h : ∀ w ∈ writes, w.1 ∉ callerIds) :
    CallerStoreView (applyWrites mem writes) callerIds =
      CallerStoreView mem callerIds ∧
    MemoryState.IsRefinedBy MemoryInjection.id callerIds mem
      (applyWrites mem writes) :=
  ⟨callerStoreView_writes_outside_eq mem writes callerIds h,
    writes_outside_refines mem writes callerIds h⟩

#print axioms writeObjectBytes_outside_lookup
#print axioms writeObjectBytes_preserves_allocator_meta
#print axioms writeObjectBytes_wf
#print axioms writeObjectBytes_refines_outside
#print axioms halted_write_outside_refines
#print axioms trace_pass_write_outside_refines
#print axioms two_writes_outside_refines
#print axioms halted_two_writes_outside_refines
#print axioms writes_outside_refines
#print axioms halted_writes_outside_refines
#print axioms trace_pass_writes_outside_refines
#print axioms volatile_store_trace_writes_refines
#print axioms applyWrites_outside_lookup
#print axioms callerStoreView_writes_outside_eq
#print axioms dlm_proof_store_writes_preserve_answers
