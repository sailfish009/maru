import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "declare internal ptr @di(ptr)\ndeclare hidden ptr @dh(ptr)\ndeclare protected ptr @dp(ptr)\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let rows : List (String × String × String) := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.declaration d =>
          some (LeanNanoLlvm.AST.RawId.toString d.name, d.linkage, d.visibility)
        | _ => none
      let strs := rows.map fun (nm, lk, vis) => nm ++ ":" ++ lk ++ ":" ++ vis
      IO.println s!"DECL_LINKVIS {String.intercalate "," strs}"
  | .error e => IO.println s!"DECL_LINKVIS_ERR {e}"
