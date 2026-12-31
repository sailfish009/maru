import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "define internal ptr @f(ptr %x) {\nentry:\n  ret ptr %x\n}\ndefine hidden ptr @g(ptr %x) {\nentry:\n  ret ptr %x\n}\ndefine private ptr @h(ptr %x) {\nentry:\n  ret ptr %x\n}\n"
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
#eval do
  let s ← IO.FS.readFile "/research/maru_v0.0071/out/maru_socket_normalized_0039.ll"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let defs := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.definition _ => some 1
        | _ => none
      let decls := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.declaration _ => some 1
        | _ => none
      let globs := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.global _ => some 1
        | _ => none
      IO.println s!"FULL_PARSE_OK entities={pm.topLevel.entities.length} definitions={defs.length} declarations={decls.length} globals={globs.length} aliases={pm.aliasRecords.length} alias_types={pm.aliasTypes.length} tokens={pm.tokens.size}"
  | .error e => IO.println s!"FULL_PARSE_ERR {e}"
