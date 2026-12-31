import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "define internal ptr @f(ptr %x) {\nentry:\n  ret ptr %x\n}\ndefine hidden ptr @g(ptr %x) {\nentry:\n  ret ptr %x\n}\ndefine private ptr @h(ptr %x) {\nentry:\n  ret ptr %x\n}\ndefine protected ptr @p(ptr %x) {\nentry:\n  ret ptr %x\n}\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let rows : List (String × String × String) := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition d =>
          some (LeanNanoLlvm.AST.RawId.toString (LeanNanoLlvm.AST.Declaration.name (LeanNanoLlvm.AST.Definition.prototype d)),
                LeanNanoLlvm.AST.Declaration.linkage (LeanNanoLlvm.AST.Definition.prototype d),
                LeanNanoLlvm.AST.Declaration.visibility (LeanNanoLlvm.AST.Definition.prototype d))
        | _ => none
      let strs := rows.map fun (nm, lk, vis) => nm ++ ":" ++ lk ++ ":" ++ vis
      IO.println s!"LINKVIS {String.intercalate "," strs}"
  | .error e => IO.println s!"LINKVIS_ERR {e}"
