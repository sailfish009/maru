import LeanNanoLlvm.Semantics
open LeanNanoLlvm
open LeanNanoLlvm.Semantics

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

#print axioms writeObjectBytes_outside_lookup
#print axioms writeObjectBytes_preserves_allocator_meta
#print axioms writeObjectBytes_wf
