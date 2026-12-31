import LeanNanoLlvm.AST.Parser
open LeanNanoLlvm

def parseStats (label : String) (path : String) : IO Unit := do
  let s ← IO.FS.readFile path
  match LeanNanoLlvm.AST.Parser.parseLlvmModule s with
  | .ok pm =>
      let defs := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.definition d => some d.prototype.name | _ => none
      let decls := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.declaration d => some d.name | _ => none
      let globs := pm.topLevel.entities.filterMap fun e => match e with | LeanNanoLlvm.AST.TopLevelEntity.global g => some g.name | _ => none
      IO.println s!"{label}_PARSE_OK entities={pm.topLevel.entities.length} definitions={defs.length} declarations={decls.length} globals={globs.length} tokens={pm.tokens.size}"
  | .error e => IO.println s!"{label}_PARSE_ERR {e}"

#eval parseStats "FULL" "/research/maru_v0.0071/out/maru_socket_normalized_0039.ll"
#eval parseStats "NOALIAS" "/research/maru_v0.0071/out/maru_socket_normalized_0039_noalias_0042.ll"
