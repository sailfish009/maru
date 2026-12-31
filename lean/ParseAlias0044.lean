import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm
#eval do
  let s ← IO.FS.readFile "/research/maru_v0.0071/out/maru_socket_normalized_0039.ll"
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let defs := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.definition d => some d.prototype.name | _ => none
      let decls := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.declaration d => some d.name | _ => none
      let globs := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.global g => some g.name | _ => none
      let als := pm.aliasRecords.map fun (a,b) => (LeanNanoLlvm.AST.RawId.toString a, LeanNanoLlvm.AST.RawId.toString b)
      let pairStr := String.intercalate "," (als.map fun (a,b) => a ++ ":" ++ b)
      IO.println s!"FULL_PARSE_OK entities={pm.topLevel.entities.length} definitions={defs.length} declarations={decls.length} globals={globs.length} aliases={pm.aliasRecords.length} tokens={pm.tokens.size} alias_pairs={pairStr}"
  | .error e => IO.println s!"FULL_PARSE_ERR {e}"
