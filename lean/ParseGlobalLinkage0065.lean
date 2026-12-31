import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
open LeanNanoLlvm.AST
#eval do
  let s := "@g_hid = hidden global i64 0\n@g_prot = protected global i64 0\n@g_int = internal global i64 0\n@g_priv = private global i64 0\n@g_pub = global i64 0\n"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let rows : List (String × String × String) := pm.topLevel.entities.filterMap fun e => match e with
        | LeanNanoLlvm.AST.TopLevelEntity.global g =>
          some (LeanNanoLlvm.AST.RawId.toString g.name, g.linkage, g.visibility)
        | _ => none
      let strs := rows.map fun (nm, lk, vis) => nm ++ ":" ++ lk ++ ":" ++ vis
      IO.println s!"GLOBAL_LINKVIS {String.intercalate "," strs}"
  | .error e => IO.println s!"GLOBAL_LINKVIS_ERR {e}"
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
