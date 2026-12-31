import LeanNanoLlvm.AST.Parser
import LeanNanoLlvm.Run
open LeanNanoLlvm
open LeanNanoLlvm.AST

def countEntities (top : LeanNanoLlvm.AST.TopLevel) : Nat × Nat × Nat :=
  top.entities.foldl (fun (d, dc, g) e =>
    match e with
    | LeanNanoLlvm.AST.TopLevelEntity.definition _ => (d+1, dc, g)
    | LeanNanoLlvm.AST.TopLevelEntity.declaration _ => (d, dc+1, g)
    | LeanNanoLlvm.AST.TopLevelEntity.global _ => (d, dc, g+1)
    | _ => (d, dc, g)) (0,0,0)

#eval do
  let s ← IO.FS.readFile "/research/maru_v0.0071/out/maru_socket_normalized_0039.ll"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let (d, dc, g) := countEntities top
      IO.println s!"FULL_AUG_OK aliases={pm.aliasRecords.length} alias_types={pm.aliasTypes.length} definitions={d} declarations={dc} globals={g}"
  | .error e => IO.println s!"FULL_AUG_ERR {e}"

#eval do
  let s := "declare ptr @ext(ptr)\n@alias_ext = alias ptr (ptr), ptr @ext\n@alias_ext2 = alias ptr (ptr), ptr @alias_ext\n@bad_decl_alias = alias ptr (), ptr @ext\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let top := LeanNanoLlvm.Run.augmentAliases pm
      let declNames := top.entities.filterMap fun e =>
        match e with
        | LeanNanoLlvm.AST.TopLevelEntity.declaration d => some (LeanNanoLlvm.AST.RawId.toString d.name)
        | _ => none
      let has (n : String) := declNames.contains n
      IO.println s!"DECL_ALIAS alias_ext={has "alias_ext"} alias_ext2={has "alias_ext2"} bad_decl_alias={has "bad_decl_alias"} decl_count={declNames.length}"
  | .error e => IO.println s!"DECL_ALIAS_ERR {e}"
